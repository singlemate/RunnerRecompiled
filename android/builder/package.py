"""Build a single-package Android APK. No lifted game code."""
import argparse
import io
from pathlib import Path
import sys
import tarfile
import time
import zipfile
import zlib

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "pc/tools"))
import apk_pack
sys.path.insert(0, str(Path(__file__).resolve().parent))
from release_signing import signing_key
import builder
import selfbuild
import update_identity


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ("tools", "ndk", "shell", "base", "dex", "key", "out"):
        parser.add_argument("--"+name, type=Path, required=True)
    a = parser.parse_args()
    entries = apk_pack._entries(a.base) + apk_pack._entries(a.dex)
    entries += [e for e in apk_pack._entries(a.shell) if e[0].startswith("lib/")]
    if any(n.endswith("/libmepc.so") for n, *_ in entries):
        raise ValueError("use an empty shell")
    links = {}
    stamp = time.localtime()[:6]

    def put(name, data):
        if any(e[0] == name for e in entries):
            raise ValueError(name)
        entries.append([name, 0, zlib.crc32(data), data, len(data), stamp])

    def native(name, data):
        put("lib/arm64-v8a/"+name, data)

    for label, (url, digest), files in (
        ("Microsoft", builder.VCREDIST, [(name, h[1]) for name, h in selfbuild.CRT.items()]),
        ("NVIDIA", builder.PHYSX, [("rebased/"+name, h) for name, _, _, h in selfbuild.PHYSX]),
    ):
        lines = [url, digest] + [path+" "+h for path, h in files]
        put("assets/"+label+".txt", ("\n".join(lines)+"\n").encode())

    for label, src in (("Runner", ROOT/"LICENSE"), ("DXVK", Path(__file__).with_name("DXVK.txt")),
                       ("DXVK-third-party", ROOT/"pc/dxvk/THIRD-PARTY.md"),
                       ("libadrenotools", Path(__file__).with_name("libadrenotools.txt"))):
        put("assets/licenses/"+label+".txt", src.read_bytes())

    for name in ("libcxx", "openssl", "zstd", "boost"):
        put("assets/licenses/"+name+".txt", Path(__file__).with_name(name+".txt").read_bytes())
    put("assets/licenses/libiconv.txt", b"GNU libiconv 1.19.1 (LGPL 2.1 or later). See usr/share/doc/liblzma/COPYING.LGPLv2.1\nhttps://ftp.gnu.org/gnu/libiconv/\nhttps://github.com/termux/termux-packages/tree/master/packages/libiconv\n")
    payload = io.BytesIO()
    with zipfile.ZipFile(payload, "w", zipfile.ZIP_DEFLATED, compresslevel=2) as z:
        def tree(folder, dest):
            for f in folder.rglob("*"):
                if f.is_file() and "__pycache__" not in f.parts:
                    z.write(f, dest+"/"+f.relative_to(folder).as_posix())
        tree(a.ndk/"sysroot", "ndk/sysroot")
        tree(a.ndk/"lib/clang/21/lib/linux", "ndk/rt")
        for part in ("runtime", "shatter"):
            tree(ROOT/"pc"/part, "pc/"+part)
        for f in (ROOT/"pc/tools").glob("*.py"):
            z.write(f, "pc/tools/"+f.name)
        z.write(Path(__file__).with_name("runner.py"), "runner.py")

        tools = {"usr/bin/innoextract":"librrinnoextract.so", "usr/bin/python3.14":"librrpython.so", "usr/bin/clang-21":"librrclang.so",
                 "usr/bin/lld":"librrlld.so"}
        with tarfile.open(a.tools) as tar:
            mapped = {}
            for m in tar:
                if not m.isfile():
                    continue
                p = Path(m.name)
                if m.name.startswith("usr/share/doc/") or m.name=="usr/lib/python3.14/LICENSE.txt":
                    put("assets/licenses/"+m.name, tar.extractfile(m).read())
                elif m.name in tools:
                    native(tools[m.name], tar.extractfile(m).read())
                elif m.name.startswith("usr/lib/python3.14/lib-dynload/") and p.suffix == ".so":
                    if p.name.split(".")[0] in ("readline", "_gdbm"):
                        continue
                    lib = "librrpy"+p.name.split(".")[0]+".so"
                    native(lib, tar.extractfile(m).read())
                    links[m.name] = lib
                elif m.name.startswith("usr/lib/python3.14/") and p.suffix == ".py" and "site-packages" not in p.parts:
                    z.writestr(m.name, tar.extractfile(m).read())
                elif m.name.startswith("usr/lib/clang/21/include/"):
                    z.writestr("ndk/headers/"+m.name.split("include/", 1)[1], tar.extractfile(m).read())
                elif p.parent.as_posix() == "usr/lib" and ".so" in p.name:
                    if p.name in ("libclang.so","libarcher.so","libLTO.so","libRemarks.so","libpython3.so"):
                        continue
                    data = tar.extractfile(m).read()
                    if not data.startswith(b"\x7fELF"):
                        continue
                    lib = p.name if p.suffix == ".so" else "librr"+p.name[3:]+".so"
                    native(lib, data)
                    mapped[m.name] = lib
                    if p.name != lib:
                        links[m.name] = lib
            for m in tar.getmembers():
                if m.issym() and Path(m.name).parent.as_posix()=="usr/lib":
                    target = mapped.get("usr/lib/"+m.linkname)
                    if target and not m.name.endswith(".so"):
                        links[m.name] = target
            # SONAME aliases in the package can point to another symlink.
            for path, lib in mapped.items():
                if ".so." in path:
                    links[path.split(".so.")[0]+".so."+path.split(".so.")[1].split(".")[0]] = lib
        required = {"librrinnoextract.so", "libiconv.so", "libc++_shared.so"} | {
            "libboost_"+name+".so" for name in
            ("atomic", "container", "filesystem", "iostreams", "program_options", "random")}
        missing = required - {Path(e[0]).name for e in entries}
        if missing:
            raise ValueError(f"Rebuild tools.tar for GOG support. Missing {missing}")
        aliases = {n: links["usr/lib/"+n] for n in ("libz.so.1","libbz2.so.1.0","liblzma.so.5")}
        put("assets/inno-links.txt", "".join(f"{n} {v}\n" for n,v in aliases.items()).encode())
        z.writestr("build-id", update_identity.identity())
        z.writestr("links.txt", "".join(f"{p} {lib}\n" for p, lib in links.items()))
    build_id = update_identity.identity().encode()
    put("assets/build-id", build_id)
    put("assets/update-info.json", (ROOT/"version-pc.json").read_bytes())
    put("assets/compiler.zip", payload.getvalue())
    for name in [e[0] for e in entries] + z.namelist():
        if name.lower().endswith((".dll", ".exe", ".apk", ".key", ".p12", ".jks", "libmepc.so")) or "pcdeps/" in name:
            raise ValueError("Unexpected personal file: "+name)
    a.out.write_bytes(apk_pack.sign(entries, signing_key(a.key)))
    print(a.out, a.out.stat().st_size)


if __name__ == "__main__":
    main()
