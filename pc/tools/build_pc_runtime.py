"""Builds the lifted PC game for a Windows x64 host (bring-up): generated shards of the game and
of the CRT DLLs, the runtime, one executable.

From the project root:
  python -I outputs/mirrors-edge-native/pc/tools/build_pc_runtime.py \
      --toolchain work/toolchains/llvm-mingw/llvm-mingw-20261006-ucrt-x86_64 --work work/pc-recomp [--regen]

Expects catalogs in work/pc-recomp (game: catalog.json; msvcr80/, msvcp80/), the game in
work/pc/Binaries and the CRT DLLs in work/pc-deps. Output: work/pc-recomp/bin/me_pc.exe.
"""
import argparse
import hashlib
import concurrent.futures as cf
import glob
import os
import subprocess
import sys
import time

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
from build_metrics import PhaseTimer, worker_count  # noqa: E402

RUNTIME = os.path.normpath(os.path.join(HERE, "..", "runtime"))
CFLAGS = ["-O2", "-g0", "-fwrapv", "-ffp-contract=off", "-fno-strict-aliasing", "-Wno-unused-label",
          "-Wno-unused-variable", "-Wno-unused-but-set-variable", "-Wno-unused-function"]

# tag, binary to lift, catalog, guest module name, folder at run time (game | deps | rebased),
# DllMain at start-up (1) or on the first LoadLibrary (0). The PhysX DLLs all ask for 0x10000000:
# they are lifted from copies rebased with rebase_pe.py (0x20000000 + n * 0x01000000; the
# audio DLLs from 0x26000000).
MODULES = [
    ("msvcr80", "work/pc-deps/msvcr80.dll", "msvcr80/catalog.json", "msvcr80.dll", "deps", 1),
    ("msvcp80", "work/pc-deps/msvcp80.dll", "msvcp80/catalog.json", "msvcp80.dll", "deps", 1),
    ("physxloader", "work/pc-deps/rebased/PhysXLoader.dll", "physxloader/catalog.json", "physxloader.dll", "rebased", 0),
    ("physxcore", "work/pc-deps/rebased/PhysXCore.dll", "physxcore/catalog.json", "physxcore.dll", "rebased", 0),
    ("physxcooking", "work/pc-deps/rebased/PhysXCooking.dll", "physxcooking/catalog.json", "physxcooking.dll", "rebased", 0),
    ("nxcooking", "work/pc-deps/rebased/NxCooking.dll", "nxcooking/catalog.json", "nxcooking.dll", "rebased", 0),
    ("physxextensions", "work/pc-deps/rebased/PhysXExtensions.dll", "physxextensions/catalog.json", "physxextensions.dll", "rebased", 0),
    ("nxcharacter", "work/pc-deps/rebased/NxCharacter.dll", "nxcharacter/catalog.json", "nxcharacter.dll", "rebased", 0),
    # Ogg Vorbis decoding and resampling of the game's audio (static imports of the game).
    ("ogg", "work/pc-deps/rebased/ogg.dll", "ogg/catalog.json", "ogg.dll", "rebased", 0),
    ("vorbis", "work/pc-deps/rebased/vorbis.dll", "vorbis/catalog.json", "vorbis.dll", "rebased", 0),
    ("vorbisfile", "work/pc-deps/rebased/vorbisfile.dll", "vorbisfile/catalog.json", "vorbisfile.dll", "rebased", 0),
    ("vorbisenc", "work/pc-deps/rebased/vorbisenc.dll", "vorbisenc/catalog.json", "vorbisenc.dll", "rebased", 0),
    ("libresample", "work/pc-deps/rebased/libresample.dll", "libresample/catalog.json", "libresample.dll", "rebased", 0),
    # Bink video (static import of the game; several code sections, see pe32.code_blob).
    ("binkw32", "work/pc-deps/rebased/binkw32.dll", "binkw32/catalog.json", "binkw32.dll", "rebased", 0),
    ("game", "work/pc/Binaries/MirrorsEdge.exe", "catalog.json", "mirrorsedge.exe", "game", 0),
]


# PhysX's solver is x87 code and held the frame rate at 30 in heavy rooms (CHECKLIST.md). These keep the
# x87 stack in C locals, so it lives in machine registers. Only for modules that were tested with them:
# X86_X87_LOCAL drops the empty-register behaviour, and the lifter's finit, ffree and MMX still write ctx.
MODULE_FLAGS = {"physxcore": ("-DX86_RESTRICT=restrict", "-DX86_FLOAT_PLAIN=1", "-DX86_X87_LOCAL=1", "-DX86_X87_SLOTS=1")}


