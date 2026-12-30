"""Install failure tests with scripted ADB responses. No device required."""
import contextlib
import io
from pathlib import Path
import struct
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import Mock, patch
import zipfile

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "tools"))
import device
import install_diagnostics as diag


class InstallTest(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.home = Path(folder.name)
        self.apk = self.home / "personal.apk"
        with zipfile.ZipFile(self.apk, "w") as archive:
            archive.writestr("AndroidManifest.xml", b"sample")
        self.adb = Mock()
        self.adb.run.side_effect = self.query
        self.log = io.StringIO()

    def query(self, *args, **kwargs):
        self.assertEqual(args[0], "shell")
        return {"ro.product.manufacturer": "realme", "ro.product.model": "GT 7 Pro",
                "ro.build.version.release": "15", "ro.build.version.sdk": "35",
                "ro.product.cpu.abilist": "arm64-v8a", "PAGE_SIZE": "16384",
                "/data": "/dev/block/dm-1 90000 10000 80000 11% /data",
                device.PACKAGE: "secret-path\n  versionCode=16 minSdk=26"}[args[-1]]

    def fail_install(self, phase="standalone"):
        with contextlib.redirect_stdout(self.log), self.assertRaises(SystemExit) as caught:
            device.install(self.adb, str(self.apk), str(self.home), phase)
        self.assertEqual(caught.exception.code, 1)
        self.adb.execute.assert_called_once_with("install", "-r", str(self.apk), timeout=900)

    def test_success_no_probes(self):
        self.adb.execute.return_value = (0, "Performing Streamed Install\nSuccess\n")
        with contextlib.redirect_stdout(self.log):
            device.install(self.adb, str(self.apk), str(self.home))
        self.adb.run.assert_not_called()
        self.assertFalse(list(self.home.glob("install-*")))

    def test_errors_win_over_banner_and_exit_code(self):
        self.assertEqual(diag.failure_code(1, "Success"), "ADB_INSTALL_UNKNOWN")
        self.assertEqual(diag.failure_code(0, "Success\nFailure [bad]"), "ADB_INSTALL_UNKNOWN")
        self.assertEqual(diag.failure_code(0, "Successfully connected"), "ADB_INSTALL_UNKNOWN")
        self.assertEqual(diag.failure_code(1, "error: device offline"), "ADB_DISCONNECTED")
        self.assertEqual(diag.failure_code(1, "device unauthorized"), "ADB_UNAUTHORIZED")
        for code in ("INSTALL_FAILED_USER_RESTRICTED", "INSTALL_FAILED_VERSION_DOWNGRADE",
                     "INSTALL_FAILED_UPDATE_INCOMPATIBLE", "INSTALL_FAILED_NO_MATCHING_ABIS",
                     "INSTALL_PARSE_FAILED_NO_CERTIFICATES", "INSTALL_FAILED_INSUFFICIENT_STORAGE",
                     "INSTALL_FAILED_VERIFICATION_FAILURE", "INSTALL_FAILED_UNKNOWN_VENDOR_REASON"):
            self.assertEqual(diag.failure_code(0, f"Success\nFailure [{code}: detail]\nwarning"), code)

    def test_report_for_first_apk(self):
        self.adb.execute.return_value = (1, f"adb: failed to install {self.apk}: Failure "
                                         "[INSTALL_FAILED_INVALID_APK: Failed to extract native libraries, res=-2]")
        with patch.object(device, "PREFIX", "[device] "):
            self.fail_install("bootstrap")
        path, = self.home.glob("install-*.txt")
        self.assertIn("INSTALL_REPORT " + path.name, self.log.getvalue())
        report = path.read_text(encoding="utf-8-sig")
        for field in ("result=INSTALL_FAILED_INVALID_APK", "native_library_error=True", "phase=bootstrap",
                      "model=GT 7 Pro", "page_bytes=16384", "installed_version_code=16",
                      "data_free_kib=80000", "zip_crc=ok", "game_runtime=False"):
            self.assertIn(field, report)
        self.assertNotIn(str(self.home), report)
        self.assertNotIn("secret-path", report)

    def test_timeout_does_not_retry(self):
        self.adb.execute.side_effect = subprocess.TimeoutExpired("adb", 900)
        self.fail_install()
        self.adb.run.assert_not_called()
        self.assertIn("ADB_TIMEOUT", self.log.getvalue())

    def test_optional_query_failure_keeps_other_fields(self):
        def partial(*args, **kwargs):
            if args[-1] == "PAGE_SIZE":
                raise subprocess.TimeoutExpired("getconf", 2)
            return self.query(*args, **kwargs)
        self.adb.run.side_effect = partial
        fields = diag.device_details(self.adb, device.PACKAGE)
        self.assertEqual(fields["installed_version_code"], "16")
        self.assertEqual(fields["device_query"], "incomplete")

    def test_report_failure_keeps_original_code(self):
        self.adb.execute.return_value = (1, "Failure [INSTALL_FAILED_VERSION_DOWNGRADE]")
        with patch.object(diag, "report", side_effect=PermissionError()):
            self.fail_install("final")
        self.assertIn("final INSTALL_FAILED_VERSION_DOWNGRADE", self.log.getvalue())
        self.assertNotIn("INSTALL_REPORT ", self.log.getvalue())

    def test_manifest_versions_and_truncated_data(self):
        def chunk(kind, payload):
            return struct.pack("<HHI", kind, 8, 8 + len(payload)) + payload

        ids = chunk(0x180, struct.pack("<III", 0x0101021B, 0x0101020C, 0x01010270))
        attrs = b"".join(struct.pack("<IIIHBBI", 0, i, 0, 8, 0, 0x10, value)
                         for i, value in enumerate((16, 26, 35)))
        element = chunk(0x102, struct.pack("<II6H", 0, 0, 20, 20, 3, 0, 0, 0) + attrs)
        data = chunk(3, ids + element)
        self.assertEqual(diag.manifest_versions(data), {
            "apk_version_code": 16, "apk_min_sdk": 26, "apk_target_sdk": 35})
        for i in range(len(data)):
            self.assertEqual(diag.manifest_versions(data[:i]), {})

    def test_locales(self):
        for table in (Path(device.HERE) / "builder-gui/i18n").glob("*.txt"):
            keys = {line.partition("\t")[0] for line in table.read_text(encoding="utf-8").splitlines()}
            for code in ("INSTALL_FAILED_UPDATE_INCOMPATIBLE", "INSTALL_FAILED_VERSION_DOWNGRADE",
                         "INSTALL_FAILED_NO_MATCHING_ABIS", "INSTALL_FAILED_OLDER_SDK", "ADB_TIMEOUT",
                         "INSTALL_FAILED_INVALID_APK", "INSTALL_FAILED_VERIFICATION_FAILURE",
                         "INSTALL_FAILED_USER_RESTRICTED", "INSTALL_FAILED_INSUFFICIENT_STORAGE"):
                self.assertIn(diag.advice(code, str), keys, table.name)
            self.assertIn(diag.advice("INSTALL_FAILED_INVALID_APK", str, "extract native libraries"), keys)
            self.assertIn("Отчёт об установке", keys)
            self.assertIn("APK готов. Установка не завершена.", keys)

    def test_bad_zip_and_elf_alignment(self):
        self.apk.write_bytes(b"broken")
        self.assertEqual(diag.apk_details(self.apk)["zip_crc"], "unreadable")
        header = bytearray(64)
        header[:6] = b"\x7fELF\x02\x01"
        struct.pack_into("<Q", header, 32, 64)
        struct.pack_into("<HH", header, 54, 56, 2)
        segments = b"".join(struct.pack("<II6Q", 1, 0, 0, 0, 0, 0, 0, a) for a in (16384, 4096))
        self.assertEqual(diag.elf_alignment(io.BytesIO(header + segments)), 4096)


if __name__ == "__main__":
    unittest.main()
