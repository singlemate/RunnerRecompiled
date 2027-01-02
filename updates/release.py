"""Verify locally signed manifests against published GitHub release assets."""
import base64
import hashlib
import json
import os
from pathlib import Path
import re
import subprocess

temp = Path(os.environ["RUNNER_TEMP"])
tag = os.environ["TAG"]
match = re.fullmatch(r"builder-(\d+\.\d+\.\d+)(?:[.-][a-zA-Z0-9.-]+)?", tag)
if not match:
    raise ValueError("Invalid tag")
version = match[1]
release = json.loads(subprocess.check_output(
    ["gh", "release", "view", tag, "--json", "isDraft,isPrerelease,assets,tagName"]))
if release["isDraft"] or release["tagName"] != tag:
    raise ValueError("Not a published release")
channel = "prerelease" if release["isPrerelease"] else "stable"
assets = {a["name"]: a for a in release["assets"]}


def verify(path):
    if path.stat().st_size > 65536 or path.is_symlink():
        raise ValueError("Invalid feed file")
    envelope = json.loads(path.read_bytes())
    raw = base64.b64decode(envelope["data"], validate=True)
    sig = temp/"signature.bin"
    sig.write_bytes(base64.b64decode(envelope["signature"], validate=True))
    subprocess.run(["openssl", "dgst", "-sha256", "-verify", str(Path(__file__).with_name("update-public.pem")),
                    "-signature", str(sig)], input=raw, check=True)
    return json.loads(raw)


from client import filename
from readme import linux_packages
coordinated = tuple(map(int,version.split("."))) >= (0,5,4)
platforms = ("android", "windows", "linux", "macos") if coordinated else ("android", "windows")
if coordinated:
    required = {filename(p,version) for p in platforms} | {filename("macos",version)[:-4]+".zip", "SHA256SUMS.txt"}
    if tuple(map(int,version.split("."))) > (0,5,4):
        required.add(filename("macos",version)[:-4]+".dmg")
        required.update(linux_packages(version))
    if required - assets.keys():
        raise ValueError(f"Incomplete release: {required-assets.keys()}")
published = 0
identities = set()
for platform in platforms:
    name = filename(platform, version)
    if name not in assets:
        continue
    feed = f"{platform}-{channel}.json"
    if feed not in assets or assets[feed]["size"] > 65536:
        raise ValueError(f"Missing or invalid {feed}")
    for item in (feed, name):
        subprocess.run(["gh", "release", "download", tag, "-p", item, "-D", str(temp)], check=True)
    src = temp/feed
    data = verify(src)
    identities.add((data["versionCode"],data["buildId"]))
    with (temp/name).open("rb") as f:
        digest = hashlib.file_digest(f, "sha256").hexdigest()
    expected = dict(file=name, platform=platform, tag=tag, channel=channel, versionName=version,
                    sha256=digest, size=(temp/name).stat().st_size)
    if any(data[k] != v for k, v in expected.items()) or data["versionCode"] < 1:
        raise ValueError(f"Signed metadata mismatch for {name}")
    target = temp/"feed"/feed
    if target.exists():
        previous = verify(target)
        if data["versionCode"] < previous["versionCode"]:
            raise ValueError("Refusing to downgrade the feed")
        if data["versionCode"] == previous["versionCode"] and previous != data:
            raise ValueError("Increment versionCode before replacing an asset")
    target.write_bytes(src.read_bytes())
    published += 1
    print(name, digest)
if not published:
    raise ValueError("No supported assets")

if coordinated and len(identities) != 1:
    raise ValueError("Mixed runtime or version codes")
