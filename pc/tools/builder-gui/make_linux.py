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
                add(path.relative_to(ROOT).as_posix(), path.read_bytes())
    return target


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--shell", required=True, type=Path)
    parser.add_argument("--notices", required=True, type=Path)
    parser.add_argument("--out", type=Path, default=ROOT / "build")
    args = parser.parse_args()
    print(package(args.shell, args.notices, args.out))
