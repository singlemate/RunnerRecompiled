# RunnerBuilder

A program that turns **your own GOG copy** of Mirror's Edge into a folder ready to copy to a tablet: your personal APK, a ZIP of your game files and short instructions. Choose the installed folder, a ZIP, or a GOG offline installer folder and press Build.

The program itself holds no game code and no game files. **What it produces does: keep the result to yourself, do not publish or share it.**

## Windows 0.5.3 pre-release (build 31)

- **Browse** accepts an installed GOG game or the [GOG 41238 four-part installer](../android/builder/GOG-INSTALLERS.md). **ZIP** accepts an installed game archive with Binaries, Engine and TdGame under a common root. Use the same input again for an installation retry.
- Allow about 16 GiB free for the installed folder, 28 GiB for a typical ZIP and 37 GiB for the installer, plus the source itself. The ZIP and installer inputs use a temporary directory in the builder home. Keep 12 GiB free on the output drive for a manual transfer.
- Installer import checks four sizes and SHA-256 digests, downloads the pinned [innoextract 1.14.0 Windows AMD64 binary](https://github.com/crazy-max/innoextract/releases/tag/v1.14.0) on first use and verifies it before extraction. It never launches the GOG setup program. The expected output is 4,237 files and 11,480,445,440 bytes.
- Folder-only builds use portable ARM64. For a direct install the builder reads the common CPU features from the selected device over ADB and selects ARMv8.2+RCpc or ARMv8.4 when available. A missing or slow probe falls back to baseline ARM64. Rebuild for a different CPU. Objects for different targets have separate caches.
- The personal APK uses the shared Android launcher, language handling, controls, cheats, optional Shatter, diagnostics and the [Mali DXVK changes](dxvk/README.md). Select Settings → Graphics → Mali-G57 after first launch to try the 30 FPS preset. Performance varies.
- The Windows EXE checks the signed Windows feed. New users default to stable. Existing channel preferences are retained. Update the personal APK by rebuilding with the same local key. The standalone Android builder has a different package ID, storage and update channel.

## Why it builds instead of shipping an APK

The app around the game (launcher, runtime, DXVK, controls) is open source and comes inside the program ready-made. What it cannot ship is `libmepc.so`: the game's own x86 code translated to ARM, about 230 MB. That is a derived copy of EA's code, so it is made on the PC of someone who owns the game, from their copy, and nowhere else.

## What it does

1. Checks `Binaries\MirrorsEdge.exe` (SHA-256 of the supported GOG build).
2. Downloads what the translation needs, about 100 MB in all: the compiler, linker and Android headers out of Google's Android NDK, and the x86 disassembler (`libLLVM`) out of llvm-mingw. Only those files are taken out of the two archives (`remotezip.py`, about 100 MB of 920): the archive's list of files is checked by SHA-256, every file by its CRC-32.
3. Finds the Visual C++ 2005 and PhysX 2.8.0 DLLs on the PC, or takes them out of Microsoft's and NVIDIA's installers without running them (`redist.py`).
4. Translates and compiles the game's code (`selfbuild.py`, see [SELFBUILD.md](SELFBUILD.md)).
5. Puts the result into the ready-made app and signs it (`apk_pack.py`: no Java and no Android SDK).
6. Writes the APK and the instructions to the chosen folder, and installs on the device or adds a ZIP of the game files (see below).

Before the build the window asks where the result goes: to a device over USB or Wi-Fi, or only to a folder. With a device, the game files are copied to it **while** the code is being built, and no ZIP is made:

1. As soon as the user's Visual C++ and PhysX libraries are ready (the first seconds of the build), the published app with these libraries but without game code is signed with the user's key and installed (`apk_pack.pack` without `lib`). It already receives files.
2. The game files go to it (`device.send_game`) while the translation and compilation run.
3. When the build ends, the finished app is installed over it; the game files and saves stay.

So the whole run takes about as long as the longer of the two, not their sum. These lines of `builder.py` start with `[device] `; the window shows them under the progress bar.

The build is kept in `RunnerBuilder\build` between runs and versions of the program. The lifted C is made again only when the lifter's own files, the binary or its catalog change (a stamp in each generated folder), the catalogs only when their scripts or binary change, and every object only when its source, headers, compiler or flags change (SHA-256 in `<object>.key`, independent of file dates). An update of the program then builds in a minute or two. `--clean-build` removes the folder after the run.

The window checks the embedded SHA-256 manifest and reuses matching files in a directory named by version and manifest digest. Missing or changed files are restored via temporary files. The progress bar and remaining time refer to the current phase. Estimates use the observed rate after two seconds of progress. The log shows phase durations and the worker count. Parallel device work overlaps the build, so timings are not additive.

On Windows the default worker limit is one per logical CPU, capped at 61 and at one per GiB of available physical memory after reserving 2 GiB (minimum one). This is a scheduling heuristic. Use `--jobs N` with `builder.py` or `selfbuild.py` to override it.

Times on a 20-thread PC (2026-11-18): a first build in an empty folder 320 s (was about 10 minutes): finding the functions about 1 minute (the game's catalog; the 14 other modules at the same time), translating the game 24 s in parallel processes (was 109 s in one), compiling about 4 minutes. A second run with the same sources but new file dates: 3 s; one runtime file changed: only that object and the link. The longest files are compiled first, and two huge functions that never ran in profiles of a whole chapter are not optimized (`COLD_HUGE` in `gen_module.py`): one of them alone kept clang busy for 2 to 3 minutes at the end of every build.

Everything except the window is Python (standard library only) and reads its formats itself: cabinets with LZX, 7-Zip with LZMA and BCJ2, ZIP ranges over HTTP, PKCS#12 keys with AES, APK Signature Scheme v2. So it needs no tools of the system, which is also what makes it work under Wine and Proton.

Tools and temporary files go to `%LOCALAPPDATA%\RunnerBuilder`, or `C:\RunnerBuilder` when that path has non-ASCII letters. The signing key lives there as well (`personal-key.p12` from earlier versions, made by keytool, or `personal-key.json`): with the same key a new APK installs over the old one, keeping the game files and saves on the device.

## Installing on the tablet

After a build the window offers **Install on the device…** (`device.py`): it installs the APK over USB or Wi-Fi debugging and copies the game files, so nothing has to be copied by hand. Over Wi-Fi a 20 MB test went at 38 MB/s on a Lenovo Y700, so the 11.5 GB should take about 5 minutes; the full copy and USB have not been tried yet. It only needs developer options on the tablet: USB debugging and a cable, or wireless debugging with a pairing code once.

- adb comes out of Google's platform-tools, only `adb.exe` and its two DLLs (`remotezip.py`).
- The app writes the game files itself. `device.py` starts it with the extra `receiveFromPc` and streams the files through `adb forward` into a local socket of the app (`PcSetup.receive`, protocol described there). The app accepts only adbd (shell uid) as the other end, keeps every path inside `Binaries`, `Engine` and `TdGame`, checks the SHA-256 of `MirrorsEdge.exe` and prepares the libraries as after a ZIP import. Files that adb itself pushes into `Android/data` belong to the shell user, and on Android 16 the app could not be shown to read them.
- RRX3 computes CRC-32 while sending uncached files and sends it after the bytes. The app verifies the staged file before replacing the destination. RunnerBuilder stores acknowledged CRCs in transfer-crc.sqlite under its home directory. A matching path, file identity, size and timestamps allow it to send the CRC first and skip matching files without reading the PC copy again. The app caches destination checksums in pc/import-crc.properties. Remove the corresponding cache to force a fresh check if changing content while preserving metadata.
- RRX2 also checks CRCs but requires them before transmission, adding a read on a cache miss.
- An older app replies RRX1 and keeps its original size-only resume behavior. An older builder connecting to the new app sends no checksums, so the app requests every file again.
- ZIP and folder imports use the same staging directory and index. Streaming ZIP entries without an upfront CRC are read through EOF for validation. An interrupted import keeps completed files and discards leftover staging files on the next attempt.
- A tablet with the app signed by another key is not touched: the window says to uninstall it there first.

## Parts

| Part | What it does |
|---|---|
| `pc/tools/builder.py` | The core. Lines starting with `==` name the current stage. |
| `pc/tools/selfbuild.py` | Checks the inputs, translates, compiles, packs. |
| `pc/tools/device.py` | Installs the APK on the tablet and copies the game files (adb). |
| `pc/tools/remotezip.py` | Downloads chosen files out of a ZIP on a server. |
| `pc/tools/redist.py` | Takes DLLs out of the Visual C++ and PhysX installers. |
| `pc/tools/apk_pack.py` | Adds the personal parts to the shell APK and signs it; `--make-shell` makes the shell from a full build. |
| `pc/tools/builder-gui/RunnerBuilder.cs` | The Windows window: paths, progress, log, check for a new version. |
| `pc/tools/builder-gui/make_exe.py` | Compiles the window with the `csc.exe` of Windows and embeds the scripts, the runtime sources and the shell APK. |

Build a clean template with the current DXVK and JNI libraries. Use the same Android tools as the [mobile build](../android/builder/README.md). Desktop-only mode needs no mobile signing key. Keep the template and personal output separate.

```
python -I android/builder/build.py --desktop-only --java java --ecj ecj.jar --android-jar android.jar --build-tools build-tools/35.0.0 --shell native-libs.apk --desktop-shell-out RunnerRecompiled-shell.apk
python -I pc/tools/builder-gui/make_exe.py --shell RunnerRecompiled-shell.apk --licenses "DXVK=..." "libadrenotools=..." "liblinkernsbypass=..." "FSR and SGSR=..." --out <folder>
```

The desktop template reads version-builder.json. The standalone mobile APK reads version-pc.json. Validate the EXE, personal APK and installation before [publishing the Windows feed](../updates/README.md).

## Linux and macOS (planned)

The window runs under Wine and Proton; that is not tested on a real system yet. A native version needs:

1. **Tools.** A `HOSTS` entry in `builder.py` with the Linux or macOS NDK and an LLVM that has `libLLVM.so`/`.dylib`; `remotezip.py` has to keep the executable bit.
2. **Disassembler.** `x86cfg.LLVMDisasm` loads `libLLVM-*.dll`; it has to find `.so` or `.dylib` too.
3. **The game.** Provide a verified native innoextract binary for each host.
4. **Window.** A small Python and tkinter window over the same core.
