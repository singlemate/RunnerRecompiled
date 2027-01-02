"""Package a native Linux launcher with the Android shell and portable sources."""
import argparse
import io
import json
from pathlib import Path
import tarfile
import zipfile

ROOT = Path(__file__).resolve().parents[3]
LAUNCHER = b"""#!/bin/sh
set -eu
exec python3 -I -X utf8 "$(dirname "$0")/pc/tools/builder-gui/linux_gui.py" "$@"
"""


def linux_builder(source):
    """Add Linux tool checks only to the desktop copy of the signed compiler source."""
    text = source.decode("utf-8").replace("\r\n", "\n")
    anchor = '        required = [binary, listing_mark(folder, listing)]'
    if text.count(anchor) != 1:
        raise ValueError("Check Linux tool validation against the current builder")
    text = text.replace(anchor, """        required = [binary, listing_mark(folder, listing)]
        if folder == "android-ndk":
            for name in ("clang", "ld.lld"):
                path = os.path.join(root, os.path.dirname(binary), name)
                if not os.path.isfile(path) or not os.access(path, os.X_OK) or not os.stat(path).st_size:
                    return False""")
    anchor = '    llvm, ndk = ensure_tools(home, args.accept_android_terms)'
    if text.count(anchor) != 1:
        raise ValueError("Check Linux tool validation against the current builder")
    text = text.replace(anchor, """    llvm, ndk = ensure_tools(home, args.accept_android_terms)
    bindir = os.path.join(ndk, "toolchains/llvm/prebuilt/linux-x86_64/bin")
    for name in ("clang", "ld.lld"):
        subprocess.run([os.path.join(bindir, name), "--version"], check=True, timeout=30)
    if args.device:
        import device
        device.builder.set_language(args.lang)
        adb = device.ensure_adb(home)
        subprocess.run([adb, "version"], check=True, timeout=30)""")
    return text.encode("utf-8")


def package(shell, notices, out):
    with zipfile.ZipFile(shell) as apk:
        names = apk.namelist()
        if not {"AndroidManifest.xml", "classes.dex", "lib/arm64-v8a/libmepcjni.so"}.issubset(names):
            raise ValueError("Expected the public RunnerRecompiled Android shell")
        if any(n.lower().endswith(("/libmepc.so", ".dll")) or n.lower().startswith("assets/pcdeps/") for n in names):
            raise ValueError("Personal APKs cannot be distributed")
        if apk.testzip():
            raise ValueError("Corrupt shell")
    version = json.loads((ROOT / "version-builder.json").read_text(encoding="utf-8"))["versionName"]
    folder = f"RunnerBuilder-{version}-linux-x86_64"
    out.mkdir(parents=True, exist_ok=True)
    target = out / (folder + ".tar.gz")
    with tarfile.open(target, "w:gz") as archive:
        def add(name, data, mode=0o644):
            entry = tarfile.TarInfo(f"{folder}/{name}")
            entry.mode, entry.size = mode, len(data)
            archive.addfile(entry, io.BytesIO(data))

        add("RunnerBuilder", LAUNCHER, 0o755)
        add("README.md", (ROOT / "pc/LINUX.md").read_bytes())
        add("THIRD-PARTY-NOTICES.txt", notices.read_bytes())
        add("prebuilt/RunnerRecompiled-shell.apk", shell.read_bytes())
        for pattern in ("LICENSE", "pc/dxvk/THIRD-PARTY.md", "pc/tools/*.py",
                        "pc/tools/builder-gui/linux_gui.py", "pc/tools/builder-gui/i18n/*.txt",
                        "pc/runtime/*.c", "pc/runtime/*.h", "pc/shatter/**/*", "updates/update-public.pem",
                        "updates/client.py", "version-builder.json", "android/builder/runner.py"):
            for path in sorted(ROOT.glob(pattern)):
                if not path.is_file() or "__pycache__" in path.parts:
                    continue
                name = path.relative_to(ROOT).as_posix()
                data = path.read_bytes()
                add(name, linux_builder(data) if name == "pc/tools/builder.py" else data)
    return target


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--shell", required=True, type=Path)
    parser.add_argument("--notices", required=True, type=Path)
    parser.add_argument("--out", type=Path, default=ROOT / "build")
    args = parser.parse_args()
    print(package(args.shell, args.notices, args.out))
