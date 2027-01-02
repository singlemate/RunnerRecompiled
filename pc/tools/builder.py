"""The core of RunnerBuilder: from a GOG copy of Mirror's Edge to a folder ready for the tablet.

The windows of the program (pc/tools/builder-gui) only collect the two paths, run this file and show
its output, so a port to another system needs a new window and a new entry in HOSTS, not a new builder.
Lines that start with "==" name the current stage; the rest is the log. See pc/BUILDER.md.

  python -I -X utf8 -u pc/tools/builder.py --game "C:/GOG Games/Mirror's Edge" --out ready \
      --home C:/RunnerBuilder --accept-android-terms

Everything derived from the game stays in --home and --out: never publish or share them.
"""
import argparse
import hashlib
import os
import re
import shutil
import sys
import subprocess
import threading
import urllib.request
import zipfile

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
from build_metrics import PhaseTimer  # noqa: E402
import gog_import
import redist  # noqa: E402
import remotezip  # noqa: E402
import selfbuild  # noqa: E402

REPO = os.path.normpath(os.path.join(HERE, "..", ".."))
GOOGLE = "https://dl.google.com/android/repository/"

# Windows and Linux downloads. macOS uses locally installed tools.
# Only the files the build uses come out of each archive (remotezip.py): about 100 MB instead of 920.
# Each tool: folder under --home, file that proves it is there, URL, SHA-256 of the archive's list of
# files (it holds the CRC-32 of every file, and each file is checked against it), the folder inside
# the archive, and which of its files to take.
HOSTS = {
    "linux": [
        ("android-ndk", "toolchains/llvm/prebuilt/linux-x86_64/bin/clang",
         GOOGLE + "android-ndk-r30-linux.zip",
         "519855930c20f10ff87519736e813432eb3ec742c24dfb373922f9f747d8172d", "android-ndk-r30/",
         r"toolchains/llvm/prebuilt/linux-x86_64/(bin/(clang-21|lld)"
         r"|lib/clang/21/include/.*|lib/clang/21/lib/linux/(libclang_rt\.builtins-aarch64-android\.a|aarch64/lib(unwind|atomic)\.a)"
         r"|sysroot/usr/lib/aarch64-linux-android/(libc\+\+(_static|abi)\.a|29/libc\+\+\.a)"
         r"|sysroot/usr/include/.*|sysroot/usr/lib/aarch64-linux-android/29/(crtbegin_so\.o|crtend_so\.o|lib(c|m|dl|log|android)\.so))"),
    ],
    "win32": [
        ("llvm-mingw", "bin/libLLVM-23.dll",
         "https://github.com/mstorsjo/llvm-mingw/releases/download/20261006/llvm-mingw-20261006-ucrt-x86_64.zip",
         "9d60ce75bbfa316627471dcef858a8d05434554a86e4c8afb92188b8f6c4b704", "llvm-mingw-20261006-ucrt-x86_64/",
         r"bin/(libLLVM-23|libc\+\+|libunwind|libwinpthread-1)\.dll"),
        ("android-ndk", "toolchains/llvm/prebuilt/windows-x86_64/bin/clang.exe",
         GOOGLE + "android-ndk-r30-windows.zip",
         "6ab691b7002ff16f153ed020be267d418f436566f58f1d320d41a530505e205c", "android-ndk-r30/",
         r"toolchains/llvm/prebuilt/windows-x86_64/(bin/(clang\.exe|ld\.lld\.exe|libwinpthread-1\.dll|libxml2\.dll)"
         r"|lib/clang/21/include/.*|lib/clang/21/lib/linux/(libclang_rt\.builtins-aarch64-android\.a|aarch64/lib(unwind|atomic)\.a)"
         r"|sysroot/usr/lib/aarch64-linux-android/(libc\+\+(_static|abi)\.a|29/libc\+\+\.a)"
         r"|sysroot/usr/include/.*|sysroot/usr/lib/aarch64-linux-android/29/(crtbegin_so\.o|crtend_so\.o|lib(c|m|dl|log|android)\.so))"),
    ],
}
# Microsoft's current Visual C++ 2005 installer. It is only unpacked, never run.
VCREDIST = ("https://download.microsoft.com/download/8/B/4/8B42259F-5D70-43F4-AC2E-4B208FD8D66A/vcredist_x86.EXE",
            "8648c5fc29c44b9112fe52f9a33f80e7fc42d10f3b5b42b2121542a13e44adfd")
