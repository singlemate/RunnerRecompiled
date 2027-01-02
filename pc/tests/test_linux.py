"""Linux package, native host and GUI tests. No network or game files needed."""
import os
import shutil
import subprocess
from pathlib import Path
import sys
import tarfile
import tempfile
import time
import unittest
from unittest.mock import patch
import zipfile

TOOLS = Path(__file__).resolve().parents[1] / "tools"
sys.path[:0] = [str(TOOLS), str(TOOLS / "builder-gui")]
import builder
import device
import linux_gui
import make_linux


class LinuxTest(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory(prefix="Runner [Linux] ")
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)

    def test_non_apt_update_mode(self):
        qt = TOOLS / "builder-gui/linux_qt"
        doc = self.root / "usr/share/doc/runnerbuilder"
        updates = self.root / "usr/lib/runnerbuilder/updates"
        doc.mkdir(parents=True)
        updates.mkdir(parents=True)
        for name in ("main.cpp", "test.cpp"):
            shutil.copyfile(qt / name, doc / name)
        shutil.copyfile(TOOLS.parents[1] / "updates/client.py", updates / "client.py")
        subprocess.run([sys.executable, "-X", "utf8", qt / "packages/adapt.py", self.root], check=True)
        source = (doc / "main.cpp").read_text(encoding="utf-8")
        self.assertIn('updateMode.addItem(t("Уведомлять"))', source)
        self.assertIn('updateMode.setEnabled(false)', source)
        self.assertIn('choices=("notify",)', (updates / "client.py").read_text(encoding="utf-8"))

    def test_package(self):
        shell = self.root / "shell.apk"
        with zipfile.ZipFile(shell, "w") as apk:
            for name in ("AndroidManifest.xml", "classes.dex", "lib/arm64-v8a/libmepcjni.so"):
                apk.writestr(name, b"")
        notices = self.root / "notices"
        notices.write_text("Test")
        with tarfile.open(make_linux.package(shell, notices, self.root)) as archive:
            items = {m.name.split("/", 1)[1]: m for m in archive}
            self.assertEqual(items["RunnerBuilder"].mode, 0o755)
            self.assertNotIn(b"\r", archive.extractfile(items["RunnerBuilder"]).read())
            self.assertIn("pc/tools/builder-gui/linux_gui.py", items)
            self.assertIn("pc/runtime/rt_host_android.c", items)
            self.assertFalse(any(name.endswith((".dll", ".exe", ".p12")) for name in items))
        with zipfile.ZipFile(shell, "a") as apk:
            apk.writestr("lib/arm64-v8a/libmepc.so", b"private")
        with self.assertRaises(ValueError):
            make_linux.package(shell, notices, self.root)

    @unittest.skipUnless(sys.platform == "linux", "Linux permissions")
    @patch("x86cfg.LLVMDisasm")
    def test_tool_cache(self, decoder):
        def fetch(url, choose, target, listing, progress=None):
            self.assertEqual(len(listing), 64)
            self.assertTrue(url.endswith("linux.zip"))
            if "ndk" in url:
                prefix = "android-ndk-r30/toolchains/llvm/prebuilt/linux-x86_64/bin/"
                self.assertIsNone(choose(prefix + "clang"))
                files = [prefix + "clang-21", prefix + "lld"]
                files += [prefix[:-4]+"sysroot/usr/lib/aarch64-linux-android/"+lib
                          for lib in ("29/libc++.a","libc++_static.a","libc++abi.a")]
            else:
                files = ["platform-tools/adb"]
            for name in files:
                path = Path(target) / choose(name)
                path.parent.mkdir(parents=True, exist_ok=True)
                path.write_bytes(b"ELF")

        with patch("remotezip.fetch", side_effect=fetch) as download:
            with self.assertRaises(SystemExit):
                builder.ensure_tools(self.root, False)
            download.assert_not_called()
            for _ in range(2):
                llvm, ndk = builder.ensure_tools(self.root, True)
                folder = Path(ndk) / "toolchains/llvm/prebuilt/linux-x86_64/bin"
                for tool in (folder / "clang", folder / "ld.lld", device.ensure_adb(self.root)):
                    self.assertTrue(os.access(tool, os.X_OK))
            self.assertEqual(download.call_count, 2)

    @unittest.skipUnless(sys.platform == "linux" and os.getenv("DISPLAY"), "needs Linux X display")
    def test_gui_invalid_game(self):
        import tkinter as tk
        def run(root):
            try:
                panel = root.winfo_children()[0]
                def widget(row, col=0):
                    return panel.grid_slaves(row=row, column=col)[0]
                widget(2, 1).insert(0, str(self.root))
                modes = widget(4).winfo_children()
                modes[2].invoke()
                self.assertTrue(widget(5).grid_info())
                modes[0].invoke()
                widget(6).winfo_children()[0].invoke()
                build = widget(7).winfo_children()[0]
                build.invoke()
                self.assertTrue(build.instate(["disabled"]))
                deadline = time.monotonic() + 8
                while build.instate(["disabled"]) and time.monotonic() < deadline:
                    root.update()
                    time.sleep(0.02)
                self.assertFalse(build.instate(["disabled"]))
                log = widget(10).winfo_children()
                text = next(w for w in log if isinstance(w, tk.Text))
                self.assertIn("MirrorsEdge.exe", text.get("1.0", "end"))
            finally:
                root.destroy()

        with patch.object(tk.Tk, "mainloop", run), patch.object(sys, "argv", ["RunnerBuilder"]), \
                patch.object(linux_gui, "HOME", self.root):
            linux_gui.main()


if __name__ == "__main__":
    unittest.main()
