"""Signed desktop updates. No game files or signing keys are read."""
import argparse
import base64
import hashlib
import json
import os
from pathlib import Path
import re
import subprocess
import sys
import tempfile
import urllib.error
import urllib.request

HERE = Path(__file__).resolve().parent
REPO = "singlemate/RunnerRecompiled"
FEED = "https://raw.githubusercontent.com/" + REPO + "/runner-updates/"
RELEASES = "https://github.com/" + REPO + "/releases/download/"


def filename(platform, version):
    if platform == "android":
        return f"RunnerBuilder-{version}.apk"
    if platform == "windows":
        return "RunnerBuilder.exe"
    if platform == "linux":
        return f"runnerbuilder_{version}-1_amd64.deb"
    if platform == "macos":
        return f"RunnerBuilder-{version}-1-macOS.pkg"
    raise ValueError("Unsupported platform")


def decode(blob, platform, channel, key):
    if len(blob) > 65536:
        raise ValueError("Oversized feed")
    envelope = json.loads(blob)
    data, signature = [base64.b64decode(envelope[k], validate=True) for k in ("data", "signature")]
    with tempfile.TemporaryDirectory() as d:
        sig = Path(d)/"sig"
        sig.write_bytes(signature)
        subprocess.run(["/usr/bin/openssl", "dgst", "-sha256", "-verify", str(key),
                        "-signature", str(sig)], input=data, capture_output=True, check=True, timeout=10)
    item = json.loads(data)
    version = item["versionName"]
    if (not re.fullmatch(r"\d+\.\d+\.\d+", version) or
            item["tag"] != "builder-" + version or item["file"] != filename(platform, version) or
            item["platform"] != platform or item["channel"] != channel or
            type(item["versionCode"]) is not int or type(item["size"]) is not int or
            not 0 < item["size"] <= 1024**3 or not re.fullmatch("[a-f0-9]{64}", item["sha256"])):
        raise ValueError("Invalid signed metadata")
    return item


def download(item, folder, fetch=urllib.request.urlopen):
    name = item["file"]
    target = folder/name
    url = RELEASES + item["tag"] + "/" + name
    with tempfile.TemporaryDirectory(dir=folder) as temp:
        partial = Path(temp)/name
        digest = hashlib.sha256()
        size = 0
        with fetch(url, timeout=60) as response, partial.open("xb") as out:
            while True:
                block = response.read(256 * 1024)
                if not block:
                    break
                size += len(block)
                if size > item["size"]:
                    raise ValueError("Oversized download")
                digest.update(block)
                out.write(block)
        if size != item["size"] or digest.hexdigest() != item["sha256"]:
            raise ValueError("Package checksum mismatch")
        partial.replace(target)
    return target


def install(platform, path):
    if platform == "linux":
        subprocess.run(["/usr/bin/pkexec", "/usr/bin/dpkg", "--install", str(path)], check=True)
    else:
        script = ('on run argv\n'
                  'do shell script "/usr/sbin/installer -target / -pkg " & quoted form of (item 1 of argv) '
                  'with administrator privileges\nend run')
        subprocess.run(["/usr/bin/osascript", "-e", script, str(path)], check=True)


def check(platform, channel, mode):
    installed = json.loads((HERE.parent/"version-builder.json").read_text())
    url = FEED + platform + "-" + channel + ".json"
    try:
        with urllib.request.urlopen(url, timeout=15) as response:
            blob = response.read(65537)
    except urllib.error.HTTPError as error:
        if error.code == 404:
            return "No published feed yet"
        raise
    item = decode(blob, platform, channel, HERE/"update-public.pem")
    if item["versionCode"] <= installed["versionCode"]:
        return "Up to date"
    if mode == "notify":
        return "Available: " + item["versionName"]
    folder = Path.home()/"Downloads"/"RunnerBuilder"
    folder.mkdir(mode=0o700, parents=True, exist_ok=True)
    path = download(item, folder)
    if mode == "download":
        return "Saved in Downloads/RunnerBuilder: " + item["versionName"]
    import fcntl
    lock = Path.home()/".runnerbuilder-work.lock"
    with lock.open("a") as handle:
        try:
            fcntl.flock(handle, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except BlockingIOError:
            return "Build active. Check again after it finishes."
        install(platform, path)
    return "Installed. Restart RunnerBuilder."


def localized_status(message, language):
    """Translate the short CLI status shown by Qt and Cocoa, preserving version/error detail."""
    if language not in {"ru", "de", "fr", "es", "pt", "pl", "zh"}:
        return message
    folder = HERE.parent / "pc/tools/builder-gui/i18n"
    try:
        labels = dict(line.split("\t", 1) for line in (folder/"en.txt").read_text(encoding="utf-8").splitlines())
        translations = {} if language == "ru" else dict(
            line.split("\t", 1) for line in (folder/(language+".txt")).read_text(encoding="utf-8").splitlines())
        status, sep, detail = message.partition(": ")
        for key, english in labels.items():
            if english == status:
                return translations.get(key, key) + sep + detail
    except (OSError, ValueError):
        pass
    return message


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("channel", choices=("stable", "prerelease"))
    parser.add_argument("mode", choices=("notify", "download", "install"))
    parser.add_argument("--lang", default="en")
    args = parser.parse_args()
    try:
        print(localized_status(check({"darwin": "macos", "linux": "linux"}[sys.platform], args.channel, args.mode), args.lang))
    except Exception as exc:
        print(localized_status("Update failed: " + type(exc).__name__, args.lang))
        sys.exit(1)
