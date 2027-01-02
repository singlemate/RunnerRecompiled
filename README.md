<p align="center">
  <img src=".github/banner.svg" alt="RunnerRecompiled: Mirror's Edge (GOG PC) on native Android ARM64" width="100%">
</p>

**RunnerBuilder 0.5.4 stable** · [Release notes](https://github.com/singlemate/RunnerRecompiled/releases/tag/builder-0.5.4) · [SHA-256 checksums](https://github.com/singlemate/RunnerRecompiled/releases/download/builder-0.5.4/SHA256SUMS.txt)

| Platform | Download | Guide |
|---|---|---|
| Android ARM64 | [Standalone APK](https://github.com/singlemate/RunnerRecompiled/releases/download/builder-0.5.4/RunnerBuilder-0.5.4.apk) | [Build on the device](android/builder/README.md) |
| Windows x64 | [RunnerBuilder.exe](https://github.com/singlemate/RunnerRecompiled/releases/download/builder-0.5.4/RunnerBuilder.exe) | [Windows](pc/BUILDER.md) |
| Linux x86_64 | [DEB](https://github.com/singlemate/RunnerRecompiled/releases/download/builder-0.5.4/runnerbuilder_0.5.4-2_amd64.deb) · [RPM](https://github.com/singlemate/RunnerRecompiled/releases/download/builder-0.5.4/runnerbuilder-0.5.4-2.x86_64.rpm) · [Arch](https://github.com/singlemate/RunnerRecompiled/releases/download/builder-0.5.4/runnerbuilder-0.5.4-2-x86_64.pkg.tar.zst) · [AppImage](https://github.com/singlemate/RunnerRecompiled/releases/download/builder-0.5.4/RunnerBuilder-0.5.4-2-x86_64.AppImage) · [TAR.XZ](https://github.com/singlemate/RunnerRecompiled/releases/download/builder-0.5.4/RunnerBuilder-0.5.4-2-x86_64.tar.xz) | [Install](#linux-x86_64) · [Linux](pc/LINUX.md) |
| macOS 12+ · Intel and Apple Silicon | **[DMG](https://github.com/singlemate/RunnerRecompiled/releases/download/builder-0.5.4/RunnerBuilder-0.5.4-1-macOS.dmg)** · [PKG](https://github.com/singlemate/RunnerRecompiled/releases/download/builder-0.5.4/RunnerBuilder-0.5.4-1-macOS.pkg) · [App ZIP](https://github.com/singlemate/RunnerRecompiled/releases/download/builder-0.5.4/RunnerBuilder-0.5.4-1-macOS.zip) | [macOS](pc/MACOS.md) |

[How to update](updates/README.md) · [Tested devices](#devices) · [Report a bug](https://github.com/singlemate/RunnerRecompiled/issues/new?template=bug_report.yml)

# RunnerRecompiled

An unofficial, fan-made static recompilation of the **Windows PC (GOG)** version of
*Mirror's Edge* (2009) to native **Android ARM64**. No emulator runs at play time: the
game's x86 code is translated to C ahead of time, on Android or Windows, from your own copy.
Windows, Direct3D 9 and the other system services the game expects are provided by a
runtime in this repository, and the graphics go to Vulkan through DXVK.

**No game files or game code are included or linked.** You need your own copy of the game
from GOG; other releases do not work.

## Android without a PC

Check [device compatibility](#devices) before copying the game. Install the standalone APK and keep the app open during the build.

1. Select the [GOG 41238 installer folder](android/builder/GOG-INSTALLERS.md) containing the EXE and all three BIN files, or import an installed copy as a folder or ZIP containing `Binaries`, `Engine` and `TdGame`.
2. After saving the source, leave **21 GiB free** for the installer or **16 GiB free** for an installed copy. Tap **Build game**. The first build downloads Microsoft and NVIDIA runtime files and compiles locally.
3. When the build finishes, tap **Back → Play**. No PC, Termux or Winlator is required.

[Android setup and troubleshooting](android/builder/README.md) · [Windows builder guide](pc/BUILDER.md)

**Updating an existing installation?** Stay with the same build method. The standalone app and a personal APK built on a PC use separate storage and saves. On Android, keep the import and tap **Build game** once after upgrading. On Windows, rebuild with the original signing key.

## Windows 0.5.4

Use a Windows x64 PC. Allow 16 GiB free for an installed game folder,
28 GiB for a ZIP or 37 GiB for the GOG 41238 offline installer folder.
The initial build needs Internet access for the tools.

1. Download [RunnerBuilder.exe](https://github.com/singlemate/RunnerRecompiled/releases/latest/download/RunnerBuilder.exe).
   It is not signed, so Windows may warn you the first time.
2. Choose the game folder, the folder containing the setup EXE and three BIN parts, or use **ZIP**. Accept the Android SDK terms and press **Build**.
3. Choose where it goes: to your device over USB or Wi-Fi debugging, or to a folder only.
   With a device, the game files are copied to it while the app is being built, and the app
   is installed at the end. A first build takes about 5 minutes on a fast PC (up to half an
   hour on a slow one); building again after an update of the program takes a minute or two.
   Without a device you get the APK and `MirrorsEdge-GOG.zip`: copy them to the device,
   install the APK and choose the ZIP in the app. The game needs about 12 GB on the device.

## Linux and macOS

Install 0.5.4 manually when upgrading from a 0.3.7 preview. Future updates use signed Stable or Pre-release feeds. [Compare update options](updates/README.md#update-support-by-platform).

### Linux x86_64

**RunnerBuilder 0.5.4-2** · [Linux SHA-256](https://github.com/singlemate/RunnerRecompiled/releases/download/builder-0.5.4/SHA256SUMS-linux-0.5.4-2.txt) · [Инструкция на русском](pc/LINUX.md#установка)

Choose one format and run the commands from the download directory. All five use Qt 6.
To upgrade from 0.5.4-1, install this revision manually. Both revisions share the same update version.

| System | Download | Install or run |
|---|---|---|
| Ubuntu 24.04 / Debian 12 | [DEB](https://github.com/singlemate/RunnerRecompiled/releases/download/builder-0.5.4/runnerbuilder_0.5.4-2_amd64.deb) | `sudo apt install ./runnerbuilder_0.5.4-2_amd64.deb` |
| Fedora 44 | [RPM](https://github.com/singlemate/RunnerRecompiled/releases/download/builder-0.5.4/runnerbuilder-0.5.4-2.x86_64.rpm) | `sudo dnf install ./runnerbuilder-0.5.4-2.x86_64.rpm` |
| Arch Linux | [Arch](https://github.com/singlemate/RunnerRecompiled/releases/download/builder-0.5.4/runnerbuilder-0.5.4-2-x86_64.pkg.tar.zst) | `sudo pacman -U ./runnerbuilder-0.5.4-2-x86_64.pkg.tar.zst` |
| Portable, single file | [AppImage](https://github.com/singlemate/RunnerRecompiled/releases/download/builder-0.5.4/RunnerBuilder-0.5.4-2-x86_64.AppImage) | `chmod +x RunnerBuilder-0.5.4-2-x86_64.AppImage` then `./RunnerBuilder-0.5.4-2-x86_64.AppImage` |
| Portable, no FUSE required | [TAR.XZ](https://github.com/singlemate/RunnerRecompiled/releases/download/builder-0.5.4/RunnerBuilder-0.5.4-2-x86_64.tar.xz) | `tar -xJf RunnerBuilder-0.5.4-2-x86_64.tar.xz` then `./RunnerBuilder-0.5.4-2-x86_64/runnerbuilder` |

For DEB, RPM or Arch, open **RunnerBuilder** from the applications menu or run `runnerbuilder` as your regular user.
The RPM and Arch packages are unsigned. Verify the [checksums](https://github.com/singlemate/RunnerRecompiled/releases/download/builder-0.5.4/SHA256SUMS-linux-0.5.4-2.txt) before installing.
AppImage and TAR.XZ bundle Qt 6, Python and LLVM. They require a desktop Linux system with glibc 2.36 or later.
If FUSE is unavailable, run `./RunnerBuilder-0.5.4-2-x86_64.AppImage --appimage-extract-and-run`.

Select your installed GOG folder, ZIP or [offline installer](android/builder/GOG-INSTALLERS.md) and an output folder.
Choose **APK + ZIP**, **USB** or **Wi-Fi**, review and accept the Android SDK terms, then click **Build**.
Review any missing packages and approve installation if prompted. The builder checks again and continues automatically.
It downloads the NDK on first use and ADB only for device installs.
Only DEB supports automatic installation of future updates. For other formats, download the matching file when notified.

If you built on Windows, copy your original `personal-key.json` or `personal-key.p12`
to `~/.local/share/RunnerBuilder/` (or `$XDG_DATA_HOME/RunnerBuilder/`) before the
first Linux build to keep the same signing key.

### macOS

1. [Download the DMG](https://github.com/singlemate/RunnerRecompiled/releases/download/builder-0.5.4/RunnerBuilder-0.5.4-1-macOS.dmg), open it and drag **RunnerBuilder** onto **Applications**. Eject the disk image, then launch RunnerBuilder from Applications. The universal app runs on Intel and Apple Silicon Macs with macOS 12 or later. It is not notarized by Apple, so macOS may block it.
2. Install [Homebrew](https://brew.sh/) for build dependencies. Click **Launch builder**. See the [macOS guide](pc/MACOS.md) for other installation options.
3. Choose the game and output folders. Select **APK + ZIP** for manual installation or **ADB** for one connected device with USB debugging enabled and authorized.
4. Approve missing tools in the prompt and leave Terminal open until the build finishes. A full game build on Mac hardware remains unverified.

### Installing from APK + ZIP

Copy the APK and `MirrorsEdge-GOG.zip` to Android, install the APK, then open the app
and select the ZIP. Keep your signing key for future updates. If you previously built on
Windows, copy your signing key before the first build. Use the Linux path above or
`~/Library/Application Support/RunnerBuilder/` on macOS.

**The result contains code and files from your copy of the game. Keep it to yourself: do not
publish or share it.**

RunnerBuilder is described in [pc/BUILDER.md](pc/BUILDER.md). To do the same by hand, see
[pc/SELFBUILD.md](pc/SELFBUILD.md).

## Diagnosing APK installation failures

In builds with **Install report**, retry through RunnerBuilder over USB or Wi-Fi. A manual tap on the APK in Android's file manager cannot produce a RunnerBuilder report. If the APK was built successfully, use the install button to retry without recompiling.

When installation fails, **Install report** selects a local `install-*.txt` file in Explorer. It identifies the failed step (bootstrap, final update or standalone install), the Android or ADB error code, available device details and APK checks. The ZIP integrity check does not verify signing certificates. Review the report before attaching it to an issue. Keep the APK, signing key and full console log private. Nothing is sent automatically.

## Devices

You need Android 10 or newer, a 64-bit ARM system and a compatible Vulkan 1.3 driver. Check the Vulkan version exposed by the GPU driver. Android's system loader can report a higher version. Start with the system driver on Mali. After the first launch, try **Settings → Graphics → Mali-G57** for a 30 FPS target. [Driver requirements](pc/dxvk/README.md)

We tested Windows-built APKs from [RunnerBuilder 0.5.0](https://github.com/singlemate/RunnerRecompiled/releases/tag/builder-0.5.0) on the Lenovo and Redmi with the system GPU drivers. Both completed 20 minutes of movement and camera turns without a crash. The FPS figures are averages for different scenes and graphics settings.

| Device | Chip | Result |
|---|---|---|
| AYN Odin 2 Portal Pro | Snapdragon 8 Gen 2, Adreno 740 | [@athinconnu-creator confirmed](https://github.com/singlemate/RunnerRecompiled/issues/4#issuecomment-8263043828) that the game runs and both language selection and invincibility work. |
| Lenovo Legion Y700 Gen 4 (TB322FC) | Snapdragon 8 Elite, Adreno 830 | **55.31 FPS** on the Prologue rooftops at 2024×1264. 62 FPS cap, 2× MSAA, 4× anisotropic filtering, dynamic shadows and bloom enabled. |
| Redmi Note 14 Pro 4G | Helio G100 Ultra, Mali-G57 MC2 | **27.03 FPS** in the Training Area at 960×432. Mali-G57 preset with a 30 FPS cap, no MSAA, 2× anisotropic filtering, low world detail, dynamic shadows and bloom disabled. Occasional stutters. |
| Retroid Pocket G2 | QTI SG6275P | [@nbgwp reported](https://github.com/singlemate/RunnerRecompiled/issues/3#issuecomment-8262166613) a steady 30 FPS on the lowest settings |
| Samsung Galaxy A34 5G (SM-A346E) | Mali-G68 MC4 | **29.87 FPS** in the Training Area over 20 minutes at 936×432, 30 FPS cap, SGSR. Android 16, system driver r49p1. [Experimental build and test conditions](pc/dxvk/README.md#galaxy-a34-5g) |
| Samsung Galaxy Z Fold6 | Snapdragon 8 Gen 3, Adreno 750 | Works with a Mesa Turnip driver chosen in the app's settings |

On the Galaxy A34, the Android 14 firmware we tested exposed Vulkan 1.1 and failed the launch check. The Android 16 firmware exposed Vulkan 1.3.278. If you see a Vulkan version error, check for a firmware update and include your phone model, firmware and driver version in any bug report.

## What works

- The game, PhysX 2.8, audio and Bink videos. See [Shatter](SHATTER.md) for experimental physics options.
- Touch controls and Android gamepads. A DualSense was tested, with rumble and PlayStation
  button icons in the game. Nintendo-style layouts are available.
- Fills the whole screen on displays wider than 16:9, without black bars.
- Field-of-view setting, frame cap, FSR 1 and SGSR 1 upscalers, graphics options in the app and an economy mode.
- Your own GPU driver: load an AdrenoTools package in the settings.
- Pipeline cache kept between sessions, to reduce stutter when shaders are first used.
- A sensible graphics preset on first launch, and a notice when a new version is out.
- App and RunnerBuilder in English, Russian, German, French, Spanish, Portuguese, Polish and
  Chinese. Translations other than Russian are machine-made: corrections are welcome.

## Known gaps

- About 45 to 60 fps in play on the Y700, and not a steady 60.
- The device gets hot in long sessions (44.5 °C battery temperature at the end of a chapter).
- The red menu panels keep their 16:9 layout on wider screens.
- Loading-screen text can be cut off on very wide screens.
- Option labels in the video settings overlap at low resolutions.
- The game's settings reset when its files are replaced.
- Not checked yet: Switch Pro controllers, the sniper scope with a gamepad, in-engine
  cutscenes on wide screens, the quality and heat impact of the upscalers.

To report a problem, use **Settings → Support → Send logs** right after it happens.

## How it works

| Path | Contents |
|---|---|
| `pc/tools/` | The lifter from x86 to C, the build scripts and RunnerBuilder |
| `pc/runtime/` | Runtime: Win32 services, D3D9 bridge, input, audio and Unreal Engine 3 fixes |
| `pc/dxvk/` | Patches for DXVK Native on Android, and their licences |
| `pc/harness/` | Small test programs |
| `android/` | The Android app: launcher, first-run setup, game screen, controls |

The design of the lifter is in [pc/LIFTER-DESIGN.md](pc/LIFTER-DESIGN.md). Generated code,
game data and build outputs stay in a private `work/` folder and are never committed.

## Credits and licenses

- [DXVK](https://github.com/doitsujin/dxvk): zlib license. The upscaler code added by the patch
  is listed in [pc/dxvk/THIRD-PARTY.md](pc/dxvk/THIRD-PARTY.md).
- [libadrenotools](https://github.com/bylaws/libadrenotools): BSD 2-Clause.
- The high-resolution font fix and the removal of black bars follow the analysis in
  [Mirror's Edge Tweaks](https://github.com/softsoundd/MirrorsEdgeTweaks) by softsoundd, and are
  reimplemented in `pc/runtime/rt_ue3.c`.
- Patches in this repository keep the license of the project they modify.
- Original code here: MIT, see [LICENSE](LICENSE).

*Mirror's Edge* is a trademark of Electronic Arts. RunnerRecompiled is an independent fan
project; it is not affiliated with, endorsed by or sponsored by EA or DICE. The game title is
used only to say which game this project works with.
