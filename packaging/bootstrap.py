"""Reuse only the pinned public compiler/toolchain from 0.5.3 in CI."""
import hashlib
import io
import sys
import time
import zipfile
import zlib
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'pc/tools'))
import apk_pack
from release_signing import signing_key
import update_identity


def package(a, temp):
    old = a.compiler_apk
    with old.open('rb') as f:
        digest = hashlib.file_digest(f, 'sha256').hexdigest()
    if digest != '2b5043a00f15e15ecfe50362929eae094196fca7170a2dd6a1493671464280c7':
        raise ValueError('Unrecognized Android compiler input')
    entries = apk_pack._entries(temp/'base.apk') + apk_pack._entries(temp/'dex.zip')
    entries += [e for e in apk_pack._entries(a.shell) if e[0].startswith('lib/')]
    names = {e[0] for e in entries}
    if any(n.endswith('/libmepc.so') for n in names):
        raise ValueError('Personal library in shell')
    identity = update_identity.identity().encode()

    def add(name, data):
        if name in names:
            raise ValueError(name)
        names.add(name)
        entries.append([name, 0, zlib.crc32(data), data, len(data), time.localtime()[:6]])

    payload = io.BytesIO()
    with zipfile.ZipFile(old) as apk:
        for n in apk.namelist():
            if n not in names and (n.startswith(('lib/arm64-v8a/', 'assets/licenses/')) or
                                   n in ('assets/Microsoft.txt', 'assets/NVIDIA.txt', 'assets/inno-links.txt')):
                add(n, apk.read(n))
        with zipfile.ZipFile(io.BytesIO(apk.read('assets/compiler.zip'))) as src, \
                zipfile.ZipFile(payload, 'w', zipfile.ZIP_DEFLATED, compresslevel=2) as dst:
            for n in src.namelist():
                if n.startswith(('ndk/', 'usr/')) or n == 'links.txt':
                    dst.writestr(n, src.read(n))
            for part in ('runtime','shatter'):
                for path in sorted((ROOT/'pc'/part).rglob('*')):
                    if path.is_file() and '__pycache__' not in path.parts:
                        dst.write(path, path.relative_to(ROOT).as_posix())
            for path in sorted((ROOT/'pc/tools').glob('*.py')):
                dst.write(path, 'pc/tools/'+path.name)
            dst.write(ROOT/'android/builder/runner.py', 'runner.py')
            dst.writestr('build-id', identity)
    add('assets/compiler.zip', payload.getvalue())
    add('assets/update-info.json', (ROOT/'version-pc.json').read_bytes())
    add('assets/build-id', identity)
    if a.preview:
        add("assets/preview", b"1")
    a.out.write_bytes(apk_pack.sign(entries, signing_key(a.key, a.preview)))
