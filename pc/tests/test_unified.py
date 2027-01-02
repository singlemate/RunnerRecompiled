import hashlib
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import Mock, patch

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "pc/tools"))
import device
import runtime_bundle as bundle
import update_identity
sys.path.insert(0, str(ROOT / "android/builder"))
import release_signing


class Unified(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.file = self.root / bundle.BUNDLE
        for name in bundle.NAMES:
            path = self.root / name
            path.parent.mkdir(exist_ok=True)
            path.write_bytes(name.encode())
        self.identity = update_identity.identity()
        bundle.make_bundle(self.file, self.identity, bundle.CPUS[1], self.root / bundle.NAMES[0], self.root)

    def test_signing_policy(self):
        missing = self.root / "mobile-release.json"
        with self.assertRaises(FileNotFoundError):
            release_signing.signing_key(missing)
        self.assertFalse(missing.exists())
        missing.write_text("{}", encoding="ascii")
        fake = (None, None, None, b"unrelated certificate")
        with patch.object(release_signing.apk_pack, "load_key", return_value=fake):
            with self.assertRaises(ValueError):
                release_signing.signing_key(missing)
            with patch.object(release_signing, "CERTIFICATE", hashlib.sha256(fake[3]).hexdigest()):
                self.assertEqual(release_signing.signing_key(missing), fake)
                with self.assertRaises(ValueError):
                    release_signing.signing_key(missing, preview=True)

    def test_build(self):
        self.assertEqual(bundle.validate(self.file, self.identity, bundle.CPUS[2]),
                         hashlib.sha256(self.file.read_bytes()).digest())
        with self.assertRaises(ValueError):
            bundle.validate(self.file, self.identity, bundle.CPUS[0])
        with self.assertRaises(ValueError):
            bundle.validate(self.file, "different", bundle.CPUS[2])
        self.file.write_bytes(self.file.read_bytes()[:-1])
        with self.assertRaises(ValueError):
            bundle.validate(self.file, self.identity, bundle.CPUS[2])

    def test_migration(self):
        def read_only(command, path, target, timeout):
            self.assertEqual(command, "pull")
            self.assertTrue(path.endswith("org.mirrorsedge.research/files/pc/user/" + bundle.SAVE))
            Path(target).write_bytes(b"progress")
            return 0, ""
        adb = Mock()
        adb.execute.side_effect = read_only
        for _ in range(2):
            self.assertEqual(bundle.backup_save(adb, self.root), b"progress")
        adb.execute.side_effect = None
        adb.execute.return_value = (1, "denied")
        self.assertFalse(bundle.backup_save(adb, self.root))
        self.assertEqual([p.read_bytes() for p in self.root.rglob("Runner.dat")], [b"progress"])

    def test_wire(self):
        adb = Mock()
        adb.run.side_effect = ["", "1234", "Features : atomics lrcpc", ""]
        sock = Mock()
        sock.__enter__ = Mock()
        sock.__exit__ = Mock(return_value=False)
        sock.recv.return_value = b"\x01"
        with patch.object(device, "connect", return_value=(sock, b"RRX4")), \
             patch.object(device, "game_files", return_value=[]), \
             patch.object(bundle, "inspect_apk", return_value=(self.identity, bundle.PREVIEW)), \
             patch.object(bundle, "backup_save", return_value=b"save"):
            device.send_game(adb, self.root, self.root, runtime=lambda: self.file, apk="preview.apk")
        raw = self.file.read_bytes()
        wire = b"".join(call.args[0] for call in sock.sendall.call_args_list)
        self.assertEqual(wire, b"RRX4T" + bytes(8) + b"R" + hashlib.sha256(raw).digest() + raw
                         + b"\0\0\0\x04save" + hashlib.sha256(b"save").digest())
        self.assertIn(bundle.PREVIEW + "/org.mirrorsedge.research.PcLauncherActivity", adb.run.call_args_list[0].args)
        with self.assertRaises(RuntimeError):
            device.transfer_files(sock, b"RRX3", [], 0, None, lambda s: None)

    def test_packaged_input(self):
        apk = ROOT / "RunnerRecompiled-shell.apk"
        if not apk.exists():
            self.skipTest("CI APK missing")
        self.assertEqual(bundle.inspect_apk(apk), (self.identity, bundle.MOBILE))