# NVIDIA's PhysX System Software with Engine/v2.8.0. Also only unpacked.
PHYSX = ("https://us.download.nvidia.com/Windows/9.23.1019/PhysX_9.23.1019_SystemSoftware.exe",
         "9b42b84e881769d681e09f62a1b51532616b2e6a2d5d99d0ccae6eb5fbbc208c")
GAME_DIRS = ("Binaries", "Engine", "TdGame")
NEED_FREE_GB = 16  # tools 0.3, build about 2, the ZIP of the game 11.5, plus room

README = """\
Mirror's Edge для Android — подготовлено из вашей копии игры

В этой папке:
  RunnerRecompiled-pc-personal.apk  приложение
  MirrorsEdge-GOG.zip               файлы вашей игры

Что сделать:
1. Скопируйте APK и MirrorsEdge-GOG.zip на устройство, например в папку Download.
2. Установите APK. Android попросит разрешить установку из этого источника.
3. Откройте приложение и выберите MirrorsEdge-GOG.zip, когда оно попросит архив игры.
4. Начните с системного драйвера. На Mali попробуйте профиль Mali-G57 в настройках графики.
   Turnip предназначен для совместимых устройств Adreno.

Android 10+, ARM64, Vulkan 1.3. Совместимость зависит от драйвера.

APK и архив содержат данные вашей лицензионной копии игры. Держите их у себя:
не публикуйте и не передавайте другим людям.
"""


LANG = "ru"
_table = {}


def set_language(code):
    """The tables are next to the window's sources; Russian text is the key and the fallback."""
    global LANG
    LANG = code
    path = os.path.join(HERE, "builder-gui", "i18n", f"{code}.txt")
    if not os.path.isfile(path):
        return
    with open(path, encoding="utf-8") as f:
        for line in f:
            key, _, value = line.rstrip("\n").partition("\t")
            _table[key.replace("\\\\", "\\")] = value.replace("\\n", "\n").replace("\\\\", "\\")


def t(text, /, **values):
    text = _table.get(text, text)
    return text.format(**values) if values else text


def stage(text):
    print(f"== {text}", flush=True)


def stop(text):
    print("\n" + t("ОШИБКА: {text}", text=text), flush=True)
    sys.exit(1)


def check_game(game):
    exe = os.path.join(game, "Binaries", "MirrorsEdge.exe")
    if not os.path.isfile(exe):
        stop(t("В этой папке нет Binaries\\MirrorsEdge.exe. Укажите папку, куда установлена игра из GOG."))
    for name in GAME_DIRS:
        if not os.path.isdir(os.path.join(game, name)):
            stop(t("В папке игры не хватает каталога {name}. Переустановите игру через GOG.", name=name))
    if selfbuild.sha256(exe) != selfbuild.GAME_EXE:
        stop(t("Этот MirrorsEdge.exe не из поддерживаемой версии GOG. Копии из Steam, EA и с дисков не подходят."))


def ensure_physx(home):
    """The folder with the PhysX 2.8.0 DLLs, or None when they are in the system."""
    _, missing = selfbuild.locate_libraries()
    if all(name in selfbuild.CRT for name in missing):
        return None
    target = os.path.join(home, "redist", "physx")
    _, missing = selfbuild.locate_libraries(physx_dir=target)
    if all(name in selfbuild.CRT for name in missing):
        return target
    stage(t("Скачивание PhysX"))
    os.makedirs(os.path.join(home, "redist"), exist_ok=True)
    installer = os.path.join(home, "redist", "physx.exe")
    download(PHYSX[0], installer, "sha256", PHYSX[1])
    left = redist.extract_7z(installer, {p[1]: p[0] for p in selfbuild.PHYSX}, target)
    os.remove(installer)
    if left:
        stop(t("В установщике PhysX нет нужных файлов: ") + ", ".join(left))
    return target


