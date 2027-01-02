"""Installs the shared APK and private runtime on an Android device and copies the game files to it, over USB or Wi-Fi.

RunnerBuilder runs this after a build, so that nothing has to be copied to the device by hand:

  python -I -X utf8 -u pc/tools/device.py --apk ready/RunnerBuilder.apk \
      --game "C:/GOG Games/Mirror's Edge" --home C:/RunnerBuilder [--pair 192.168.1.5:37011 --code 123456] \
      [--connect 192.168.1.5:41061]

adb comes out of Google's platform-tools (only adb.exe and its two DLLs, through remotezip.py).
The app writes the game files itself: it is started with the extra receiveFromPc and listens on a
local socket that only adbd may reach (PcSetup.receive); files that adb pushed into Android/data
would belong to the shell user, and the app may not be able to read them. The protocol is in
PcSetup.java. Files already on the device with matching size and CRC-32 are skipped, so a second run resumes.
"""
import argparse
import os
import re
import socket
import sqlite3
import struct
import subprocess
import sys
import time
import zlib
from contextlib import closing

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import builder  # noqa: E402
import remotezip  # noqa: E402
import install_diagnostics as diagnostics  # noqa: E402
from builder import stage, stop, t  # noqa: E402

import runtime_bundle as bundle
PACKAGE = bundle.MOBILE
SOCKET = PACKAGE + ".receive"
GAME_DIRS = ("Binaries", "Engine", "TdGame")
# platform-tools for Windows: URL, SHA-256 of the archive's list of files, the folder inside it.
PLATFORM_TOOLS = (builder.GOOGLE + "platform-tools_r37.0.1-win.zip",
                  "3ecd42407d52e5e1eb9d45650b9f59e16e189cb50d35b7ef9f411af5e5b21c0a", "platform-tools/")
ADB_FILES = r"(adb\.exe|AdbWinApi\.dll|AdbWinUsbApi\.dll)"
# While RunnerBuilder builds, this runs beside the build in the same output: then every line of it
# starts with this mark, and the window shows them apart from the build's own stages.
PREFIX = ""


def say(text):
    if PREFIX:
        print(PREFIX + text, flush=True)
    else:
        stage(text)


def ensure_adb(home, override=None):
    if override:
        return override
    if sys.platform == "darwin":
        adb = builder.shutil.which("adb")
        if not adb:
            stop("adb missing from PATH (brew install --cask android-platform-tools)")
        return adb
    folder = os.path.join(home, "tools", "platform-tools")
    if sys.platform == "linux":
        adb = os.path.join(folder, "adb")
        url = builder.GOOGLE + "platform-tools_r37.0.1-linux.zip"
        listing = "3b99a3f2867c26f81dac5abd95258356b0e931748ce780ef758caac1f811d6bd"
        inside, pattern = "platform-tools/", "adb"
    else:
        adb = os.path.join(folder, "adb.exe")
        url, listing, inside = PLATFORM_TOOLS
        pattern = ADB_FILES
    mark = os.path.join(folder, ".listing-" + (listing or "")[:16])
    if os.path.isfile(adb) and os.path.isfile(mark) and (sys.platform != "linux" or (os.access(adb, os.X_OK) and os.stat(adb).st_size)):
        return adb
    if not listing:
        stop(t("В этой сборке программы не указан adb. Сообщите об ошибке."))
    say(t("Скачивание adb"))
    partial = folder + ".part"
    builder.shutil.rmtree(partial, ignore_errors=True)

    def choose(path):
        rest = path[len(inside):] if path.startswith(inside) else ""
        return rest if rest and re.fullmatch(pattern, rest) else None

    remotezip.fetch(url, choose, partial, listing)
    if sys.platform == "linux":
        os.chmod(os.path.join(partial, "adb"), 0o755)
    open(os.path.join(partial, os.path.basename(mark)), "w").close()
    builder.shutil.rmtree(folder, ignore_errors=True)
    os.replace(partial, folder)
    return adb


