"""APK install diagnostics. Only selected fields go into the shareable report."""
import os
import re
import struct
import subprocess
import tempfile
import time
import zipfile
import zlib


def failure_code(exit_code, output):
    # adb may add a transfer banner or a warning after Package Manager's result.
    match = re.search(r"\b(?:INSTALL_(?:FAILED|PARSE_FAILED)_[A-Z0-9_]+|INSTALL_CANCELED_BY_USER)\b", output)
    if match:
        return match.group()
    if not exit_code and re.search(r"(?m)^\s*Success\s*$", output) and not re.search(
            r"(?im)^\s*(?:Failure|Error:|adb:.*failed)", output):
        return None
    for pattern, code in (
        ("unauthorized", "ADB_UNAUTHORIZED"),
        ("device offline|no devices|device .*not found|connection reset|broken pipe|disconnected", "ADB_DISCONNECTED"),
        ("no space left", "INSTALL_FAILED_INSUFFICIENT_STORAGE"),
        ("user restricted|blocked by admin|not allowed to install", "INSTALL_FAILED_USER_RESTRICTED"),
        ("securityexception", "ADB_PERMISSION_DENIED"),
        ("failed to stream|failed to write|failed to read|protocol fault", "ADB_TRANSFER_FAILED"),
    ):
        if re.search(pattern, output, re.I):
            return code
    return "ADB_INSTALL_UNKNOWN"


def native_error(output):
    return bool(re.search(r"extract native libraries|native librar.*align|page size", output, re.I))


def advice(code, t, output=""):
    if code in ("INSTALL_FAILED_UPDATE_INCOMPATIBLE", "INSTALL_FAILED_SHARED_USER_INCOMPATIBLE",
                "INSTALL_PARSE_FAILED_INCONSISTENT_CERTIFICATES"):
        return t("Проверьте подпись. Соберите обновление с прежним ключом. Удаление приложения может стереть сохранения.")
    if code == "INSTALL_FAILED_INSUFFICIENT_STORAGE":
        return t("На устройстве не хватает места для приложения.")
    if code in ("INSTALL_FAILED_USER_RESTRICTED", "INSTALL_FAILED_ABORTED", "INSTALL_CANCELED_BY_USER",
                "ADB_PERMISSION_DENIED", "INSTALL_FAILED_BLOCKED_BY_POLICY"):
        return t("Устройство не разрешило установку. На некоторых устройствах нужно включить «Установка через USB» "
                 "в настройках для разработчиков или подтвердить установку на экране.")
    if code in ("INSTALL_FAILED_VERSION_DOWNGRADE", "INSTALL_FAILED_PERMISSION_MODEL_DOWNGRADE",
                "INSTALL_FAILED_ALREADY_EXISTS"):
        return t("Проверьте установленную версию. Соберите APK той же или более новой версии.")
    if code in ("INSTALL_FAILED_NO_MATCHING_ABIS", "INSTALL_FAILED_CPU_ABI_INCOMPATIBLE"):
        return t("Для этого APK нужна поддержка arm64-v8a в Android.")
    if code in ("INSTALL_FAILED_OLDER_SDK", "INSTALL_FAILED_NEWER_SDK", "INSTALL_FAILED_DEPRECATED_SDK_VERSION",
                "INSTALL_FAILED_MISSING_FEATURE", "INSTALL_FAILED_MISSING_SHARED_LIBRARY"):
        return t("Проверьте версию Android и требования приложения в отчёте.")
    if code in ("INSTALL_FAILED_VERIFICATION_FAILURE", "INSTALL_FAILED_VERIFICATION_TIMEOUT",
                "INSTALL_FAILED_VERIFICATION_LITE_FAILURE"):
        return t("Android не завершил проверку APK. Проверьте уведомления и источник файла.")
    if native_error(output):
        return t("Проверьте в отчёте свободное место, ABI и выравнивание библиотек APK.")
    if code.startswith("INSTALL_PARSE_FAILED_") or code in (
            "INSTALL_FAILED_INVALID_APK", "INSTALL_FAILED_BAD_SIGNATURE", "INSTALL_FAILED_MISSING_SPLIT",
            "INSTALL_FAILED_INVALID_URI", "APK_NOT_FOUND"):
        return t("Проверьте целостность APK и соберите его заново из исходной папки игры.")
    if code.startswith("ADB_") and code != "ADB_INSTALL_UNKNOWN":
        return t("Проверьте подключение и разрешение отладки на устройстве. Повторите установку.")
    return t("Не удалось установить приложение: {reason}", reason="ADB")


def elf_alignment(stream):
    """Minimum PT_LOAD alignment for the ARM64 little-endian libraries we ship."""
    header = stream.read(64)
    if len(header) != 64 or header[:6] != b"\x7fELF\x02\x01":
        return None
    offset = struct.unpack_from("<Q", header, 32)[0]
    size, count = struct.unpack_from("<HH", header, 54)
    if size != 56 or offset + size * count > 1024 * 1024:
        return None
    stream.seek(offset)
    values = []
    for _ in range(count):
        kind, _, file_offset, address, _, _, _, alignment = struct.unpack("<II6Q", stream.read(size))
        if kind == 1:
            if alignment < 2 or alignment & (alignment - 1) or (file_offset - address) % alignment:
                return None
            values.append(alignment)
    return min(values, default=None)


