"""Package the macOS launcher, portable sources and public Android shell."""
import argparse
import json
from pathlib import Path
import zipfile

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]


def package(shell, notices, out):
    with zipfile.ZipFile(shell) as apk:
        names = apk.namelist()
        if not {"AndroidManifest.xml", "classes.dex", "lib/arm64-v8a/libmepcjni.so"}.issubset(names):
            raise ValueError("Expected the RunnerRecompiled Android shell")
        if any(n.lower().endswith(("/libmepc.so", ".dll")) or n.startswith("assets/pcdeps/") for n in names):
            raise ValueError("Personal APKs cannot be distributed")
    version = json.loads((ROOT / "version-builder.json").read_text(encoding="utf-8"))["versionName"]
    out.mkdir(parents=True, exist_ok=True)
    target = out / f"RunnerBuilder-{version}-macOS.zip"
    folder = target.stem + "/"
    with zipfile.ZipFile(target, "w", zipfile.ZIP_DEFLATED, compresslevel=9) as z:
        def add(name, data, mode=0o644):
            entry = zipfile.ZipInfo(folder + name)
            entry.create_system = 3
            entry.external_attr = (0o100000 | mode) << 16
            z.writestr(entry, data, compress_type=zipfile.ZIP_DEFLATED)

        add("RunnerBuilder.command", (HERE / "RunnerBuilder.command").read_text(encoding="utf-8").encode(), 0o755)
        add("README.md", (ROOT / "pc/MACOS.md").read_bytes())
        add("prebuilt/RunnerRecompiled-shell.apk", shell.read_bytes())
        add("THIRD-PARTY-NOTICES.txt", notices.read_bytes())
        for pattern in ("LICENSE", "pc/dxvk/THIRD-PARTY.md", "pc/tools/*.py",
                        "pc/tools/builder-gui/i18n/*.txt", "pc/runtime/*.c", "pc/runtime/*.h", "pc/shatter/**/*", "updates/update-public.pem",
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
