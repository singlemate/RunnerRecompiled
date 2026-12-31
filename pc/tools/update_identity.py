"""Shared cache compatibility contract for the APK, Windows and the release job."""
import hashlib
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
# Bump for incompatible compiler/toolchain or generated object format changes.
CACHE = "arm64-040-2"


def runtime_id(root=ROOT):
    h = hashlib.sha256()
    files = [p for d in ("pc/runtime", "pc/shatter") for p in (root/d).rglob("*") if p.is_file()]
    files += [p for p in (root/"pc/tools").glob("*.py") if p.stem not in
              {"builder", "device", "gog_import", "apk_pack", "build_metrics", "update_identity"}]
    files.append(root/"android/builder/runner.py")
    for p in sorted(files, key=lambda p: p.relative_to(root).as_posix()):
        h.update(p.relative_to(root).as_posix().encode() + b"\0")
        h.update(hashlib.sha256(p.read_bytes().replace(b"\r\n", b"\n")).digest())
    return h.hexdigest()


def identity():
    return CACHE + "/" + runtime_id()