def cpu_target(adb):
    """Use only the common feature set reported by the selected Android device."""
    try:
        info = adb.run("shell", "cat", "/proc/cpuinfo", timeout=5)
    except (OSError, RuntimeError, subprocess.SubprocessError):
        return "armv8-a"
    rows = [set(line.split(":", 1)[1].split()) for line in info.splitlines()
            if line.partition(":")[0].strip() == "Features" and ":" in line]
    common = set.intersection(*rows) if rows else set()
    if {"atomics", "lrcpc", "ilrcpc", "flagm"} <= common:
        return "armv8.4-a"
    if {"atomics", "lrcpc"} <= common:
        return "armv8.2-a+rcpc"
    return "armv8-a"


class Adb:
    def __init__(self, path):
        self.path, self.serial = path, None

    def execute(self, *args, timeout=120):
        cmd = [self.path, *(["-s", self.serial] if self.serial else []), *args]
        flags = getattr(subprocess, "CREATE_NO_WINDOW", 0)
        r = subprocess.run(cmd, capture_output=True, text=True, encoding="utf-8", errors="replace",
                           timeout=timeout, creationflags=flags)
        return r.returncode, (r.stdout + "\n" + r.stderr).strip()

    def run(self, *args, check=True, timeout=120):
        status, out = self.execute(*args, timeout=timeout)
        if check and status != 0:
            raise RuntimeError(out or f"adb {' '.join(args)}: {status}")
        return out

    def devices(self):
        rows = []
        for line in self.run("devices").splitlines()[1:]:
            parts = line.split()
            if len(parts) >= 2:
                rows.append((parts[0], parts[1]))
        return rows


def choose_device(adb, wanted):
    """The serial to work with; stops with advice when there is none or more than one."""
    for _ in range(10):  # a device just plugged in or connected shows up within a few seconds
        rows = adb.devices()
        if wanted:
            rows = [r for r in rows if r[0] == wanted]
        ready = [s for s, state in rows if state == "device"]
        if len(ready) == 1:
            return ready[0]
        if len(ready) > 1:
            stop(t("Подключено несколько устройств: {list}. Оставьте одно.", list=", ".join(ready)))
        time.sleep(1)
    states = {state for _, state in rows}
    if "unauthorized" in states:
        stop(t("Разрешите отладку на устройстве: на его экране появился запрос «Разрешить отладку по USB?». "
               "Отметьте «Всегда разрешать с этого компьютера», нажмите «Разрешить» и запустите установку ещё раз."))
    if "offline" in states:
        stop(t("Устройство видно, но не отвечает. Отключите и снова включите отладку на устройстве и запустите установку ещё раз."))
    stop(t("Устройство не найдено. Включите на нём отладку по USB и подключите кабель, "
           "или включите отладку по Wi-Fi и укажите адрес."))


def install(adb, apk, home, phase="standalone"):
    say(t("Установка приложения на устройство"))
    status, out = "unknown", ""
    if not os.path.isfile(apk):
        code = "APK_NOT_FOUND"
    else:
        try:
            status, out = adb.execute("install", "-r", apk, timeout=900)
            code = diagnostics.failure_code(status, out)
        except subprocess.TimeoutExpired:
            code = "ADB_TIMEOUT"
        except OSError:
            code = "ADB_UNAVAILABLE"
    if out:
        for line in out.splitlines():
            print(PREFIX + "  " + line, flush=True)
    if not code:
        return

    hint = diagnostics.advice(code, t, out)
    print(f"{PREFIX}[install] {phase} {code}", flush=True)
    try:
        name = diagnostics.report(home, adb, bundle.inspect_apk(apk)[1] if os.path.isfile(apk) and phase == "universal" else PACKAGE, apk, phase, code, status, out, hint)
        print(f"INSTALL_REPORT {name}", flush=True)
        print(PREFIX + "  " + os.path.join(home, name), flush=True)
    except Exception as e:  # diagnostics must not hide the original install failure
        print(f"{PREFIX}  [install-report] {type(e).__name__}", flush=True)
    stop(f"[{code}] {hint}")


