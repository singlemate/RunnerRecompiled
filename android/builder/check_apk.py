"""Audit the standalone Android payload before uploading it. Also run apksigner and zipalign."""
import hashlib
import io
from pathlib import Path
import sys
import zipfile

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "pc/tools"))
import builder
import selfbuild


def check_entries(archive, forbidden):
    names = archive.namelist()
    if len(set(names)) != len(names):
        raise ValueError("Duplicate archive entry")
    for name in names:
        lower = name.lower()
        if ("pcdeps/" in lower or "personal-key" in lower or
                lower.endswith((".dll", ".exe", ".apk", ".key", ".p12", ".jks", ".pem", "libmepc.so"))):
            raise ValueError("Unexpected file: "+name)
        with archive.open(name) as stream:
            digest = hashlib.sha256()
            for chunk in iter(lambda: stream.read(1024*1024), b""):
                digest.update(chunk)
            if digest.hexdigest() in forbidden:
                raise ValueError("Private content: "+name)
    return len(names)


def check(path):
    forbidden = {builder.VCREDIST[1], builder.PHYSX[1], selfbuild.GAME_EXE}
    for values in selfbuild.CRT.values():
        forbidden.update(values)
    for _, original, _, final in selfbuild.PHYSX:
        forbidden.update((original, final))
    forbidden.update(record[-1] for record in selfbuild.GAME_DLLS)
    with zipfile.ZipFile(path) as apk:
        count = check_entries(apk, forbidden)
        for name in ("libmepcjni.so", "libdxvk_d3d9.so"):
            if b"dxvk_android_d3d9_limited_features" not in apk.read("lib/arm64-v8a/"+name):
                raise ValueError("Rebuild Android shell for Mali-G57 support: "+name)
        apk.getinfo("lib/arm64-v8a/librrinnoextract.so")
        apk.getinfo("assets/licenses/usr/share/doc/innoextract/copyright")
        apk.getinfo("assets/licenses/boost.txt")
        aliases = dict(line.split() for line in apk.read("assets/inno-links.txt").decode().splitlines())
        if set(aliases) != {"libz.so.1", "libbz2.so.1.0", "liblzma.so.5"}:
            raise ValueError("Invalid innoextract library aliases")
        for lib in aliases.values():
            apk.getinfo("lib/arm64-v8a/"+lib)
        for label, spec, files in (
            ("Microsoft", builder.VCREDIST, [(n, h[1]) for n, h in selfbuild.CRT.items()]),
            ("NVIDIA", builder.PHYSX, [("rebased/"+n, h) for n, _, _, h in selfbuild.PHYSX]),
        ):
            lines = apk.read("assets/"+label+".txt").decode().splitlines()
            if lines != [*spec, *(n+" "+h for n, h in files)] or not lines[0].startswith("https://"):
                raise ValueError("Unexpected metadata: "+label)
        with zipfile.ZipFile(io.BytesIO(apk.read("assets/compiler.zip"))) as compiler:
            count += check_entries(compiler, forbidden)
            for name in ("runner.py", "pc/tools/redist.py", "pc/tools/builder.py", "pc/tools/selfbuild.py"):
                src = Path(__file__).parent/name if name == "runner.py" else Path(__file__).resolve().parents[2]/name
                if compiler.read(name).decode().splitlines() != src.read_text(encoding="utf-8").splitlines():
                    raise ValueError("Source mismatch: "+name)
            for line in compiler.read("links.txt").decode().splitlines():
                apk.getinfo("lib/arm64-v8a/"+line.split()[1])
    print("Verified", count, "entries, dependency metadata and compiler links")


if __name__ == "__main__":
    check(sys.argv[1])
