"""Write a detached RSA-SHA256 envelope. Run from a reviewed release checkout."""
import argparse
import base64
import hashlib
import json
import os
from pathlib import Path
import re
import subprocess
import zipfile

ROOT = Path(__file__).resolve().parents[1]



def metadata(path, platform):
    if platform in ("linux", "macos"):
        import sys
        sys.path.insert(0, str(ROOT/"pc/tools"))
        import update_identity
        info = json.loads((ROOT/"version-builder.json").read_text(encoding="utf-8"))
        info["buildId"] = update_identity.identity()
        return info
    if platform == "android":
        with zipfile.ZipFile(path) as apk:
            info = json.loads(apk.read("assets/update-info.json"))
            info["buildId"] = apk.read("assets/build-id").decode()
            return info
    raw = path.read_bytes()
    marker = b"RUNNER-METADATA-1:"
    if raw[:2] != b"MZ" or raw.count(marker) != 1:
        raise ValueError("Missing or duplicate Windows metadata")
    return json.loads(raw.split(marker)[1].split(b"\n", 1)[0])


def make_feed(path, platform, channel, tag, key, output, ssl="openssl", version=None):
    if not 0 < path.stat().st_size <= 1024**3:
        raise ValueError("Unexpected size")
    info = metadata(path, platform)
    with path.open("rb") as f:
        digest = hashlib.file_digest(f, "sha256").hexdigest()
    sign_metadata(info, path.name, path.stat().st_size, digest, platform, channel, tag,
                  key, output, ssl, version)


def sign_metadata(info, asset_name, size, digest, platform, channel, tag, key, output, ssl, version):
    """Sign reviewed local version data and a verified package digest."""
    if not 0 < size <= 1024**3 or not re.fullmatch(r"[a-f0-9]{64}", digest):
        raise ValueError("Invalid asset metadata")
    info = info.copy()
    if version is not None and version != info["versionName"]:
        raise ValueError("Release tag mismatch")
    if not re.fullmatch(r"[a-z0-9-]+/[0-9a-f]{64}", info["buildId"]) or info["versionCode"] < 1:
        raise ValueError("Invalid runtime identity")
    version = info["versionName"]
    from client import filename
    name = filename(platform, version)
    if asset_name != name or not re.fullmatch(r"[A-Za-z0-9._-]+", tag):
        raise ValueError("Unexpected asset name or tag")
    info.update(channel=channel, platform=platform, tag=tag, file=name, size=size,
                sha256=digest)
    data = json.dumps(info, separators=(",", ":"), ensure_ascii=False).encode()
    modulus = subprocess.check_output([ssl, "rsa", "-in", key, "-noout", "-modulus"]).decode().split("=")[1]
    if bytes.fromhex(modulus) != base64.b64decode((ROOT/"android/assets/update-key.txt").read_bytes()):
        raise ValueError("Unexpected signing key")
    sig = subprocess.check_output([ssl, "dgst", "-sha256", "-sign", key], input=data)
    output.mkdir(exist_ok=True, parents=True)
    target = output/(platform+"-"+channel+".json")
    if target.exists():
        previous = json.loads(base64.b64decode(json.loads(target.read_text())["data"]))
        if info["versionCode"] < previous["versionCode"]:
            raise ValueError("Refusing to downgrade the feed")
        if info["versionCode"] == previous["versionCode"] and digest != previous["sha256"]:
            raise ValueError("Increment versionCode before replacing an asset")
    target.write_text(json.dumps(dict(data=base64.b64encode(data).decode(),
                                      signature=base64.b64encode(sig).decode()))+"\n", encoding="ascii")
    print(platform, channel, version, digest)


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("asset", type=Path)
    p.add_argument("platform", choices=["android", "windows", "linux", "macos"])
    p.add_argument("channel", choices=["stable", "prerelease"])
    p.add_argument("tag")
    p.add_argument("key", type=Path)
    p.add_argument("output", type=Path)
    args = p.parse_args()
    make_feed(args.asset, args.platform, args.channel, args.tag, args.key, args.output,
              os.getenv("OPENSSL", "openssl"))