def modified_utf8(s):
    """DataOutputStream.writeUTF: length, then Java's modified UTF-8."""
    b = bytearray()
    for unit in struct.unpack(f"<{len(s.encode('utf-16-le')) // 2}H", s.encode("utf-16-le")):
        if 0 < unit < 0x80:
            b.append(unit)
        elif unit < 0x800:
            b += bytes((0xC0 | unit >> 6, 0x80 | unit & 0x3F))
        else:
            b += bytes((0xE0 | unit >> 12, 0x80 | unit >> 6 & 0x3F, 0x80 | unit & 0x3F))
    if len(b) > 0xFFFF:
        raise ValueError(s)
    return struct.pack(">H", len(b)) + bytes(b)


def game_files(game):
    # Both the builder and standalone transfer must use the same persistent CRC keys.
    game = os.path.realpath(game)
    files = []
    for name in GAME_DIRS:
        for base, _, names in os.walk(os.path.join(game, name)):
            for f in sorted(names):
                path = os.path.join(base, f)
                files.append((path, os.path.relpath(path, game).replace(os.sep, "/"), os.path.getsize(path)))
    return files


class Link:
    def __init__(self, sock):
        self.sock = sock

    def read(self, n):
        data = b""
        while len(data) < n:
            chunk = self.sock.recv(n - len(data))
            if not chunk:
                raise ConnectionError(t("связь с устройством прервалась"))
            data += chunk
        return data

    def reply(self):
        code = self.read(1)[0]
        if code == 3:
            n = struct.unpack(">H", self.read(2))[0]
            stop(t("Устройство ответило: {reason}", reason=self.read(n).decode("utf-8", "replace")))
        return code


def connect(port, seconds=60):
    """The app needs a few seconds to start and open its socket; until then adbd closes the connection."""
    end = time.monotonic() + seconds
    while True:
        s = None
        try:
            s = socket.create_connection(("127.0.0.1", port), timeout=30)
            version = Link(s).read(4)
            if version in (b"RRX1", b"RRX2", b"RRX3", b"RRX4"):
                s.settimeout(120)
                return s, version
        except (OSError, ConnectionError):
            pass
        if s:
            s.close()
        if time.monotonic() > end:
            stop(t("Приложение на устройстве не ответило. Разблокируйте устройство, не закрывайте приложение и запустите установку ещё раз."))
        time.sleep(1)


def fingerprint(path, size):
    info = os.stat(path)
    if info.st_size != size:
        stop(t("Файл игры изменился во время копирования: {name}", name=path))
    return f"{info.st_dev}:{info.st_ino}:{info.st_size}:{info.st_mtime_ns}:{info.st_ctime_ns}"


