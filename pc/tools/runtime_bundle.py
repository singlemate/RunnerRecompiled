"""Private, fixed-order runtime bundle. Never include these bytes in a release."""
import hashlib
import os
from pathlib import Path
import shutil
import struct
import tempfile
import zipfile

APK = "RunnerBuilder.apk"
BUNDLE = "RunnerRuntime.rr"
MOBILE = "org.mirrorsedge.research.mobile"
PREVIEW = MOBILE + ".preview"
CPUS = ("armv8-a", "armv8.2-a+rcpc", "armv8.4-a")
NAMES = ("libmepc.so", "msvcr80.dll", "msvcp80.dll", "rebased/PhysXCore.dll", "rebased/PhysXCooking.dll")
LIMITS = (512 << 20,) + (32 << 20,) * 4
SAVE = "other/C/Documents and Settings/Runner/My Documents/EA Games/Mirror's Edge/TdGame/Savefiles/Runner.dat"


def inspect_apk(path):
    import update_identity
    with zipfile.ZipFile(path) as apk:
        if "lib/arm64-v8a/librrpython.so" not in apk.namelist():
            raise ValueError("Expected the signed universal RunnerBuilder APK")
        identity = apk.read("assets/build-id").decode("ascii")
        if identity != update_identity.identity():
            raise ValueError("APK and desktop runtime versions differ")
        return identity, PREVIEW if "assets/preview" in apk.namelist() else MOBILE


def make_bundle(path, identity, cpu, lib, deps):
    # The receiver knows every destination. No sender-controlled file paths.
    header = identity.encode("ascii")
    with tempfile.NamedTemporaryFile(dir=Path(path).parent, delete=False) as out:
        tmp = Path(out.name)
    try:
        with tmp.open("wb") as out:
            out.write(b"RR06" + struct.pack(">H", len(header)) + header + bytes([CPUS.index(cpu)]))
            for name, limit in zip(NAMES, LIMITS):
                src = Path(lib) if name == NAMES[0] else Path(deps)/name
                size = src.stat().st_size
                if not 0 < size <= limit:
                    raise ValueError("Invalid size for " + name)
                out.write(struct.pack(">q", size))
                with src.open("rb") as f:
                    shutil.copyfileobj(f, out, 1 << 20)
        os.replace(tmp, path)
    finally:
        tmp.unlink(missing_ok=True)


def validate(path, identity, target):
    digest = hashlib.sha256()
    with open(path, "rb") as f:
        header = identity.encode("ascii")
        expected = b"RR06" + struct.pack(">H", len(header)) + header
        if f.read(len(expected)) != expected:
            raise ValueError("Incompatible runtime. Rebuild with this RunnerBuilder.")
        cpu = f.read(1)
        if not cpu or cpu[0] > CPUS.index(target):
            raise ValueError("Incompatible CPU. Rebuild for the selected device.")
        for limit in LIMITS:
            raw = f.read(8)
            if len(raw) != 8 or not 0 < int.from_bytes(raw, "big") <= limit:
                raise ValueError("Invalid runtime length")
            f.seek(int.from_bytes(raw, "big"), 1)
        if f.tell() != os.fstat(f.fileno()).st_size:
            raise ValueError("Invalid runtime size")
        f.seek(0)
        for block in iter(lambda: f.read(1 << 20), b""):
            digest.update(block)
    return digest.digest()


def backup_save(adb, home):
    """Only read the old app's external save. Never clear or replace either app."""
    remote = "/sdcard/Android/data/org.mirrorsedge.research/files/pc/user/" + SAVE
    with tempfile.TemporaryDirectory(dir=home) as tmp:
        dst = Path(tmp)/"Runner.dat"
        status, _ = adb.execute("pull", remote, str(dst), timeout=30)
        if status or not dst.is_file() or not 0 < dst.stat().st_size <= 16 << 20:
            return b""
        data = dst.read_bytes()
        backup = Path(home)/"save-backups"/hashlib.sha256(data).hexdigest()
        backup.mkdir(parents=True, exist_ok=True)
        try:
            with (backup/"Runner.dat").open("xb") as f:
                f.write(data)
        except FileExistsError:
            if (backup/"Runner.dat").read_bytes() != data:
                raise OSError("Backup mismatch")
        return data