def ensure_crt(home):
    """The folder with the Visual C++ 2005 DLLs, or None when they are in the system."""
    _, missing = selfbuild.locate_libraries()
    if not any(name in selfbuild.CRT for name in missing):
        return None
    target = os.path.join(home, "redist", "crt")
    _, missing = selfbuild.locate_libraries(crt_dir=target)
    if not any(name in selfbuild.CRT for name in missing):
        return target
    stage(t("Скачивание библиотек Visual C++ 2005"))
    os.makedirs(os.path.join(home, "redist"), exist_ok=True)
    installer = os.path.join(home, "redist", "vcredist_x86.exe")
    download(VCREDIST[0], installer, "sha256", VCREDIST[1])
    left = redist.extract(installer, {want[1]: name for name, want in selfbuild.CRT.items()}, target)
    os.remove(installer)
    if left:
        stop(t("В установщике Visual C++ нет нужных файлов: ") + ", ".join(left))
    return target


def download(url, target, kind, want):
    name = os.path.basename(target)
    h = hashlib.new(kind) if kind else None
    request = urllib.request.Request(url, headers={"User-Agent": "RunnerBuilder"})
    with urllib.request.urlopen(request, timeout=60) as r, open(target, "wb") as f:
        total = int(r.headers.get("Content-Length") or 0)
        done = shown = 0
        for chunk in iter(lambda: r.read(1 << 20), b""):
            f.write(chunk)
            done += len(chunk)
            if h:
                h.update(chunk)
            percent = done * 100 // total if total else 0
            if percent >= shown + 10:
                shown = percent - percent % 10
                print(f"  {name}: {shown}%", flush=True)
    if h and h.hexdigest() != want:
        os.remove(target)
        stop(t("Файл {name} скачался с другой контрольной суммой. Запустите сборку снова.", name=name))


def mac_tools():
    from x86cfg import LLVMDisasm
    prefix = os.environ.get("HOMEBREW_PREFIX") or (
        "/opt/homebrew" if os.path.isdir("/opt/homebrew") else "/usr/local")
    llvm = os.environ.get("LLVM_PREFIX") or os.path.join(prefix, "opt", "llvm")
    ndk = (os.environ.get("ANDROID_NDK_HOME") or os.environ.get("ANDROID_NDK_ROOT")
           or os.path.join(prefix, "share", "android-ndk"))
    llvm, ndk = map(os.path.abspath, (llvm, ndk))
    try:
        decoder = LLVMDisasm(os.path.join(llvm, "bin"))
        decoder.bind(b"\x90", 0)
        if decoder.decode(0)[0] != 1:
            raise RuntimeError("x86 disassembly failed")
    except (OSError, AttributeError, RuntimeError) as e:
        stop(f"LLVM: {e} (brew install llvm / LLVM_PREFIX)")
    bindir = os.path.join(ndk, "toolchains", "llvm", "prebuilt", "darwin-x86_64", "bin")
    for name in ("clang", "ld.lld"):
        if not os.access(os.path.join(bindir, name), os.X_OK):
            stop(f"Android NDK: {name} missing in {bindir} (brew install --cask android-ndk / ANDROID_NDK_HOME)")
    return llvm, ndk