def transfer_files(sock, version, files, total, cache, runtime=None):
    if runtime and version != b"RRX4":
        raise RuntimeError("Update RunnerBuilder APK to 0.6.0")
    link = Link(sock)
    sock.sendall(version + b"T" + struct.pack(">q", total))
    cache.execute("CREATE TABLE IF NOT EXISTS files (path TEXT PRIMARY KEY, stamp TEXT, crc INTEGER)")
    done = sent = shown = hits = 0
    started = time.monotonic()
    print(PREFIX + t("  копирование, {speed} МБ/с: {p}%", p=0, speed="0"), flush=True)
    for number, (path, rel, size) in enumerate(files, 1):
        stamp = fingerprint(path, size)
        row = cache.execute("SELECT crc FROM files WHERE path=? AND stamp=?", (path, stamp)).fetchone()
        header = modified_utf8(rel) + struct.pack(">q", size)
        stream = version in (b"RRX3", b"RRX4") and not row
        expected = None
        if version == b"RRX1":
            request = b"F" + header
        elif stream:
            request = b"S" + header
        else:
            if row:
                expected = row[0]
                hits += 1
            else:  # RRX2 needs the checksum before the body.
                expected = 0
                with open(path, "rb") as source:
                    for chunk in iter(lambda: source.read(1 << 20), b""):
                        expected = zlib.crc32(chunk, expected)
            request = b"C" + header + struct.pack(">I", expected)
        sock.sendall(request)
        reply = link.reply()
        if reply == 1:
            crc = 0
            with open(path, "rb") as source:
                left = size
                while left:
                    chunk = source.read(min(1 << 20, left))
                    if not chunk:
                        stop(t("Файл игры изменился во время копирования: {name}", name=rel))
                    crc = zlib.crc32(chunk, crc)
                    sock.sendall(chunk)
                    sent += len(chunk)
                    left -= len(chunk)
            if fingerprint(path, size) != stamp or (expected is not None and crc != expected):
                cache.execute("DELETE FROM files WHERE path=?", (path,))
                cache.commit()
                stop(t("Файл игры изменился во время копирования: {name}", name=rel))
            if stream:
                sock.sendall(struct.pack(">I", crc))
            if link.reply() != 1:
                raise ConnectionError("Missing file acknowledgement")
            expected = crc
        elif reply != 0 or stream:
            raise ConnectionError("Unexpected transfer response")
        if reply == 0 and fingerprint(path, size) != stamp:
            stop(t("Файл игры изменился во время копирования: {name}", name=rel))
        if expected is not None and not row:
            cache.execute("INSERT OR REPLACE INTO files VALUES (?,?,?)", (path, stamp, expected))
        if number % 64 == 0:
            cache.commit()
        done += size
        percent = done * 100 // max(total, 1)
        if percent >= shown + 2 or (percent == 100 and shown < 100):
            shown = percent
            speed = sent / max(time.monotonic() - started, 0.1) / 2 ** 20
            print(PREFIX + t("  копирование, {speed} МБ/с: {p}%", p=shown, speed=f"{speed:.0f}"), flush=True)
    cache.commit()
    print(f"{PREFIX}[CRC] {hits}/{len(files)} hits, {sent} bytes sent, {time.monotonic()-started:.1f} s", flush=True)
    say(t("Проверка файлов на устройстве"))
    if runtime:
        runtime(sock)
    else:
        sock.sendall(b"E")
    if link.reply() != 1:
        raise ConnectionError("Missing transfer acknowledgement")


def send_game(adb, game, home, test=False, runtime=None, apk=None):
    import hashlib
    identity, package = bundle.inspect_apk(apk) if apk else ("", PACKAGE)

    def send_runtime(sock):
        path = runtime()
        digest = bundle.validate(path, identity, cpu_target(adb))
        try:
            save = bundle.backup_save(adb, home)
        except (OSError, subprocess.SubprocessError, RuntimeError):
            save = b""
        say("Runner.dat → save-backups" if save else "Runner.dat unavailable / старое сохранение не найдено или недоступно")
        sock.settimeout(300)
        sock.sendall(b"R" + digest)
        with open(path, "rb") as f:
            for chunk in iter(lambda: f.read(1 << 20), b""):
                sock.sendall(chunk)
        sock.sendall(struct.pack(">I", len(save)) + save + hashlib.sha256(save).digest())
        say("Confirm on Android / Подтвердите на Android · SHA-256 " + digest.hex()[:16])

    say(t("Копирование игры на устройство"))
    files = game_files(game)
    total = sum(size for _, _, size in files)
    # --test-transfer: the app takes the files into a folder of its own and deletes it after counting them.
    adb.run("shell", "am", "start", "-S", "-n", package + "/org.mirrorsedge.research.PcLauncherActivity", "--ez", "receiveRuntime", "true" if runtime else "false", "--ez", "receiveFromPc", "true",
            "--ez", "receiveCrc", "true", "--ez", "streamCrc", "true", *(["--ez", "receiveTest", "true"] if test else []))
    port = int(adb.run("forward", "tcp:0", "localabstract:" + package + ".receive").split()[-1])
    try:
        sock, version = connect(port)
        with sock, closing(sqlite3.connect(os.path.join(home, "transfer-crc.sqlite"))) as cache:
            try:
                transfer_files(sock, version, files, total, cache, send_runtime if runtime else None)
            finally:
                cache.commit()  # Keep acknowledged files even if the connection dropped.
    finally:
        adb.run("forward", "--remove", f"tcp:{port}", check=False)


