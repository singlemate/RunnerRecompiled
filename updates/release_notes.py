"""Synchronize the managed download table in published RunnerBuilder notes."""
import json
import re
import subprocess
import sys
from pathlib import Path

from readme import BASE, MissingAsset, downloads_for

START = "<!-- runner-downloads:start -->"
END = "<!-- runner-downloads:end -->"
API = "repos/singlemate/RunnerRecompiled/releases"


def render_notes(release):
    body = release.get("body") or ""
    tag = release["tag_name"]
    match = re.fullmatch(r"builder-(\d+\.\d+\.\d+)(?:[.-][A-Za-z0-9.-]+)?", tag)
    if release["draft"] or not match or tuple(map(int, match[1].split("."))) < (0, 5, 4):
        return body
    try:
        files = downloads_for(release, match[1])
    except MissingAsset as error:
        print(f"Waiting for packages: {error}")
        return body

    block = f"""{START}

| Platform | Download |
|---|---|
| Android ARM64 | {files.apk} |
| Windows x64 | {files.exe} |
| macOS 12+ · Intel and Apple Silicon | **{files.mac}** · {files.pkg} · {files.archive} |
| Linux x86_64 | {" · ".join(files.linux_links.values())} |

**SHA-256** · {" · ".join(files.checks)}

{END}"""
    if "\r\n" in body:
        block = block.replace("\n", "\r\n")
    if START in body or END in body:
        if body.count(START) != 1 or body.count(END) != 1 or body.index(END) < body.index(START):
            raise ValueError(f"Check download markers in {tag}")
        return body.split(START)[0] + block + body.split(END)[1]

    # Migrate only the known original 0.5.4 table. Never guess where custom notes end.
    if tag == "builder-0.5.4":
        root = BASE + "/download/" + tag + "/"
        legacy = f"""| Platform | Download |
|---|---|
| Android ARM64 | [Standalone APK]({root}RunnerBuilder-0.5.4.apk) |
| Windows x64 | [RunnerBuilder.exe]({root}RunnerBuilder.exe) |
| Linux x86_64 | [Qt 6 DEB]({root}runnerbuilder_0.5.4-1_amd64.deb) |
| macOS 12+ · Intel and Apple Silicon | **[DMG]({root}RunnerBuilder-0.5.4-1-macOS.dmg)** · [Installer]({root}RunnerBuilder-0.5.4-1-macOS.pkg) · [App ZIP]({root}RunnerBuilder-0.5.4-1-macOS.zip) |"""
        if "\r\n" in body:
            legacy = legacy.replace("\n", "\r\n")
        if body.count(legacy) == 1:
            return body.replace(legacy, block)
    return block + ("\n\n" + body if body else "")


def sync(releases):
    for release in releases:
        if render_notes(release) == (release.get("body") or ""):
            continue
        endpoint = f"{API}/{int(release['id'])}"
        # Re-read before writing to preserve edits made while this job was running.
        current = json.loads(subprocess.check_output(["gh", "api", endpoint]))
        if current["tag_name"] != release["tag_name"]:
            continue
        body = render_notes(current)
        if body != (current.get("body") or ""):
            subprocess.run(["gh", "api", endpoint, "--method", "PATCH", "--input", "-", "--silent"],
                           input=json.dumps({"body": body}).encode(), check=True)
            print("Updated downloads for", current["tag_name"])


if __name__ == "__main__":
    pages = json.loads(Path(sys.argv[1]).read_text(encoding="utf-8-sig"))
    sync(release for page in pages for release in page)
