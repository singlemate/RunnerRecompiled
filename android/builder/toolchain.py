"""Prepare the ARM64 input tar on a development host, never on the tablet."""
import argparse
import hashlib
import io
import json
from pathlib import Path
import posixpath
import tarfile
import urllib.request

PREFIX = "data/data/com.termux/files/usr/"
REPO = "https://packages.termux.dev/apt/termux-main/"


def payload(deb):
    if not deb.startswith(b"!<arch>\n"):
        raise ValueError("Invalid deb archive")
    i = 8
    while i + 60 <= len(deb):
        size = int(deb[i+48:i+58])
        if size < 0 or i + 60 + size > len(deb):
            raise ValueError("Invalid ar member size")
        if deb[i:i+9] == b"data.tar.":
            return io.BytesIO(deb[i+60:i+60+size])
        i += 60 + size + size % 2
    raise ValueError("Missing data archive")


def add_package(out, data):
    with tarfile.open(fileobj=payload(data), mode="r:*") as archive:
        for member in archive:
            path = member.name.removeprefix("./")
            if not path.startswith(PREFIX) or member.isdir():
                continue
            rel = path[len(PREFIX):]
            if rel.startswith("share/doc/") and member.isfile():
                if posixpath.basename(rel).lower().startswith(("copyright", "license", "copying", "notice")):
                    member.name = "usr/" + rel
                    out.addfile(member, archive.extractfile(member))
                continue
            if ".." in rel.split("/") or not rel.startswith(("lib/", "include/", "bin/")):
                continue
            if rel.startswith("lib/") and "boost" in rel and rel not in {
                "lib/libboost_"+name+".so" for name in
                ("atomic", "container", "filesystem", "iostreams", "program_options", "random")
            }:
                continue
            if rel.startswith("bin/") and rel != "bin/innoextract" and not rel.startswith(("bin/clang", "bin/lld", "bin/ld.lld", "bin/python3")):
                continue
            if member.issym() and member.linkname.startswith("/"):
                if not member.linkname.startswith("/"+PREFIX):
                    continue
                member.linkname = posixpath.relpath(member.linkname[len(PREFIX)+1:], posixpath.dirname(rel))
            if member.islnk():
                member.linkname = "usr/" + member.linkname.removeprefix("./").removeprefix(PREFIX)
            member.name = "usr/" + rel
            out.addfile(member, archive.extractfile(member) if member.isfile() else None)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--cache", type=Path, required=True)
    parser.add_argument("--out", type=Path, required=True)
    parser.add_argument("--download", action="store_true", help="Fetch missing pinned packages")
    args = parser.parse_args()
    args.cache.mkdir(parents=True, exist_ok=True)
    packages = json.loads(Path(__file__).with_name("packages.json").read_text())
    tmp = args.out.with_suffix(".partial")
    with tarfile.open(tmp, "w", format=tarfile.GNU_FORMAT) as out:
        for name, (path, digest) in packages.items():
            f = args.cache / (name+".deb")
            if not f.exists() and args.download:
                with urllib.request.urlopen(REPO+path, timeout=90) as response:
                    data = response.read()
            else:
                data = f.read_bytes()
            if hashlib.sha256(data).hexdigest() != digest:
                raise ValueError("SHA-256 mismatch for "+name)
            if not f.exists():
                f.write_bytes(data)
            add_package(out, data)
    tmp.replace(args.out)


if __name__ == "__main__":
    main()