def ensure_tools(home, accepted):
    if sys.platform == "linux":
        from x86cfg import LLVMDisasm
        if os.uname().machine != "x86_64":
            stop("Linux x86_64 required")
        LLVMDisasm("/usr/bin")
    if sys.platform == "darwin":
        return mac_tools()
    tools = os.path.join(home, "tools")
    # Earlier versions downloaded these, or unpacked whole archives (about 4 GB); nothing uses them now.
    for old in ("jdk", "android-sdk", "tools.old"):
        shutil.rmtree(os.path.join(tools, old), ignore_errors=True)
    shutil.rmtree(os.path.join(home, "tools.old"), ignore_errors=True)
    for name in os.listdir(tools) if os.path.isdir(tools) else ():
        if name.endswith(".part"):
            shutil.rmtree(os.path.join(tools, name), ignore_errors=True)
    # A folder counts as ready only with the mark of this listing: the full trees of 0.2.x have the
    # same names and proof files, so without the mark they would stay.
    def listing_mark(folder, listing):
        # The NDK subset now includes static libc++ for Shatter.
        return ".listing-" + listing[:16] + ("-cxx" if folder == "android-ndk" else "")

    def ready(spec):
        folder, binary, _, listing, *_ = spec
        root = os.path.join(tools, folder)
        required = [binary, listing_mark(folder, listing)]
        if sys.platform == "linux" and folder == "android-ndk":
            for name in ("clang", "ld.lld"):
                path = os.path.join(root, os.path.dirname(binary), name)
                if not os.path.isfile(path) or not os.access(path, os.X_OK) or not os.stat(path).st_size:
                    return False
        if folder == "android-ndk":
            libs = "toolchains/llvm/prebuilt/" + ("linux" if sys.platform=="linux" else "windows") + "-x86_64/sysroot/usr/lib/aarch64-linux-android/"
            required.extend(libs + name for name in ("29/libc++.a", "libc++_static.a", "libc++abi.a"))
        return all(os.path.isfile(os.path.join(root, item)) for item in required)

    absent = [t for t in HOSTS[sys.platform] if not ready(t)]
    if absent and not accepted:
        stop(t("Для скачивания Android SDK и NDK нужно принять условия Google (--accept-android-terms)."))
    for number, (folder, _, url, listing, inside, keep) in enumerate(absent, 1):
        stage(t("Скачивание инструментов {number} из {total}", number=number, total=len(absent)))
        name = url.rsplit("/", 1)[1]
        pattern = re.compile(keep)
        shown = [0]

        def choose(path):
            rest = path[len(inside):] if path.startswith(inside) else ""
            return rest if rest and pattern.fullmatch(rest) else None

        def progress(done, total):
            percent = done * 100 // max(total, 1)
            if percent >= shown[0] + 10:
                shown[0] = percent - percent % 10
                print(f"  {name}: {shown[0]}%", flush=True)

        target = os.path.join(tools, folder)
        partial = target + ".part"
        shutil.rmtree(partial, ignore_errors=True)
        remotezip.fetch(url, choose, partial, listing, progress)
        if sys.platform == "linux":
            # The ZIP aliases are symlinks. Use their actual ELF targets.
            bindir = os.path.join(partial, "toolchains/llvm/prebuilt/linux-x86_64/bin")
            for src, dst in (("clang-21", "clang"), ("lld", "ld.lld")):
                path = os.path.join(bindir, dst)
                os.rename(os.path.join(bindir, src), path)
                os.chmod(path, 0o755)
        open(os.path.join(partial, listing_mark(folder, listing)), "w").close()
        shutil.rmtree(target, ignore_errors=True)
        os.replace(partial, target)
    llvm = "/usr" if sys.platform == "linux" else os.path.join(tools, "llvm-mingw")
    return llvm, os.path.join(tools, "android-ndk")


def zip_game(game, target):
    tmp = target + ".part"
    files = [(os.path.join(base, f), os.path.relpath(os.path.join(base, f), game))
             for name in GAME_DIRS for base, _, names in os.walk(os.path.join(game, name)) for f in names]
    total = sum(os.path.getsize(path) for path, _ in files)
    done = shown = 0
    print(t("  архив игры: {shown}%", shown=0), flush=True)
    # Stored, not deflated: the packages of the game are already compressed.
    with zipfile.ZipFile(tmp, "w", zipfile.ZIP_STORED, allowZip64=True) as z:
        for path, rel in files:
            z.write(path, rel.replace(os.sep, "/"))
            done += z.filelist[-1].file_size
            percent = done * 100 // max(total, 1)
            if percent >= shown + 2 or (percent == 100 and shown < 100):
                shown = percent
                print(t("  архив игры: {shown}%", shown=shown), flush=True)
    os.replace(tmp, target)


class DeviceJob(threading.Thread):
    """Puts the app on the device while the game code is being built: the user's own libraries in the
    published app first (no game code: the build has not made it yet), then the game files through it,
    and the finished app over it at the end. Runs beside selfbuild.py; its lines start with
    device.PREFIX."""

    def __init__(self, args, home, game, workspace, shell, key, final, built):
        super().__init__(daemon=True)
        self.args, self.home, self.game, self.workspace = args, home, game, workspace
        self.shell, self.key, self.final, self.built = shell, key, final, built
        self.ok = self.ok_build = False
        self.cpu_ready = threading.Event()
        self.target = "armv8-a"

    def run(self):
        import device
        device.builder.set_language(self.args.lang)
        device.PREFIX = "[device] "
        try:
            a = self.args
            try:
                adb = device.open_device(self.home, None, a.serial, a.pair, a.code, a.connect)
                self.target = device.cpu_target(adb)
            finally:
                self.cpu_ready.set()
            deps = os.path.join(self.workspace, "work", "pc-deps")
            ready = os.path.join(deps, ".ready")
            while not os.path.exists(ready):  # selfbuild.py makes the libraries in its first seconds
                if self.built.wait(1):
                    if not os.path.exists(ready):
                        return
            import apk_pack
            first = os.path.join(self.workspace, "RunnerRecompiled-first.apk")
            apk_pack.pack(self.shell, None, deps, self.key, first)
            device.install(adb, first, self.home, "bootstrap")
            device.send_game(adb, self.game, self.home)
            device.say(t("Копирование закончено, ждёт сборки приложения"))
            self.built.wait()
            if not self.ok_build or not os.path.isfile(self.final):
                return
            device.install(adb, self.final, self.home, "final")
            device.say(t("Готово: откройте приложение на устройстве"))
            self.ok = True
        except SystemExit:
            pass  # stop() printed the reason
        except Exception as e:  # noqa: BLE001 - shown to the user, the build goes on
            print(f"{device.PREFIX}{t('ОШИБКА: {text}', text=e)}", flush=True)


