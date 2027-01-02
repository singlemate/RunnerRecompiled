"""Host discovery and distributable checks without any game data."""
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch
import zipfile

TOOLS = Path(__file__).resolve().parents[1] / "tools"
sys.path[:0] = [str(TOOLS), str(TOOLS / "builder-gui")]
import builder
import device
import make_macos
import x86cfg


class MacBuilderTest(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory(prefix="Runner [Mac] ")
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)

    @patch.object(sys, "platform", "darwin")
    def test_library(self):
        lib = self.root / "lib"
        lib.mkdir()
        with self.assertRaises(FileNotFoundError):
            x86cfg.llvm_library(self.root / "bin")
        for name in ("libLLVM-23.dylib", "libLLVM.dylib"):
            (lib / name).touch()
            self.assertEqual(x86cfg.llvm_library(self.root / "bin"), str(lib / name))

    @patch.object(sys, "platform", "darwin")
    @patch("x86cfg.LLVMDisasm")
    def test_local_tools(self, decoder):
        decoder.return_value.decode.return_value = (1, "nop")
        llvm = self.root / "opt/llvm"
        ndk = self.root / "share/android-ndk"
        folder = ndk / "toolchains/llvm/prebuilt/darwin-x86_64/bin"
        folder.mkdir(parents=True)
        for name in ("clang", "ld.lld"):
            (folder / name).touch(mode=0o755)
        with patch.dict(os.environ, {"HOMEBREW_PREFIX": str(self.root)}, clear=True):
            self.assertEqual(builder.ensure_tools(str(self.root), False), (str(llvm), str(ndk)))
        decoder.assert_called_once_with(str(llvm / "bin"))
        with patch("shutil.which", return_value="/usr/local/bin/adb"):
            self.assertEqual(device.ensure_adb(self.root), "/usr/local/bin/adb")

    def test_archive(self):
        shell = self.root / "shell.apk"
        notices = self.root / "notices.txt"
        notices.write_text("test")
        with zipfile.ZipFile(shell, "w") as z:
            for name in ("AndroidManifest.xml", "classes.dex", "lib/arm64-v8a/libmepcjni.so"):
                z.writestr(name, b"test")
        target = make_macos.package(shell, notices, self.root)
        with zipfile.ZipFile(target) as z:
            self.assertIsNone(z.testzip())
            launch = z.getinfo(target.stem + "/RunnerBuilder.command")
            self.assertEqual(launch.external_attr >> 16 & 0o777, 0o755)
            self.assertNotIn(b"\r", z.read(launch))
            for name in ("pc/tools/builder.py", "pc/runtime/rt_core.c", "prebuilt/RunnerRecompiled-shell.apk"):
                self.assertIn(target.stem + "/" + name, z.namelist())
        with zipfile.ZipFile(shell, "a") as z:
            z.writestr("lib/arm64-v8a/libmepc.so", b"private")
        with self.assertRaises(ValueError):
            make_macos.package(shell, notices, self.root)

    @unittest.skipUnless(sys.platform == "darwin", "requires macOS with LLVM and Android NDK")
    def test_native_toolchain(self):
        _, ndk = builder.mac_tools()
        cc = Path(ndk) / "toolchains/llvm/prebuilt/darwin-x86_64/bin/clang"
        lib = self.root / "test.so"
        subprocess.run([cc, "--target=aarch64-linux-android29", "-shared", "-fPIC",
                        "-x", "c", "-", "-o", lib, "-llog", "-landroid"],
                       input=b"int test(void) { return 1; }", check=True)
        data = lib.read_bytes()
        self.assertEqual(data[:4], b"\x7fELF")
        self.assertEqual(int.from_bytes(data[18:20], "little"), 183)
