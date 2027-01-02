"""Use the published Android signing identity. Only isolated previews may create keys."""
import hashlib
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "pc/tools"))
import apk_pack

CERTIFICATE = "24c5d20500ceafbbe1daf3f4d4e3c995ef4d62758a25cd6f3ceb65e46ff08f5d"


def signing_key(path, preview=False):
    if not preview and not Path(path).is_file():
        raise FileNotFoundError("Missing original Android release key. Refusing to generate a replacement.")
    key = apk_pack.load_key(str(path))
    production = hashlib.sha256(key[3]).hexdigest() == CERTIFICATE
    if preview and production:
        raise ValueError("A preview must never use the release key")
    if not preview and not production:
        raise ValueError("Android certificate differs from RunnerBuilder 0.5.4")
    return key