def work_lock():
    # Keep the handle alive until the build or transfer is done.
    if sys.platform in ("linux", "darwin") and not os.environ.get("RUNNER_APK_NATIVE"):
        import fcntl
        handle = open(os.path.expanduser("~/.runnerbuilder-work.lock"), "a")
        try:
            fcntl.flock(handle, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except BlockingIOError:
            handle.close()
            stop("RunnerBuilder is already building or updating.")
        return handle


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--game", required=True, help="папка установленной игры из GOG")
    ap.add_argument("--out", required=True, help="куда положить готовые файлы")
    ap.add_argument("--home", required=True, help="папка инструментов, ключа и промежуточной сборки")
    ap.add_argument("--accept-android-terms", action="store_true", help="условия Android SDK приняты")
    ap.add_argument("--keep-build", action="store_true", help="(прежний параметр, сборка теперь хранится всегда)")
    ap.add_argument("--clean-build", action="store_true", help="удалить промежуточную сборку после завершения")
    # Install on a device while building: the game files go to it during the translation and
    # compilation, the finished app is installed over the first one at the end. No ZIP then.
    ap.add_argument("--device", action="store_true", help="сразу установить на устройство (USB или Wi-Fi)")
    ap.add_argument("--pair", help="адрес и порт сопряжения (отладка по Wi-Fi), вместе с --code")
    ap.add_argument("--code", help="код сопряжения")
    ap.add_argument("--connect", help="адрес и порт устройства (отладка по Wi-Fi)")
    ap.add_argument("--serial", help="устройство из adb devices")
    ap.add_argument("--zip", action="store_true", help="сделать ZIP игры и при установке на устройство")
    ap.add_argument("--lang", default="ru", help="язык сообщений: ru, en, de, fr, es, pt, pl, zh")
    ap.add_argument("--jobs", type=int, help="override automatic worker count")
    args = ap.parse_args()
    lock = work_lock()
    if args.jobs is not None and args.jobs < 1:
        ap.error("--jobs must be positive")
    timer = PhaseTimer()
    timer.start("preflight")
    set_language(args.lang)
    if sys.platform not in HOSTS and sys.platform != "darwin":
        stop("Supported build hosts: Windows, Linux x86_64 and macOS.")
    if sys.platform == "linux":
        os.umask(0o077)
    game, out, home = (os.path.abspath(p) for p in (args.game, args.out, args.home))
    if sys.platform == "win32" and not (home.isascii() and HERE.isascii()):
        stop(t("Рабочая папка должна быть без русских букв в пути: {home}", home=home))

    with gog_import.source(game, home, download, stage, NEED_FREE_GB << 30) as source:
        build(args, timer, source, home, out)


def build(args, timer, game, home, out):
    stage(t("Проверка файлов игры"))
    check_game(game)
    os.makedirs(out, exist_ok=True)
    os.makedirs(home, exist_ok=True)
    free = shutil.disk_usage(home).free / 2 ** 30
    if free < NEED_FREE_GB:
        stop(t("На диске свободно {free} ГБ, а нужно {need} ГБ.", free=f"{free:.0f}", need=NEED_FREE_GB))

    timer.start("tool setup")
    llvm, ndk = ensure_tools(home, args.accept_android_terms)
    if sys.platform == "linux":
        bindir = os.path.join(ndk, "toolchains/llvm/prebuilt/linux-x86_64/bin")
        for name in ("clang", "ld.lld"):
            subprocess.run([os.path.join(bindir, name), "--version"], check=True, timeout=30)
        if args.device:
            import device
            device.builder.set_language(args.lang)
            adb = device.ensure_adb(home)
            subprocess.run([adb, "version"], check=True, timeout=30)
    crt, physx = ensure_crt(home), ensure_physx(home)

    stage(t("Сборка приложения из вашей копии игры (от 5 минут до получаса)"))
    timer.start("personal build")
    prebuilt = os.path.join(REPO, "prebuilt")
    shell = os.path.join(prebuilt, "RunnerRecompiled-shell.apk")
    # Kept between runs and versions of the program: the lifted code and the compiled objects are
    # reused by content (build_pc_runtime.py), so an update builds in a minute or two.
    from update_identity import CACHE
    workspace = os.path.join(home, "build" if CACHE == "arm64-040-2" else "build-" + CACHE)
    # Keep the key of earlier builds (keytool), so that a new APK installs over the old one.
    key = os.path.join(home, "personal-key.p12")
    if not os.path.isfile(key):
        key = os.path.join(home, "personal-key.json")
    if not os.path.isfile(key):
        import apk_pack  # the key must exist before the first app goes to the device
        apk_pack.load_key(key)
    final = os.path.join(workspace, "RunnerRecompiled-pc-personal.apk")
    built = threading.Event()
    device_job = None
    if args.device:
        # Do not let a previous build's ready marker race the new library checks.
        ready = os.path.join(workspace, "work", "pc-deps", ".ready")
        if os.path.isfile(ready):
            os.remove(ready)
        device_job = DeviceJob(args, home, game, workspace, shell, key, final, built)
        device_job.start()
    try:
        # A failed or slow device connection must not block a portable build.
        target = device_job.target if device_job and device_job.cpu_ready.wait(8) else "armv8-a"
        subprocess.run([sys.executable, "-I", "-X", "utf8", "-u", os.path.join(HERE, "selfbuild.py"), "--game", game,
                        "--android-cpu", target,
                        *(["--crt", crt] if crt else []), *(["--physx", physx] if physx else []),
                        "--shell", shell,
                        "--toolchain", llvm, "--ndk", ndk,
                        "--workspace", workspace, "--keystore", key,
                        *(["--jobs", str(args.jobs)] if args.jobs else [])], check=True)
        if device_job:
            device_job.ok_build = True
    finally:
        built.set()
        if device_job and not device_job.ok_build:
            device_job.join()

    timer.start("output")
    stage(t("Подготовка папки для устройства"))
    try:
        shutil.copyfile(final, os.path.join(out, "RunnerRecompiled-pc-personal.apk"))
    finally:
        if device_job:
            if device_job.is_alive():
                stage(t("Ожидание копирования на устройство"))
            timer.start("device wait")
            device_job.join()
    if not args.device or args.zip:
        timer.start("game ZIP")
        archive = os.path.join(out, "MirrorsEdge-GOG.zip")
        if not (os.path.isfile(archive) and os.path.samefile(args.game, archive)):
            zip_game(game, archive)
    for name in os.listdir(prebuilt):
        if name.startswith("turnip-") and name.endswith(".zip"):
            shutil.copyfile(os.path.join(prebuilt, name), os.path.join(out, name))
    with open(os.path.join(out, t("КАК УСТАНОВИТЬ.txt")), "w", encoding="utf-8-sig", newline="\r\n") as f:
        f.write(README if LANG == "ru" else t("README"))
    if args.clean_build:
        shutil.rmtree(workspace, ignore_errors=True)
    if device_job and not device_job.ok:
        print(f"APK_READY {out}", flush=True)
        stop(t("Приложение собрано, но установить его на устройство не удалось (причина выше). "
               "Нажмите «Установить на устройство…», чтобы повторить без новой сборки."))
    timer.start(None)
    stage(t("Готово"))
    print(f"DONE {out}", flush=True)
    if device_job:
        print("INSTALLED", flush=True)


if __name__ == "__main__":
    try:
        main()
    except subprocess.CalledProcessError as e:
        stop(t("Шаг сборки завершился с кодом {code}. Подробности в журнале выше.", code=e.returncode))
    except OSError as e:
        stop(str(e))
