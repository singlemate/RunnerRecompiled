"""Select release downloads and render the repository homepage."""
from dataclasses import dataclass
import json
from pathlib import Path
import re
import sys

ROOT = Path(__file__).resolve().parents[1]
BASE = "https://github.com/singlemate/RunnerRecompiled/releases"
LINUX = {
    "DEB": ("runnerbuilder_{v}-{r}_amd64.deb", "Ubuntu / Debian", "`sudo apt install ./{file}`"),
    "RPM": ("runnerbuilder-{v}-{r}.x86_64.rpm", "Fedora", "`sudo dnf install ./{file}`"),
    "Arch": ("runnerbuilder-{v}-{r}-x86_64.pkg.tar.zst", "Arch Linux", "`sudo pacman -U ./{file}`"),
    "AppImage": ("RunnerBuilder-{v}-{r}-x86_64.AppImage", "Portable, single file",
                 "`chmod +x {file}` then `./{file}`"),
    "TAR.XZ": ("RunnerBuilder-{v}-{r}-x86_64.tar.xz", "Portable, no FUSE required",
               "`tar -xJf {file}` then `./{folder}/runnerbuilder`"),
}


def linux_packages(version, revision=1):
    """Names shared by the candidate checker and published release validation."""
    return [pattern.format(v=version, r=revision) for pattern, _, _ in LINUX.values()]


def replace_block(text, key, body):
    start, end = (f"<!-- {key}:{side} -->" for side in ("start", "end"))
    if text.count(start) != 1 or text.count(end) != 1 or text.index(start) >= text.index(end):
        raise ValueError(f"Invalid README markers for {key}")
    return text.split(start)[0] + start + "\n\n" + body + "\n\n" + end + text.split(end)[1]


@dataclass
class Downloads:
    apk: str
    exe: str
    mac: str
    pkg: str
    archive: str
    checks: list
    linux_links: dict
    rows: list
    app: str | None


class MissingAsset(ValueError):
    pass


def downloads_for(release, version):
    tag = release["tag_name"]
    names = {a["name"] for a in release["assets"] if a["state"] == "uploaded" and a["size"] > 0}

    def newest(pattern):
        regex = re.escape(pattern.format(v=version, r="REV")).replace("REV", r"([1-9]\d*)")
        return max(((int(m[1]), n) for n in names if (m := re.fullmatch(regex, n))),
                   default=(0, None))[1]

    def link(label, name):
        if name not in names:
            raise MissingAsset(f"Missing release asset for {label} ({tag})")
        return f"[{label}]({BASE}/download/{tag}/{name})"

    apk = link("Standalone APK", f"RunnerBuilder-{version}.apk")
    exe = link("RunnerBuilder.exe", "RunnerBuilder.exe")
    dmg = newest("RunnerBuilder-{v}-{r}-macOS.dmg")
    mac = link("DMG", dmg)
    pkg = link("PKG installer", dmg[:-4] + ".pkg")
    archive = link("app ZIP", dmg[:-4] + ".zip")
    checks = [link("Release checksums", "SHA256SUMS.txt")]
    if dmg + ".sha256" in names:
        checks.append(link("macOS DMG", dmg + ".sha256"))
    linux_sum = newest("SHA256SUMS-linux-{v}-{r}.txt")
    if linux_sum:
        checks.append(link("Additional Linux checksums", linux_sum))

    linux_links, rows = {}, []
    for fmt, (pattern, system, command) in LINUX.items():
        name = newest(pattern)
        if not name and fmt != "DEB":
            continue
        download = link(fmt, name)
        linux_links[fmt] = download
        cmd = command.format(file=name, folder=name.removesuffix(".tar.xz"))
        rows.append(f"| {system} | {download} | {cmd} |")
    return Downloads(apk, exe, mac, pkg, archive, checks, linux_links, rows, newest(LINUX["AppImage"][0]))


def render(text, release, previews=()):
    tag = release["tag_name"]
    match = re.fullmatch(r"builder-(\d+\.\d+\.\d+)", tag)
    if not match or release["draft"] or release["prerelease"]:
        raise ValueError("Expected a published stable RunnerBuilder release")
    version = match[1]
    files = downloads_for(release, version)
    linux_links = files.linux_links
    linux = " · ".join(linux_links.values())
    heading = f"**RunnerBuilder {version} stable** · [Release notes]({BASE}/tag/{tag})"
    for item in previews:
        preview = item["tag_name"]
        m = re.fullmatch(r"builder-(\d+\.\d+\.\d+)(?:[.-][A-Za-z0-9.-]+)?", preview)
        if (m and item["prerelease"] and not item["draft"]
                and tuple(map(int, m[1].split("."))) > tuple(map(int, version.split(".")))):
            heading += f" · [Pre-release {preview.removeprefix('builder-')}]({BASE}/tag/{preview})"
            break

    downloads = f"""{heading}

| Build on | Download | Setup |
|---|---|---|
| Android 10+ ARM64 | **{files.apk}** | [No PC needed](android/builder/README.md) |
| Windows x64 | **{files.exe}** | [Windows guide](pc/BUILDER.md) |
| macOS 12+ · Intel & Apple Silicon | **{files.mac}** | [Drag to Applications](pc/MACOS.md) |
| Linux x86_64 | {linux} | [Linux guide](#linux-x86_64) |

<details>
<summary>Other Mac downloads and SHA-256 checksums</summary>

The macOS updater uses the {files.pkg}. You can also download the {files.archive}.

{" · ".join(files.checks)}

</details>"""
    checksum = next((c for c in files.checks if "SHA256SUMS-linux-" in c), files.checks[0])
    commands = f"""**RunnerBuilder {version}** · {checksum} · [Инструкция на русском](pc/LINUX.md#установка)

Choose one format and run the commands from the download directory. Install packaging revisions of the same version manually.

| System | Download | Install or run |
|---|---|---|
""" + "\n".join(files.rows)
    if "RPM" in linux_links or "Arch" in linux_links:
        commands += "\n\nVerify the checksums before installing unsigned RPM or Arch packages."
    if "AppImage" in linux_links or "TAR.XZ" in linux_links:
        commands += "\n\nPortable packages bundle Qt 6, Python and LLVM and require glibc 2.36 or later."
    app = files.app
    if app:
        commands += f"\n\nIf FUSE is unavailable, run `./{app} --appimage-extract-and-run`."
    text = replace_block(text, "downloads", downloads)
    return replace_block(text, "linux-install", commands)


if __name__ == "__main__":
    path = ROOT / "README.md"
    original = path.read_text(encoding="utf-8")
    stable, previews = (json.loads(Path(p).read_text(encoding="utf-8-sig")) for p in sys.argv[1:])
    result = render(original, stable, previews)
    if original != result:
        path.write_text(result, encoding="utf-8", newline="\n")