def write_module_table(path):
    """rt_modules_gen.c: the modules rt_main loads, in load order (the game last)."""
    lines = ['#include "rt.h"', ""]
    for tag, *_ in MODULES:
        lines.append(f"extern const X86FnEntry x86_fns_{tag}[];")
        lines.append(f"extern const uint32_t x86_fns_{tag}_count;")
    lines.append("")
    lines.append("const RtModuleSpec rt_module_specs[] = {")
    for tag, binary, _, name, kind, init in MODULES:
        lines.append(f'    {{"{name}", "{kind}", "{os.path.basename(binary)}", x86_fns_{tag}, &x86_fns_{tag}_count, {init}}},')
    lines.append("};")
    lines.append(f"const int rt_module_spec_count = {len(MODULES)};")
    new = "\n".join(lines) + "\n"
    if not os.path.exists(path) or open(path).read() != new:
        open(path, "w").write(new)


SHATTER = os.path.join(os.path.dirname(RUNTIME), "shatter")


def shatter_files(suffix):
    return sorted(os.path.join(root, f) for root, _, files in os.walk(SHATTER)
                  for f in files if f.endswith(suffix))


def shatter_jobs(obj_root):
    dest = os.path.join(obj_root, "shatter")
    os.makedirs(dest, exist_ok=True)
    sources = shatter_files(".cpp")
    if not sources:
        sys.exit("Missing pc/shatter sources")
    return [(src, os.path.join(dest, os.path.basename(src)[:-4] + ".o")) for src in sources]


APK_NATIVE = os.environ.get("RUNNER_APK_NATIVE")


def android_cpu_target(hwcap):
    # Linux arm64 HWCAP bits. LRCPC alone does not provide ARMv8.4 STLUR.
    lrcpc, ilrcpc, flagm = 1 << 15, 1 << 26, 1 << 27
    if hwcap & ilrcpc and hwcap & flagm and hwcap & lrcpc:
        return "armv8.4-a"
    if hwcap & lrcpc and hwcap & (1 << 8):  # atomics
        return "armv8.2-a+rcpc"
    return "armv8-a"


def local_android_target():
    import ctypes
    getauxval = ctypes.CDLL(None).getauxval
    getauxval.argtypes = [ctypes.c_ulong]
    getauxval.restype = ctypes.c_ulong
    return android_cpu_target(getauxval(16))  # AT_HWCAP

_header_digests = {}


def _digest(path):
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def compile_one(cc, src, obj, extra=()):
    """Compiles src unless obj was made from the same source, headers, compiler and flags.

    By content, not by date: RunnerBuilder unpacks the sources anew for every version of the program,
    with new dates, and the lifted C of the game (520 MB, minutes of clang) rarely changes. The
    object's key (SHA-256 of all of these) is kept next to it in <obj>.key."""
    # headers every file depends on (runtime files also on rt.h and the D3D9 bridge headers)
    headers = ["x86rt.h", "x86rt_module.h"] + (["rt.h", "rt_d3d9.h", "rt_d3d9_idx.h"]
                                               if os.path.dirname(os.path.abspath(src)) == RUNTIME else [])
    flags = list(extra)
    if APK_NATIVE:
        inc = os.path.abspath("ndk/sysroot/usr/include")
        flags += ["-nostdinc"]
        if src.endswith(".cpp"):
            flags += ["-isystem", inc+"/c++/v1"]
        for include in ("ndk/headers", inc+"/aarch64-linux-android", inc):
            flags += ["-isystem", include]
    if src.endswith(".cpp"):
        headers += ["rt.h"] + shatter_files((".h", ".hpp", ".inl"))
        flags += ["-std=c++17", "-D__SSE2__=1"]
        for directory in ("port", "port/neon", "shim"):
            flags += ["-I", os.path.join(SHATTER, directory)]
    if os.path.basename(src) == "rt_main.c" and "-fPIC" in flags:
        flags.extend(["-Dmain=me_pc_main", "-DRT_SHATTER"])  # Android: a library entry the app calls on its thread
    key = hashlib.sha256()
    key.update(repr((os.path.basename(cc), CFLAGS, flags)).encode())
    for h in headers:
        hp = os.path.join(RUNTIME, h)
        if os.path.exists(hp):
            if hp not in _header_digests:
                _header_digests[hp] = _digest(hp)
            key.update(_header_digests[hp].encode())
    key.update(_digest(src).encode())
    key = key.hexdigest()
    key_file = obj + ".key"
    if os.path.exists(obj) and os.path.exists(key_file) and open(key_file).read() == key:
        return obj, None
    r = subprocess.run([cc, *CFLAGS, *flags, "-I", RUNTIME, "-c", src, "-o", obj], capture_output=True, text=True)
    if r.returncode:
        return obj, r.stderr
    with open(key_file, "w") as f:
        f.write(key)
    return obj, None