def open_device(home, adb_path=None, serial=None, pair=None, code=None, connect=None):
    """adb (downloaded if needed), the pairing and connection over Wi-Fi if asked, one device chosen."""
    adb = Adb(ensure_adb(home, adb_path))
    say(t("Поиск устройства"))
    adb.run("start-server", timeout=60)
    if pair:
        if not code:
            stop(t("Для сопряжения нужен код с экрана устройства."))
        out = adb.run("pair", pair.strip(), code.strip(), check=False, timeout=60)
        print(PREFIX + out, flush=True)
        if "Successfully paired" not in out:
            stop(t("Сопряжение не удалось: проверьте адрес, порт и код. Код действует, пока открыто окно сопряжения на устройстве."))
    if connect:
        out = adb.run("connect", connect.strip(), check=False, timeout=60)
        print(PREFIX + out, flush=True)
        if "connected to" not in out:
            stop(t("Не удалось подключиться к {address}. Устройство и компьютер должны быть в одной сети Wi-Fi, "
                   "а адрес и порт — с экрана «Отладка по Wi-Fi» (порт меняется при каждом включении).", address=connect))
        serial = serial or connect.strip()
    adb.serial = choose_device(adb, serial)
    print(f"{PREFIX}device {adb.serial}", flush=True)
    return adb


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--apk", required=True, help="RunnerBuilder.apk рядом с RunnerRuntime.rr")
    ap.add_argument("--game", required=True, help="папка установленной игры из GOG")
    ap.add_argument("--home", required=True, help="папка инструментов RunnerBuilder")
    ap.add_argument("--pair", help="адрес и порт сопряжения (отладка по Wi-Fi), вместе с --code")
    ap.add_argument("--code", help="код сопряжения")
    ap.add_argument("--connect", help="адрес и порт устройства (отладка по Wi-Fi)")
    ap.add_argument("--serial", help="устройство из adb devices")
    ap.add_argument("--adb", help="свой adb вместо скачанного")
    ap.add_argument("--skip-install", action="store_true", help="только скопировать игру")
    ap.add_argument("--test-transfer", action="store_true", help="проверка: передать всё во временную папку и удалить")
    ap.add_argument("--lang", default="ru")
    args = ap.parse_args()
    lock = builder.work_lock()
    builder.set_language(args.lang)
    with builder.gog_import.source(args.game, args.home, builder.download, stage) as game:
        install_game(args, game)


def install_game(args, game):
    builder.check_game(game)
    adb = open_device(os.path.abspath(args.home), args.adb, args.serial, args.pair, args.code, args.connect)
    path = os.path.join(os.path.dirname(args.apk), bundle.BUNDLE)
    if not args.test_transfer:
        bundle.validate(path, bundle.inspect_apk(args.apk)[0], cpu_target(adb))
    if not args.skip_install:
        install(adb, os.path.abspath(args.apk), os.path.abspath(args.home), "universal")
    send_game(adb, game, args.home, args.test_transfer, None if args.test_transfer else lambda: path, args.apk)
    stage(t("Готово: откройте приложение на устройстве"))
    print("INSTALLED", flush=True)


if __name__ == "__main__":
    try:
        main()
    except (ValueError, OSError, RuntimeError, subprocess.SubprocessError) as e:
        stop(str(e))
