# RunnerBuilder

[Stable downloads](../README.md#downloads) · [Personal APK guide for 0.5.4](https://github.com/singlemate/RunnerRecompiled/blob/builder-0.5.4/pc/BUILDER.md) · [0.6.0 test packages](../README.md#060-preview)

## Shared APK in 0.6.0

A program that turns **your own GOG copy** of Mirror's Edge into a folder ready to copy to a tablet: the shared APK, a private runtime, a ZIP of your game files and short instructions. Choose the installed folder, a ZIP, or a GOG offline installer folder and press Build.

The program itself holds no game code and no game files. **What it produces does: keep the result to yourself, do not publish or share it.**

## Windows 0.6.0 preview (build 33)

- **Browse** accepts an installed GOG game or the [GOG 41238 four-part installer](../android/builder/GOG-INSTALLERS.md). **ZIP** accepts an installed game archive with Binaries, Engine and TdGame under a common root. Use the same input again for an installation retry.
- Allow about 16 GiB free for the installed folder, 28 GiB for a typical ZIP and 37 GiB for the installer, plus the source itself. The ZIP and installer inputs use a temporary directory in the builder home. Keep 12 GiB free on the output drive for a manual transfer.
- Installer import checks four sizes and SHA-256 digests, downloads the pinned [innoextract 1.14.0 Windows AMD64 binary](https://github.com/crazy-max/innoextract/releases/tag/v1.14.0) on first use and verifies it before extraction. It never launches the GOG setup program. The expected output is 4,237 files and 11,480,445,440 bytes.
- Folder-only builds use portable ARM64. For a direct install the builder reads the common CPU features from the selected device over ADB and selects ARMv8.2+RCpc or ARMv8.4 when available. A missing or slow probe falls back to baseline ARM64. Rebuild for a different CPU. Objects for different targets have separate caches.
- The shared APK uses the shared Android launcher, language handling, controls, cheats, optional Shatter, diagnostics and the [Mali DXVK changes](dxvk/README.md). Select Settings → Graphics → Mali-G57 after first launch to try the 30 FPS preset. Performance varies.
- The Windows EXE checks the signed Windows feed. New users default to stable. Existing channel preferences are retained. All three desktop platforms include the signed Android builder.

## Why it builds instead of shipping an APK

The app around the game (launcher, runtime, DXVK, controls) is open source and comes inside the program ready-made. What it cannot ship is `libmepc.so`: the game's own x86 code translated to ARM, about 230 MB. That is a derived copy of EA's code, so the desktop builder generates it locally from your copy. The [standalone Android builder](../android/builder/README.md) can also compile it on the device.

## What it does

1. Checks `Binaries\MirrorsEdge.exe` (SHA-256 of the supported GOG build).
2. Downloads what the translation needs, about 100 MB in all: the compiler, linker and Android headers out of Google's Android NDK, and the x86 disassembler (`libLLVM`) out of llvm-mingw. Only those files are taken out of the two archives (`remotezip.py`, about 100 MB of 920): the archive's list of files is checked by SHA-256, every file by its CRC-32.
3. Finds the Visual C++ 2005 and PhysX 2.8.0 DLLs on the PC, or takes them out of Microsoft's and NVIDIA's installers without running them (`redist.py`).
4. Translates and compiles the game's code (`selfbuild.py`, see [SELFBUILD.md](SELFBUILD.md)).
5. Stores the private ARM64 library, two CRT DLLs and two rebased PhysX DLLs in `RunnerRuntime.rr`. The app derives ten other DLLs from the transferred game files.
6. Copies the unchanged signed APK and runtime to the output folder. ADB mode installs the APK once and copies the game during compilation. RRX4 finishes the transfer with the private runtime. Verify the SHA-256 prefix on Android against the builder log. Without ADB, import the ZIP and compile on Android.

## Save migration

Close the old game first. The builder attempts a read-only ADB pull from the legacy package `org.mirrorsedge.research`. It stores the original under `save-backups/<sha256>/Runner.dat` in the builder data directory. On Android select **Import previous Runner.dat** when prompted. A failed pull or a missing file leaves the original app intact. You can retry before creating a new save. If you have an independent backup, select **Files → Import Runner.dat**. The importer refuses to replace an existing save. Only Runner.dat is migrated. App preferences and achievements remain with the old app.

The signed 0.6.0 app updates Android 0.5.4 in place. For earlier temporary previews, export Runner.dat first. Keep the old installation until the save has been verified.

## Build cache

The build is kept in `RunnerBuilder\build` between runs and versions of the program. The lifted C is made again only when the lifter's own files, the binary or its catalog change (a stamp in each generated folder), the catalogs only when their scripts or binary change, and every object only when its source, headers, compiler or flags change (SHA-256 in `<object>.key`, independent of file dates). An update of the program then builds in a minute or two. `--clean-build` removes the folder after the run.

The window checks the embedded SHA-256 manifest and reuses matching files in a directory named by version and manifest digest. Missing or changed files are restored via temporary files. The progress bar and remaining time refer to the current phase. Estimates use the observed rate after two seconds of progress. The log shows phase durations and the worker count. Parallel device work overlaps the build, so timings are not additive.

On Windows the default worker limit is one per logical CPU, capped at 61 and at one per GiB of available physical memory after reserving 2 GiB (minimum one). This is a scheduling heuristic. Use `--jobs N` with `builder.py` or `selfbuild.py` to override it.

Times on a 20-thread PC (2026-11-18): a first build in an empty folder 320 s (was about 10 minutes): finding the functions about 1 minute (the game's catalog; the 14 other modules at the same time), translating the game 24 s in parallel processes (was 109 s in one), compiling about 4 minutes. A second run with the same sources but new file dates: 3 s; one runtime file changed: only that object and the link. The longest files are compiled first, and two huge functions that never ran in profiles of a whole chapter are not optimized (`COLD_HUGE` in `gen_module.py`): one of them alone kept clang busy for 2 to 3 minutes at the end of every build.

Everything except the window is Python (standard library only) and reads its formats itself: cabinets with LZX, 7-Zip with LZMA and BCJ2, ZIP ranges over HTTP, PKCS#12 keys with AES, APK Signature Scheme v2. So it needs no tools of the system, which is also what makes it work under Wine and Proton.

Tools and temporary files go to `%LOCALAPPDATA%\RunnerBuilder`, or `C:\RunnerBuilder` when that path has non-ASCII letters. Legacy keys can stay in place. The desktop builder no longer signs APKs.

## Installing on the tablet

After a build the window offers **Install on the device…** (`device.py`): it installs the APK over USB or Wi-Fi debugging and copies the game files, so nothing has to be copied by hand. Over Wi-Fi a 20 MB test went at 38 MB/s on a Lenovo Y700, so the 11.5 GB should take about 5 minutes; the full copy and USB have not been tried yet. It only needs developer options on the tablet: USB debugging and a cable, or wireless debugging with a pairing code once.

- adb comes out of Google's platform-tools, only `adb.exe` and its two DLLs (`remotezip.py`).
- The app writes the game files itself. `device.py` starts it with the extra `receiveFromPc` and streams the files through `adb forward` into a local socket of the app (`PcSetup.receive`, protocol described there). The app accepts only adbd (shell uid) as the other end, keeps every path inside `Binaries`, `Engine` and `TdGame`, checks the SHA-256 of `MirrorsEdge.exe` and prepares the libraries as after a ZIP import. Files that adb itself pushes into `Android/data` belong to the shell user, and on Android 16 the app could not be shown to read them.
- RRX3 computes CRC-32 while sending uncached files and sends it after the bytes. The app verifies the staged file before replacing the destination. RunnerBuilder stores acknowledged CRCs in transfer-crc.sqlite under its home directory. A matching path, file identity, size and timestamps allow it to send the CRC first and skip matching files without reading the PC copy again. The app caches destination checksums in pc/import-crc.properties. Remove the corresponding cache to force a fresh check if changing content while preserving metadata.
- RRX2 also checks CRCs but requires them before transmission, adding a read on a cache miss.
- An older app replies RRX1 and keeps its original size-only resume behavior. An older builder connecting to the new app sends no checksums, so the app requests every file again.
- ZIP and folder imports use the same staging directory and index. Streaming ZIP entries without an upfront CRC are read through EOF for validation. An interrupted import keeps completed files and discards leftover staging files on the next attempt.
- A signature mismatch stops the install. Keep the existing app and backup.

## Parts

| Part | What it does |
|---|---|
| `pc/tools/builder.py` | The core. Lines starting with `==` name the current stage. |
| `pc/tools/selfbuild.py` | Checks the inputs, translates, compiles, packs. |
| `pc/tools/device.py` | Installs the APK on the tablet and copies the game files (adb). |
| `pc/tools/remotezip.py` | Downloads chosen files out of a ZIP on a server. |
| `pc/tools/redist.py` | Takes DLLs out of the Visual C++ and PhysX installers. |
| `pc/tools/apk_pack.py` | Publisher packaging tools and legacy shell support. |
| `pc/tools/builder-gui/RunnerBuilder.cs` | The Windows window: paths, progress, log, check for a new version. |
| `pc/tools/builder-gui/make_exe.py` | Compiles the window with the `csc.exe` of Windows and embeds the scripts, the runtime sources and the shell APK. |

Pass the signed 0.6.0 mobile APK from the same source revision to each desktop packager using `--shell`. The legacy archive path is retained for compatibility. See [the workflow](../.github/workflows/build-all.yml) for Windows, Linux and macOS commands. Verify the resulting packages together with `updates/check_release.py`.

## Installation report

If Android declines an APK, leave the old app installed. Retry over USB or Wi-Fi with the device unlocked and check the confirmation prompt. Open **Install report** in RunnerBuilder on Windows. The Android file manager cannot generate this report.

Review `install-*.txt` and remove personal information before attaching it to a [bug report](https://github.com/singlemate/RunnerRecompiled/issues/new?template=bug_report.yml). Include the package version, installation method and exact error. Keep signing keys, saves, private runtime files and full console logs private.