# The lifter's own files: lifted C made by another version of them is made again (the generated
# folder keeps the stamp of what made it, see lifter_stamp).
LIFTER_FILES = ("lift.py", "gen_module.py", "xflags.py", "eh.py", "pe32.py", "x86cfg.py")


def lifter_stamp(binary, catalog):
    h = hashlib.sha256()
    for f in LIFTER_FILES:
        h.update(_digest(os.path.join(HERE, f)).encode())
    for path in (binary, catalog):
        h.update(_digest(path).encode() if os.path.exists(path) else b"-")
    return h.hexdigest()


def cost(job):
    """A rough compile time, so that the longest files start first and none is left alone at the
    end: the size of the source, and PhysX's x87 code in registers (MODULE_FLAGS) about 4 times
    slower per byte."""
    size = os.path.getsize(job[0])
    return size * (4 if len(job) > 2 and job[2] else 1)


def link_mobile(rsp, lib):
    # The LLD multicall binary selects ELF mode from argv[0].
    root = "ndk/sysroot/usr/lib/aarch64-linux-android"
    api = root + "/29"
    subprocess.run(["ld.lld", "-EL", "-m", "aarch64linux", "-shared", "--no-undefined",
                    "--fix-cortex-a53-843419", "-z", "now", "-z", "relro", "-z", "max-page-size=16384",
                    "--hash-style=gnu", "--eh-frame-hdr", "-Bsymbolic", "-soname", "libmepc.so",
                    "-o", lib, api+"/crtbegin_so.o", "@"+str(rsp), "-L"+api, "--start-group",
                    root+"/libc++_static.a", root+"/libc++abi.a", "ndk/rt/aarch64/libunwind.a",
                    "ndk/rt/libclang_rt.builtins-aarch64-android.a", "--end-group",
                    "-llog", "-landroid", "-ldl", "-lm", "-lc", api+"/crtend_so.o"],
                   executable=os.path.join(APK_NATIVE, "librrlld.so"), check=True)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--toolchain", required=True)
    ap.add_argument("--work", required=True)
    ap.add_argument("--regen", action="store_true", help="regenerate the lifted C even if present")
    ap.add_argument("--regen-only", help="comma-separated module tags to regenerate")
    ap.add_argument("--jobs", type=int, default=worker_count())
    ap.add_argument("--android-cpu", choices=("armv8-a", "armv8.2-a+rcpc", "armv8.4-a"), default="armv8-a")
    ap.add_argument("--android", metavar="NDK", help="build libmepc.so for Android ARM64 with this NDK "
                    "(the lifted C is generated with --toolchain's LLVM as usual)")
    args = ap.parse_args()
    if args.jobs < 1:
        ap.error("--jobs must be positive")
    print(f"[workers] {args.jobs}", flush=True)
    timer = PhaseTimer()
    timer.start("translation")
    bindir = os.path.join(args.toolchain, "bin")
    cc = os.path.join(bindir, "x86_64-w64-mingw32-clang" + (".exe" if os.name == "nt" else ""))
    extra = ()
    gen_root = os.path.join(args.work, "gen")
    obj_root = os.path.join(args.work, "obj")
    host_file = "rt_host_win.c"
    if args.android:
        if APK_NATIVE:
            bindir = APK_NATIVE
            cc = os.path.join(APK_NATIVE, "librrclang.so")
        else:
            # one prebuilt folder per NDK: windows-x86_64, linux-x86_64 or darwin-x86_64
            found = glob.glob(os.path.join(glob.escape(args.android), "toolchains", "llvm", "prebuilt", "*", "bin", "clang*"))
            found = [p for p in found if os.path.basename(p) in ("clang", "clang.exe")]
            if not found:
                sys.exit(f"no clang in the NDK at {args.android}")
            cc = found[0]
        # API 29: native ELF TLS instead of emulated TLS (__emutls_get_address on every
        # rt_thread_self() was ~8% of the game threads on the device; Android 10+ only).
        # A Windows-built APK may be moved to another device. Without
        # an explicit target, use the common ARM64 baseline.
        target = local_android_target() if APK_NATIVE else args.android_cpu
        print("[cpu]", target, flush=True)
        extra = ("--target=aarch64-linux-android29", "-march=" + target, "-fPIC", "-fno-emulated-tls")
        obj_root = os.path.join(args.work, "obj-android-" + ("v84" if target == "armv8.4-a" else target))
        host_file = "rt_host_android.c"
    t0 = time.time()

    regen = set(args.regen_only.split(",")) if args.regen_only else None
    for name, binary, cat, *_ in MODULES:
        out = os.path.join(gen_root, name)
        stamp_file = os.path.join(out, ".lifter")
        stamp = lifter_stamp(binary, os.path.join(args.work, cat))
        current = os.path.exists(os.path.join(out, f"dispatch_{name}.c")) and os.path.exists(stamp_file) and \
            open(stamp_file).read() == stamp
        if args.regen or (regen and name in regen) or not current:
            subprocess.run([sys.executable, *(["-P", "-s"] if APK_NATIVE else ["-I"]), os.path.join(HERE, "gen_module.py"), binary, "--llvm", bindir,
                            "--catalog", os.path.join(args.work, cat), "--name", name, "--out", out,
                            "--jobs", str(1 if APK_NATIVE else args.jobs)], check=True)
            with open(stamp_file, "w") as f:
                f.write(stamp)

    os.makedirs(gen_root, exist_ok=True)
    write_module_table(os.path.join(gen_root, "rt_modules_gen.c"))
    jobs = [(os.path.join(gen_root, "rt_modules_gen.c"), os.path.join(obj_root, "rt_modules_gen.o"))]
    os.makedirs(obj_root, exist_ok=True)
    for name, *_ in MODULES:
        src_dir = os.path.join(gen_root, name)
        od = os.path.join(obj_root, name)
        os.makedirs(od, exist_ok=True)
        for f in sorted(os.listdir(src_dir)):
            if f.endswith(".c"):
                jobs.append((os.path.join(src_dir, f), os.path.join(od, f[:-2] + ".o"), MODULE_FLAGS.get(name, ())))
    od = os.path.join(obj_root, "runtime")
    os.makedirs(od, exist_ok=True)
    for f in ("rt_core.c", "rt_kernel32.c", "rt_sync.c", "rt_files.c", "rt_user32.c", "rt_d3d9.c", "rt_d3d9_gen.c", "rt_physx_support.c", "rt_dinput.c", "rt_ue3.c", "rt_openal.c", "rt_stubs.c", host_file, "rt_main.c"):
        jobs.append((os.path.join(RUNTIME, f), os.path.join(od, f[:-2] + ".o")))

    if args.android:
        jobs.extend(shatter_jobs(obj_root))

    timer.start("compilation")
    print(f"compiled 0/{len(jobs)}", flush=True)
    errors = 0
    with cf.ThreadPoolExecutor(args.jobs) as ex:
        futures = [ex.submit(compile_one, cc, j[0], j[1], tuple(extra) + (j[2] if len(j) > 2 else ()))
                   for j in sorted(jobs, key=cost, reverse=True)]
        for i, fut in enumerate(cf.as_completed(futures)):
            obj, err = fut.result()
            if err:
                errors += 1
                print(f"error in {obj}:\n{err[:3000]}")
            if (i + 1) % 5 == 0 or i + 1 == len(jobs):
                print(f"compiled {i + 1}/{len(jobs)} ({time.time() - t0:.0f} s)", flush=True)
    timer.start("link")
    if errors:
        sys.exit(f"{errors} files failed to compile")

    if args.android:
        lib = os.path.join(args.work, "bin-android", "libmepc.so")
        os.makedirs(os.path.dirname(lib), exist_ok=True)
        rsp = os.path.join(obj_root, "link.rsp")
        with open(rsp, "w") as fp:
            for j in jobs:
                fp.write(j[1].replace("\\", "/") + "\n")
        if APK_NATIVE:
            link_mobile(rsp, lib)
        else:
            subprocess.run([cc, "--driver-mode=g++", "-static-libstdc++", "-Wl,--no-undefined",
                            "--target=aarch64-linux-android29", "-shared", f"@{rsp}", "-o", lib,
                            "-Wl,-z,max-page-size=16384", "-Wl,-Bsymbolic", "-llog", "-landroid", "-ldl", "-lm"], check=True)
        timer.start(None)
        print(f"built {lib} in {time.time() - t0:.0f} s")
        return
    exe = os.path.join(args.work, "bin", "me_pc.exe")
    os.makedirs(os.path.dirname(exe), exist_ok=True)
    rsp = os.path.join(obj_root, "link.rsp")
    with open(rsp, "w") as fp:
        for j in jobs:
            fp.write(j[1].replace("\\", "/") + "\n")
    subprocess.run([cc, f"@{rsp}", "-o", exe, "-Wl,--stack,8388608", "-lwinmm"], check=True)
    timer.start(None)
    print(f"built {exe} in {time.time() - t0:.0f} s")


if __name__ == "__main__":
    main()
