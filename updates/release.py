"""GitHub Actions driver. Only the trusted default branch supplies code."""
import hashlib
import json
import os
from pathlib import Path
import re
import subprocess
import sys

from publish import make_feed

temp = Path(os.environ["RUNNER_TEMP"])
release = json.loads((temp/"release.json").read_text())
tag = os.environ["TAG"]
if release["isDraft"] or release["tagName"] != tag:
    raise ValueError("Not a published release")
channel = "prerelease" if release["isPrerelease"] else "stable"
assets = {a["name"]: a for a in release["assets"]}
version = re.match(r"builder-(\d+\.\d+\.\d+)", tag).group(1)
if not {f"RunnerBuilder-{version}.apk", "RunnerBuilder.exe"}.intersection(assets):
    raise ValueError("No supported assets in release")
for platform, name in (("android", f"RunnerBuilder-{version}.apk"), ("windows", "RunnerBuilder.exe")):
    if name not in assets:
        continue
    path = temp/name
    if sys.argv[1] == "fetch":
        subprocess.run(["gh", "release", "download", tag, "-p", name, "-D", str(temp)], check=True)
        continue
    with path.open("rb") as f:
        digest = hashlib.file_digest(f, "sha256").hexdigest()
    if "sha256:"+digest != assets[name]["digest"]:
        raise ValueError("GitHub asset digest mismatch")
    make_feed(path, platform, channel, tag, Path(os.environ.get("UPDATE_PEM", temp/"update.pem")),
              temp/"feed", ssl=os.getenv("OPENSSL","openssl"), version=version)
