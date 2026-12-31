"""Read-only comparison of local REDLINE update.json files. No downloads or trust decisions."""
import argparse
import json
from pathlib import Path
import re


def load(path):
    payload = json.loads(json.loads(path.read_text(encoding="utf-8-sig"))["signed"])
    entries = {}
    for item in payload["files"]:
        key = item["path"]
        if key in entries or not re.fullmatch("[0-9a-f]{64}", item["sha256"]):
            raise ValueError("Invalid or duplicate entry: "+key)
        entries[key] = item["sha256"]
    return payload["version"], payload["serial"], entries


def classify(name):
    name = name.lower()
    if name.startswith("binaries/"):
        return "Windows binary"
    if name.endswith(".u"):
        return "UE script"
    if name.startswith("tdgame/localization/"):
        return "Localization"
    if name.endswith(".upk"):
        return "UE package"
    return "Unknown"


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("old", type=Path)
    parser.add_argument("new", type=Path)
    args = parser.parse_args()
    v1, s1, old = load(args.old)
    v2, s2, new = load(args.new)
    print("Inspection only. Signatures not verified. Do not install from this report.")
    print(f"{v1} ({s1}) -> {v2} ({s2})")
    for path in sorted(old.keys() | new.keys()):
        if old.get(path) == new.get(path):
            continue
        action = "removed" if path not in new else "added" if path not in old else "changed"
        print(f"{action:8} {classify(path):16} {path}")


if __name__ == "__main__":
    main()
