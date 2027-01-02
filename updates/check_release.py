"""Verify the coordinated desktop/mobile candidate before publication."""
import argparse
import hashlib
import json
from pathlib import Path
import subprocess
import sys
import zipfile

from publish import metadata
from client import filename
from readme import linux_packages

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT/'pc/tools'))
import update_identity


def assets(version):
    return {'android': f'RunnerBuilder-{version}.apk', 'windows': 'RunnerBuilder.exe',
            'linux': filename('linux', version), 'macos': filename('macos', version)}


def digest(path):
    with path.open('rb') as f:
        return hashlib.file_digest(f, 'sha256').hexdigest()


ANDROID_CERT = "24c5d20500ceafbbe1daf3f4d4e3c995ef4d62758a25cd6f3ceb65e46ff08f5d"


def packages(version):
    names = assets(version)
    mac = names['macos'][:-4]
    return list(dict.fromkeys([*names.values(), mac+'.zip', mac+'.dmg', *linux_packages(version)]))


def check(folder, test=False, channel=None):
    version = json.loads((ROOT/'version-builder.json').read_text(encoding='utf8'))
    names = assets(version['versionName'])
    mac = names['macos'][:-4]
    linux = linux_packages(version['versionName'])
    files = packages(version['versionName'])
    for name in files:
        p = folder/name
        if not p.is_file() or p.is_symlink() or not 0 < p.stat().st_size <= 1024**3:
            raise ValueError(f'Missing or invalid package: {name}')
    for platform in ('android','windows'):
        info = metadata(folder/names[platform], platform)
        if any(info[k] != version[k] for k in ('versionCode','versionName')) or info['buildId'] != update_identity.identity():
            raise ValueError(f'Inconsistent runtime: {platform}')
    with (folder/(mac+'.dmg')).open('rb') as image:
        if image.seek(0, 2) < 512:
            raise ValueError('Truncated macOS disk image')
        image.seek(-512, 2)
        if image.read(4) != b'koly':
            raise ValueError('Invalid macOS disk image')
    # The Windows executable embeds payload.zip as a .NET resource.
    import io
    apk_name = "prebuilt/RunnerRecompiled-shell.apk"
    apk_hash = digest(folder/names["android"])

    expected = (ROOT/"packaging"/(names["android"]+".sha256")).read_text(encoding="ascii").strip()
    if apk_hash != expected:
        raise ValueError("Unexpected universal APK hash")

    def same_apk(stream, host):
        if stream is None or hashlib.file_digest(stream, "sha256").hexdigest() != apk_hash:
            raise ValueError(host + " embeds a different APK")
        print(host, "APK SHA-256", apk_hash)

    binary = (folder/names["windows"]).read_bytes()
    end = binary.rfind(b"PK\x05\x06")
    if end < 0:
        raise ValueError("Missing Windows payload")
    with zipfile.ZipFile(io.BytesIO(binary[:end + 22])) as payload:
        with payload.open(apk_name) as stream:
            same_apk(stream, "Windows")
    del binary
    with zipfile.ZipFile(folder/(mac+'.zip')) as z:
        prefix = 'RunnerBuilder.app/Contents/Resources/RunnerBuilder/'
        with z.open(prefix+apk_name) as stream:
            same_apk(stream, "macOS")
        if json.loads(z.read(prefix+'version-builder.json')) != version:
            raise ValueError('macOS version mismatch')
        for f in ('updates/client.py','updates/update-public.pem','pc/tools/builder.py'):
            if z.read(prefix+f).replace(b'\r\n',b'\n') != (ROOT/f).read_bytes().replace(b'\r\n',b'\n'):
                raise ValueError('macOS payload mismatch: '+f)
    if (folder/names['macos']).read_bytes()[:4] != b'xar!':
        raise ValueError('Invalid macOS installer')
    deb = folder/names['linux']
    value = subprocess.check_output(['dpkg-deb','-f',str(deb),'Version'],text=True).strip()
    if value != version['versionName']+'-1':
        raise ValueError('Debian version mismatch')
    sys.path.insert(0, str(ROOT/"pc/tools/builder-gui"))
    from make_linux import linux_builder
    import tarfile
    import tempfile
    with tempfile.TemporaryFile() as binary:
        subprocess.run(["dpkg-deb", "--fsys-tarfile", str(deb)],stdout=binary,check=True)
        binary.seek(0)
        with tarfile.open(fileobj=binary) as archive:
            with archive.extractfile("./usr/lib/runnerbuilder/"+apk_name) as stream:
                same_apk(stream, "Linux")
            for name in ("version-builder.json", "updates/client.py", "updates/update-public.pem", "pc/tools/builder.py"):
                stream = archive.extractfile("./usr/lib/runnerbuilder/"+name)
                source = (ROOT/name).read_bytes().replace(b"\r\n",b"\n")
                if name == "pc/tools/builder.py":
                    source = linux_builder(source)
                if stream is None or stream.read().replace(b"\r\n",b"\n") != source:
                    raise ValueError("Linux payload mismatch: "+name)
    if not test:
        cert = subprocess.check_output(["apksigner", "verify", "--print-certs", str(folder/names["android"])], text=True)
        if "Signer #1 certificate SHA-256 digest: " + ANDROID_CERT not in cert.splitlines():
            raise ValueError("Wrong Android signing certificate")
        from client import decode
        for platform, name in names.items():
            feed = folder/f'{platform}-{channel}.json'
            item = decode(feed.read_bytes(), platform, channel, ROOT/'updates/update-public.pem')
            if (item['file'] != name or item['sha256'] != digest(folder/name)
                    or item['size'] != (folder/name).stat().st_size or item['versionCode'] != version['versionCode']
                    or item['buildId'] != update_identity.identity()):
                raise ValueError('Feed mismatch: '+platform)
    hashes = {n: digest(folder/n) for n in files}
    linux_manifest = folder / f"SHA256SUMS-linux-{version['versionName']}-1.txt"
    expected = [f'{hashes[n]}  {n}' for n in linux]
    if test or linux_manifest.exists():
        if sorted(linux_manifest.read_text(encoding='ascii').splitlines()) != sorted(expected):
            raise ValueError('Linux artifact checksums do not match')
    else:
        linux_manifest.write_text('\n'.join(expected)+'\n', encoding='ascii')
    (folder/'SHA256SUMS.txt').write_text(''.join(f'{hashes[n]}  {n}\n' for n in files),encoding='ascii')
    print('Verified all four platforms', 'TEST ONLY' if test else 'with signed feeds')


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('folder',type=Path)
    group = parser.add_mutually_exclusive_group(required=True)
    group.add_argument('--test-build',action='store_true')
    group.add_argument('--channel',choices=('stable','prerelease'))
    args = parser.parse_args()
    check(args.folder,args.test_build,args.channel)
