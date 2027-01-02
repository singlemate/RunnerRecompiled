"""Desktop import and device targeting regressions. No game files needed."""
import hashlib
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import Mock, patch
import zipfile

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "tools"))
import builder
import device
import gog_import as gog


class Sources(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)
        self.home = self.root / "home"
        self.download = Mock()
        self.archive = self.root / "game.ZIP"

    def source(self, path):
        return gog.source(path, self.home, self.download, Mock())

    def test_existing_folder_first(self):
        (self.root / "Binaries").mkdir()
        (self.root / "Binaries/MirrorsEdge.exe").touch()
        (self.root / (gog.BASE + ".exe")).touch()
        with self.source(self.root) as game:
            self.assertEqual(self.root, Path(game))
        self.download.assert_not_called()

    def test_zip_folder_and_cleanup(self):
        for prefix in ("", "ME/"):
            with zipfile.ZipFile(self.archive, "w") as z:
                z.writestr(prefix + "Binaries/MirrorsEdge.exe", b"test")
                z.writestr(prefix + "TdGame/CookedPC/test", b"data")
                z.writestr(prefix + "bonus/unused", b"bonus")
            with self.source(self.archive) as source:
                p = Path(source)
                self.assertEqual((p / "TdGame/CookedPC/test").read_bytes(), b"data")
                self.assertFalse((p / "bonus").exists())
            self.assertFalse(p.exists())

    def test_zip_bad_path_or_ambiguous_root(self):
        for name in ("Engine/../../outside", "TdGame/C:/x", "other/Binaries/MirrorsEdge.exe"):
            with zipfile.ZipFile(self.archive, "w") as z:
                z.writestr("Binaries/MirrorsEdge.exe", b"")
                z.writestr(name, b"")
            with self.assertRaises(OSError), self.source(self.archive):
                self.fail()
            self.assertFalse((self.home / "outside").exists())
            self.assertFalse(list(self.home.iterdir()))

    def test_bad_installer_never_extracted(self):
        with patch.object(gog, "PARTS", ((".exe", 1, hashlib.sha256(b"a").hexdigest()),
                                         ("-1.bin", 1, "0"*64))), patch.object(gog, "OUTPUT", 1):
            (self.root / (gog.BASE + ".exe")).write_bytes(b"a")
            with self.assertRaisesRegex(OSError, "1.bin"), self.source(self.root):
                self.fail()
            (self.root / (gog.BASE + "-1.bin")).write_bytes(b"b")
            with self.assertRaisesRegex(OSError, "SHA-256"), self.source(self.root):
                self.fail()
            self.download.assert_not_called()
            self.assertFalse(list(self.home.iterdir()))

    def test_ndk_marker_alone_does_not_skip_missing_cpp(self):
        for folder, binary, _, listing, *_ in builder.HOSTS["win32"]:
            root = self.home / "tools" / folder
            (root / binary).parent.mkdir(parents=True, exist_ok=True)
            (root / binary).touch()
            (root / (".listing-" + listing[:16] + ("-cxx" if folder == "android-ndk" else ""))).touch()
        with patch.object(builder.sys, "platform", "win32"), patch.object(builder, "stop", side_effect=SystemExit):
            with self.assertRaises(SystemExit):
                builder.ensure_tools(str(self.home), False)
            root = self.home / "tools/android-ndk/toolchains/llvm/prebuilt/windows-x86_64/sysroot/usr/lib/aarch64-linux-android"
            (root / "29").mkdir(parents=True)
            for name in ("29/libc++.a", "libc++_static.a", "libc++abi.a"):
                (root / name).touch()
            self.assertEqual(builder.ensure_tools(str(self.home), False), (str(self.home/"tools"/"llvm-mingw"), str(self.home/"tools"/"android-ndk")))

    def test_android_matches_desktop(self):
        java = (Path(__file__).resolve().parents[2] /
                "android/src/org/mirrorsedge/research/GogInstaller.java").read_text(encoding="utf-8")
        self.assertIn(gog.BASE, java)
        for suffix, size, digest in gog.PARTS:
            self.assertIn(suffix, java)
            self.assertIn(str(size), java)
            self.assertIn(digest, java)
        self.assertIn(str(gog.OUTPUT), java)


class DeviceTarget(unittest.TestCase):
    def test_intersection(self):
        big = "Features : atomics lrcpc ilrcpc flagm"
        little = "Features : atomics lrcpc"
        for info, want in [(big, "armv8.4-a"), (big+"\n"+little, "armv8.2-a+rcpc"),
                           ("Features : lrcpc", "armv8-a"), ("", "armv8-a")]:
            self.assertEqual(device.cpu_target(Mock(run=Mock(return_value=info))), want)

    def test_unavailable_device(self):
        self.assertEqual(device.cpu_target(Mock(run=Mock(side_effect=RuntimeError))), "armv8-a")
