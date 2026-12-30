"""Entry point executed by the APK's bundled ARM64 Python."""
import ctypes
import fcntl
import os
from pathlib import Path
import shutil
import subprocess
import sys

sys.path.insert(0, str(Path("pc/tools").resolve()))
import build_pc_runtime as build
import selfbuild
import x86cfg

native = Path(os.environ["RUNNER_APK_NATIVE"])
root = Path("work/pc-recomp")
python = [sys.executable, "-s", "-P", "-u"]


def smoke():
    print("@tools", flush=True)
    dis = x86cfg.LLVMDisasm(str(native))
    dis.bind(bytes.fromhex("89 d8"), 0x401000)
    n, asm = dis.decode(0x401000)
    if n != 2 or " ".join(asm.split()) != "mov eax, ebx":
        raise RuntimeError("LLVM x86 decoder failed")
    Path("tmp/check.cpp").write_text('#include <thread>\nextern "C" int check(){std::thread t([]{});t.join();return 5;}')
    _, error = build.compile_one(str(native/"librrclang.so"), "tmp/check.cpp", "tmp/check.o",
                                 ("--target=aarch64-linux-android29", "-fPIC", "-fno-emulated-tls"))
    if error:
        raise RuntimeError(error[:1500])
    Path("tmp/check.rsp").write_text("tmp/check.o\n")
    test = Path("tmp/check.so")
    test.unlink(missing_ok=True)
    build.link_mobile("tmp/check.rsp", str(test))
    test.chmod(0o400)
    if ctypes.CDLL(str(test.resolve())).check() != 5:
        raise RuntimeError("C++ test failed")
    print("LLVM x86, Clang, LLD and dlopen OK", flush=True)


def stage(source, dest, hashes):
    dest = Path(dest)
    dest.parent.mkdir(parents=True, exist_ok=True)
    part = dest.with_suffix(".part")
    shutil.copyfile(source, part)
    if selfbuild.sha256(part) not in hashes:
        raise ValueError("Unexpected input "+dest.name)
    os.replace(part, dest)


def compile_game(pc, jobs):
    print("@inputs", flush=True)
    game = "MirrorsEdge/Binaries/MirrorsEdge.exe"
    stage(pc/game, "work/pc/Binaries/MirrorsEdge.exe", [selfbuild.GAME_EXE])
    for name, hashes in selfbuild.CRT.items():
        stage(pc/"deps"/name, "work/pc-deps/"+name, hashes)
    for name, *_, digest in selfbuild.PHYSX + selfbuild.GAME_DLLS:
        stage(pc/"deps/rebased"/name, "work/pc-deps/rebased/"+name, [digest])
    for i, (name, binary, cat, *_) in enumerate(reversed(build.MODULES), 1):
        print("@catalog", i, len(build.MODULES), name, flush=True)
        dest = root/cat
        mark = dest.with_suffix(".checked")
        digest = selfbuild.sha256(binary)
        if dest.exists() and mark.exists() and mark.read_text() == digest:
            continue
        dest.parent.mkdir(parents=True, exist_ok=True)
        subprocess.run(python+["pc/tools/catalog.py", binary, "--llvm", str(native),
                               "--out", str(dest.parent)], check=True)
        mark.write_text(digest)
    subprocess.run(python+["pc/tools/build_pc_runtime.py", "--toolchain", "usr",
                           "--work", str(root), "--android", "ndk", "--jobs", str(jobs)], check=True)
    print("@verify", flush=True)
    lib = root/"bin-android/libmepc.so"
    lib.chmod(0o400)
    loaded = ctypes.CDLL(str(lib.resolve()), mode=os.RTLD_NOW)
    for fn in ("me_pc_main", "rt_android_set_window", "rt_android_set_foreground", "rt_android_key",
               "rt_android_mouse_move", "rt_android_turn", "rt_android_mouse_button", "rt_android_pad",
               "rt_shatter_register"):
        getattr(loaded, fn)
    os.replace(lib, "libmepc.so")
    print("@ready", flush=True)


if __name__ == "__main__":
    with open("build.lock", "w") as lock:
        fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        smoke()
        if len(sys.argv) > 1:
            compile_game(Path(sys.argv[1]), int(sys.argv[2]))
