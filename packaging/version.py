"""Validate all host versions, or advance them together before a new build."""
import argparse
import json
from pathlib import Path
import re

ROOT = Path(__file__).resolve().parents[1]
GUI = ROOT/'pc/tools/builder-gui'
CONFIGS = [ROOT/'version-builder.json', ROOT/'version-pc.json']


def sync(version=None, number=None):
    configs = {p: json.loads(p.read_text(encoding="utf-8")) for p in CONFIGS}
    (old, code), = {(c['versionName'], c['versionCode']) for c in configs.values()}
    sources = {
        GUI/'RunnerBuilder.cs': [f'VersionCode = {code};', f'VersionName = "{old}"', f'AssemblyVersion("{old}.0")'],
        GUI/'linux_qt/main.cpp': [f'packageVersion = "{old}-1"'],
        GUI/'linux_qt/README.md': [f'runnerbuilder_{old}-1_amd64.deb'],
        GUI/'linux_qt/build.sh': [f'Version: {old}-1', f'runnerbuilder_{old}-1_amd64.deb'],
        ROOT/'packaging/Launcher.swift': [f'let current = "{old}-1"'],
        ROOT/'packaging/macos.sh': [f'RunnerBuilder-{old}-1-macOS.pkg', f'RunnerBuilder-{old}-1-macOS.zip', f'--version {old}.1']
    }
    texts = {p: p.read_text(encoding="utf-8") for p in sources}
    for path, markers in sources.items():
        if not all(marker in texts[path] for marker in markers):
            raise ValueError(f'Version mismatch in {path}')
    if version is None:
        print(f'Four platforms at {old}, build {code}')
        return
    if (not re.fullmatch(r'\d+\.\d+\.\d+',version) or number <= code or
            tuple(map(int,version.split('.'))) <= tuple(map(int,old.split('.')))):
        raise ValueError('Both version and build number must increase')
    for path, text in texts.items():
        text = text.replace(old, version).replace(f'VersionCode = {code};',f'VersionCode = {number};')
        path.write_text(text, encoding='utf-8', newline='\n')
    for path, config in configs.items():
        config.update(versionName=version, versionCode=number)
        path.write_text(json.dumps(config, indent=2, ensure_ascii=False)+'\n',encoding='utf-8',newline='\n')
    sync()


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--set',nargs=2,metavar=('VERSION','BUILD'))
    args = parser.parse_args()
    if args.set:
        sync(args.set[0],int(args.set[1]))
    else:
        sync()
