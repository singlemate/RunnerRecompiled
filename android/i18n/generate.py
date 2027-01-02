"""Build the Android and desktop dictionaries from catalog.json. Use --check in CI."""
import argparse
import ast
import json
from pathlib import Path
import re

ROOT = Path(__file__).resolve().parents[2]
GUI = ROOT / "pc/tools/builder-gui"
LANGS = ("en", "de", "fr", "es", "pt", "pl", "zh")


def unique(rows):
    if len(dict(rows)) != len(rows):
        raise ValueError("Duplicate translation key")
    return dict(rows)


def placeholders(text):
    return sorted(re.findall(r"\{[\w.:]+\}|%(?:\d+\$)?(?:\.\d+)?[sdif]", text))


def main(check):
    data = json.loads(Path(__file__).with_name("catalog.json").read_bytes(), object_pairs_hook=unique)
    for key, row in data.items():
        if row[0] not in ("a", "d", "b") or len(row) != 8:
            raise ValueError(key)
        for text in [key, *row[1:]]:
            if not text.strip() or any(c in text for c in "\t\r\n") or placeholders(text) != placeholders(key):
                raise ValueError(f"Bad translation or placeholders: {key!r} / {text!r}")
    for scope, folder, prefix in [("a", ROOT/"android/res/raw", "i18n_"), ("d", GUI/"i18n", "")]:
        selected = {k: v for k, v in data.items() if v[0] in (scope, "b")}
        for i, lang in enumerate(LANGS, 1):
            path = folder / f"{prefix}{lang}.txt"
            result = "".join(f"{key}\t{values[i]}\n" for key, values in selected.items())
            if check:
                if path.read_text(encoding="utf-8") != result:
                    raise ValueError(f"Stale {path}. Run python android/i18n/generate.py")
            else:
                path.write_text(result, encoding="utf-8", newline="\n")
        print(f"{folder.name}: {len(selected)} keys, {len(LANGS)} translations")
        paths = list((ROOT/"android/src").rglob("*.java")) if scope == "a" else [
            GUI/"RunnerBuilder.cs", GUI/"Updates.cs", GUI/"linux_qt/main.cpp",
            ROOT/"packaging/Launcher.swift", ROOT/"packaging/Devices.swift",
            ROOT/"packaging/Homebrew.sh", GUI/"RunnerBuilder.command"]
        if scope == "d":
            for path in (ROOT/"pc/tools/builder.py", ROOT/"pc/tools/device.py", GUI/"linux_gui.py"):
                for node in ast.walk(ast.parse(path.read_text(encoding="utf-8"))):
                    if (isinstance(node, ast.Call) and getattr(node.func, "id", None) == "t"
                            and node.args and isinstance(node.args[0], ast.Constant)
                            and isinstance(node.args[0].value, str) and node.args[0].value not in selected):
                        raise ValueError(f"Missing key {path.name}:{node.lineno} {node.args[0].value!r}")
        for path in paths:
            for n, line in enumerate(path.read_text(encoding="utf-8").splitlines(), 1):
                if line.lstrip().startswith(("//", "*", "/*")):
                    continue
                for literal in re.findall(r'"((?:[^"\\]|\\.)*)"', line):
                    if re.search("[А-Яа-яЁё]", literal) and literal not in selected and literal != "Русский":
                        raise ValueError(f"Missing key {path.name}:{n} {literal!r}")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--check", action="store_true")
    main(parser.parse_args().check)