def manifest_versions(data):
    """Read integer attributes by resource ID from aapt2's binary AndroidManifest.xml."""
    ids = {0x0101021B: "apk_version_code", 0x0101020C: "apk_min_sdk", 0x01010270: "apk_target_sdk"}
    values = {}
    if len(data) < 8 or data[:4] != b"\x03\x00\x08\x00":
        return values
    pos = 8
    names = {}
    while pos + 8 <= len(data):
        kind, header, size = struct.unpack_from("<HHI", data, pos)
        end = pos + size
        if not 8 <= header <= size or end > len(data):
            break
        base = pos + header
        if kind == 0x180:  # RES_XML_RESOURCE_MAP_TYPE
            for index, offset in enumerate(range(base, end - 3, 4)):
                key = ids.get(struct.unpack_from("<I", data, offset)[0])
                if key:
                    names[index] = key
        elif kind == 0x102 and base + 20 <= end:  # RES_XML_START_ELEMENT_TYPE
            start, stride, count = struct.unpack_from("<HHH", data, base + 8)
            if start < 20 or stride < 20 or base + start + count * stride > end:
                break
            for attr in range(base + start, base + start + count * stride, stride):
                key = names.get(struct.unpack_from("<I", data, attr + 4)[0])
                if key and data[attr + 15] in (0x10, 0x11):
                    values.setdefault(key, struct.unpack_from("<I", data, attr + 16)[0])
        pos = end
    return values


def apk_details(apk):
    fields = {}
    try:
        fields["apk_bytes"] = os.path.getsize(apk)
        with zipfile.ZipFile(apk) as archive, open(apk, "rb") as raw:
            libs = [i for i in archive.infolist() if i.filename.startswith("lib/arm64-v8a/")
                    and i.filename.endswith(".so")]
            fields["arm64_libraries"] = len(libs)
            fields["game_runtime"] = "lib/arm64-v8a/libmepc.so" in archive.namelist()
            fields["manifest"] = "AndroidManifest.xml" in archive.namelist()
            if fields["manifest"] and archive.getinfo("AndroidManifest.xml").file_size <= 1024 * 1024:
                fields.update(manifest_versions(archive.read("AndroidManifest.xml")))
            fields["zip_crc"] = "ok" if archive.testzip() is None else "failed"
            if libs:
                alignments = []
                aligned = True
                for item in libs:
                    raw.seek(item.header_offset + 26)
                    name, extra = struct.unpack("<HH", raw.read(4))
                    aligned &= item.compress_type == zipfile.ZIP_STORED and (raw.tell() + name + extra) % 16384 == 0
                    with archive.open(item) as lib:
                        alignments.append(elf_alignment(lib))
                fields["zip_stored_aligned_16k"] = aligned
                fields["elf_min_load_alignment"] = min(alignments) if all(alignments) else "unknown"
    except (OSError, EOFError, RuntimeError, ValueError, zipfile.BadZipFile, zlib.error, struct.error):
        fields["zip_crc"] = "unreadable"
    return fields


def device_details(adb, package):
    # Never store raw shell output, serial numbers, pairing codes, IPs or local paths.
    fields = {}
    deadline = time.monotonic() + 8
    for label, prop in (("manufacturer", "ro.product.manufacturer"), ("model", "ro.product.model"),
                        ("android", "ro.build.version.release"), ("sdk", "ro.build.version.sdk"),
                        ("abis", "ro.product.cpu.abilist")):
        if time.monotonic() >= deadline:
            return fields
        try:
            value = adb.run("shell", "getprop", prop, timeout=2).strip()
        except (OSError, subprocess.SubprocessError, RuntimeError):
            fields["device_query"] = "incomplete"
            continue
        if re.fullmatch(r"[\w .,+()-]{1,96}", value):
            fields[label] = value
    for label, cmd, pattern in (
        ("page_bytes", ("getconf", "PAGE_SIZE"), r"^(\d+)$"),
        ("data_free_kib", ("df", "-k", "/data"), r"^\S+\s+\d+\s+\d+\s+(\d+)\s+\d+%"),
        ("installed_version_code", ("dumpsys", "package", package), r"\bversionCode=(\d+)"),
    ):
        if time.monotonic() >= deadline:
            break
        try:
            match = re.search(pattern, adb.run("shell", *cmd, timeout=2), re.M)
        except (OSError, subprocess.SubprocessError, RuntimeError):
            fields["device_query"] = "incomplete"
            continue
        if match:
            fields[label] = match[1]
    return fields


def report(home, adb, package, apk, phase, code, exit_code, output, hint):
    fields = {"package": package, "phase": phase, "result": code, "adb_exit": exit_code,
              "required_abi": "arm64-v8a"}
    if native_error(output):
        fields["native_library_error"] = True
    if code not in ("ADB_UNAUTHORIZED", "ADB_DISCONNECTED", "ADB_TIMEOUT", "ADB_UNAVAILABLE"):
        fields.update(device_details(adb, package))
    fields.update(apk_details(apk))
    os.makedirs(home, exist_ok=True)
    with tempfile.NamedTemporaryFile(mode="w", encoding="utf-8-sig", dir=home, prefix="install-",
                                     suffix=".txt", delete=False) as f:
        f.write("RunnerBuilder APK install\n")
        for key, value in fields.items():
            f.write(f"{key}={value}\n")
        f.write("\n" + hint + "\n")
        return os.path.basename(f.name)
