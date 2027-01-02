<p align="center">
  <img src=".github/banner.svg" alt="RunnerRecompiled: Mirror's Edge (GOG PC) on native Android ARM64" width="100%">
</p>

# RunnerRecompiled

**English** · [Русский](README.ru.md) · **[Report a bug](https://github.com/singlemate/RunnerRecompiled/issues/new?template=bug_report.yml)** · [Browse existing issues](https://github.com/singlemate/RunnerRecompiled/issues)

Play **Mirror’s Edge (2009)** natively on Android. RunnerBuilder recompiles your own **GOG PC** copy on your phone, tablet or computer. Game files are not included.

**Android 10+ · ARM64 · [Vulkan 1.3 GPU driver](pc/dxvk/README.md)**

[Downloads](#downloads) · [Quick start](#quick-start) · [Devices & FPS](#devices) · [Updates](#updates) · [FAQ](#faq) · [Roadmap](#roadmap) · [Developers](#how-it-works)

## Downloads

<!-- downloads:start -->

**RunnerBuilder 0.6.0 stable** · [Release notes](https://github.com/singlemate/RunnerRecompiled/releases/tag/builder-0.6.0)

| Build on | Download | Setup |
|---|---|---|
| Android 10+ ARM64 | **[Standalone APK](https://github.com/singlemate/RunnerRecompiled/releases/download/builder-0.6.0/RunnerBuilder-0.6.0.apk)** | [No PC needed](android/builder/README.md) |
| Windows x64 | **[RunnerBuilder.exe](https://github.com/singlemate/RunnerRecompiled/releases/download/builder-0.6.0/RunnerBuilder.exe)** | [Windows guide](pc/BUILDER.md) |
| macOS 12+ · Intel & Apple Silicon | **[DMG](https://github.com/singlemate/RunnerRecompiled/releases/download/builder-0.6.0/RunnerBuilder-0.6.0-1-macOS.dmg)** | [Drag to Applications](pc/MACOS.md) |
| Linux x86_64 | [DEB](https://github.com/singlemate/RunnerRecompiled/releases/download/builder-0.6.0/runnerbuilder_0.6.0-1_amd64.deb) · [RPM](https://github.com/singlemate/RunnerRecompiled/releases/download/builder-0.6.0/runnerbuilder-0.6.0-1.x86_64.rpm) · [Arch](https://github.com/singlemate/RunnerRecompiled/releases/download/builder-0.6.0/runnerbuilder-0.6.0-1-x86_64.pkg.tar.zst) · [AppImage](https://github.com/singlemate/RunnerRecompiled/releases/download/builder-0.6.0/RunnerBuilder-0.6.0-1-x86_64.AppImage) · [TAR.XZ](https://github.com/singlemate/RunnerRecompiled/releases/download/builder-0.6.0/RunnerBuilder-0.6.0-1-x86_64.tar.xz) | [Linux guide](#linux-x86_64) |

<details>
<summary>Other Mac downloads and SHA-256 checksums</summary>

The macOS updater uses the [PKG installer](https://github.com/singlemate/RunnerRecompiled/releases/download/builder-0.6.0/RunnerBuilder-0.6.0-1-macOS.pkg). You can also download the [app ZIP](https://github.com/singlemate/RunnerRecompiled/releases/download/builder-0.6.0/RunnerBuilder-0.6.0-1-macOS.zip).

[Release checksums](https://github.com/singlemate/RunnerRecompiled/releases/download/builder-0.6.0/SHA256SUMS.txt) · [Additional Linux checksums](https://github.com/singlemate/RunnerRecompiled/releases/download/builder-0.6.0/SHA256SUMS-linux-0.6.0-1.txt)

</details>

<!-- downloads:end -->

<a name="060-preview"></a>

### Moving saves to 0.6.0

<details>
<summary>Shared APK and save migration</summary>

All nine desktop packages use the same Android APK. Standalone 0.5.4 uses the same package ID and signing certificate. Back up your save before trying an upgrade. Personal APKs and `.mobile.preview` store progress separately.

1. Close the old game and keep it installed. Leave room for another copy. Select your GOG source and authorize the computer on the unlocked Android device.
2. With ADB, the computer builds and transfers a private runtime. Keep `RunnerRuntime.rr` beside `RunnerBuilder.apk` for retries. Only accept it if the 16 hex digits match your own builder log.
3. Select **Import previous Runner.dat** if offered. Otherwise use **Files → Import Runner.dat** with your backup before starting a new game. Existing progress is preserved. Check your progress before removing the old copy.
4. Without ADB, copy the APK and `MirrorsEdge-GOG.zip`, then build on Android.

[Save migration](pc/BUILDER.md#save-migration) · [Linux](pc/LINUX.md) · [macOS](pc/MACOS.md)

</details>

## Quick start

**Check your phone or tablet first.** You need Android 10 or later, a 64-bit ARM system and a compatible [Vulkan 1.3 GPU driver](pc/dxvk/README.md). The Android system loader alone can report a higher version than the driver supports.

Only the GOG edition is supported. Choose one source and leave the space shown **after** copying it to the device that will build the game. The first build needs internet access.

| Game source | Free on Android | Free on computer |
|---|---:|---:|
| Installed folder with `Binaries`, `Engine` and `TdGame` | 16 GiB | 16 GiB |
| ZIP of that folder | 16 GiB | 28 GiB |
| [GOG offline installer 41238](android/builder/GOG-INSTALLERS.md) · EXE and all three BIN files | 21 GiB | 37 GiB |

### Android without a PC

1. Install the standalone APK and select your game source.
2. Tap **Build game** and keep the app open. RunnerBuilder downloads the Microsoft and NVIDIA runtime files and compiles locally.
3. Tap **Back → Play**. You can do this without Termux or Winlator.

| Build complete on Android (0.4.0) | Touch controls and performance overlay (Adreno 830) |
|---|---|
| ![Return to the launcher after compilation](.github/screens/build.png) | ![Rooftop gameplay with virtual sticks](.github/screens/rooftops.png) |

### Build on a computer

All desktop packages use the same signed APK as Android. If you have an older personal APK, keep its signing key and [move your save](#060-preview) before removing the old app.

1. Open RunnerBuilder using the [setup guide for your platform](#downloads). On Mac, open the DMG, drag RunnerBuilder to **Applications**, eject the image and launch the app from Applications.
2. Select your game source and output folder. Review the Android SDK terms and allow the required tools to download.
3. Choose **APK + ZIP** for a manual install or connect an Android device for installation via ADB. Start the build. For ADB transfers, check the 16 hex digits on Android against your own builder log before accepting.
4. For a manual install, copy the APK and `MirrorsEdge-GOG.zip` to Android. Install the APK, select the ZIP and choose **Build game**. Allow 16 GiB free after copying the ZIP.

**Keep your private runtime, game archive and backups private.**

<details>
<summary>Windows, Linux and macOS installation notes</summary>

- **Windows** may warn about the unsigned EXE. For direct installation, enable USB or Wi-Fi debugging and authorize the computer.
- **Linux** users can find the [installation commands](#linux-x86_64) below.
- **macOS** may block the app because it lacks Apple notarization. RunnerBuilder offers to install Homebrew and missing tools before building. The launcher passed automated checks. A full personal game build on Mac hardware still needs testing.

</details>

### Linux x86_64

<details>
<summary>Linux installation commands</summary>

<!-- linux-install:start -->

**RunnerBuilder 0.6.0** · [Additional Linux checksums](https://github.com/singlemate/RunnerRecompiled/releases/download/builder-0.6.0/SHA256SUMS-linux-0.6.0-1.txt) · [Инструкция на русском](pc/LINUX.md#установка)

Choose one format and run the commands from the download directory. Install packaging revisions of the same version manually.

| System | Download | Install or run |
|---|---|---|
| Ubuntu / Debian | [DEB](https://github.com/singlemate/RunnerRecompiled/releases/download/builder-0.6.0/runnerbuilder_0.6.0-1_amd64.deb) | `sudo apt install ./runnerbuilder_0.6.0-1_amd64.deb` |
| Fedora | [RPM](https://github.com/singlemate/RunnerRecompiled/releases/download/builder-0.6.0/runnerbuilder-0.6.0-1.x86_64.rpm) | `sudo dnf install ./runnerbuilder-0.6.0-1.x86_64.rpm` |
| Arch Linux | [Arch](https://github.com/singlemate/RunnerRecompiled/releases/download/builder-0.6.0/runnerbuilder-0.6.0-1-x86_64.pkg.tar.zst) | `sudo pacman -U ./runnerbuilder-0.6.0-1-x86_64.pkg.tar.zst` |
| Portable, single file | [AppImage](https://github.com/singlemate/RunnerRecompiled/releases/download/builder-0.6.0/RunnerBuilder-0.6.0-1-x86_64.AppImage) | `chmod +x RunnerBuilder-0.6.0-1-x86_64.AppImage` then `./RunnerBuilder-0.6.0-1-x86_64.AppImage` |
| Portable, no FUSE required | [TAR.XZ](https://github.com/singlemate/RunnerRecompiled/releases/download/builder-0.6.0/RunnerBuilder-0.6.0-1-x86_64.tar.xz) | `tar -xJf RunnerBuilder-0.6.0-1-x86_64.tar.xz` then `./RunnerBuilder-0.6.0-1-x86_64/runnerbuilder` |

Verify the checksums before installing unsigned RPM or Arch packages.

Portable packages bundle Qt 6, Python and LLVM and require glibc 2.36 or later.

If FUSE is unavailable, run `./RunnerBuilder-0.6.0-1-x86_64.AppImage --appimage-extract-and-run`.

<!-- linux-install:end -->

After installing a distribution package, open **RunnerBuilder** from the applications menu or run `runnerbuilder` as your regular user.

Select your installed GOG folder, ZIP or [offline installer](android/builder/GOG-INSTALLERS.md) and an output folder.
Choose **APK + ZIP**, **USB** or **Wi-Fi**, review and accept the Android SDK terms, then click **Build**.
Review any missing packages and approve installation if prompted. The builder checks again and continues automatically.
It downloads the NDK on first use and ADB only for device installs.
Only DEB supports automatic installation of future updates. For other formats, download the matching file when notified.

</details>

## Updates

Stable releases are selected by default. Back up your save before changing packages. In 0.6.0 use **Files → Export Runner.dat**.

- **Android and Windows** can download updates automatically. Auto-install is optional. Android may ask you to confirm.

- **Linux and macOS** — upgrade manually from the 0.3.7 previews. AppImage, RPM, Arch and TAR.XZ users should update manually using the same format.

[Update channels and automatic installation](updates/README.md#update-support-by-platform)

## Devices

- **Adreno** — start with the system driver. On supported devices you can compare a Turnip package via AdrenoTools. Keep the scene and resolution fixed.
- **Mali** — use the system driver. Try **Settings → Graphics → Mali-G57** on G57, or start with a 30 FPS cap, reduced resolution and MSAA off.

The first three rows show 20-minute averages in different scenes. The remaining rows describe compatibility. The overlay in the screenshot shows a separate session.

| Device | GPU or chipset | Observed result |
|---|---|---|
| Lenovo Legion Y700 Gen 4 (TB322FC) | Adreno 830 | **55.31 FPS** · Prologue, 2024×1264 |
| Redmi Note 14 Pro 4G | Mali-G57 MC2 | **27.03 FPS** · Training Area, 960×432 |
| Samsung Galaxy A34 5G (SM-A346E) | Mali-G68 MC4 | **29.87 FPS** · Training Area, 936×432, Android 16 |
| Retroid Pocket G2 | QTI SG6275P | [30 FPS on lowest settings](https://github.com/singlemate/RunnerRecompiled/issues/3#issuecomment-8262166613) |
| AYN Odin 2 Portal Pro | Adreno 740 | [Language selection and invincibility confirmed](https://github.com/singlemate/RunnerRecompiled/issues/4#issuecomment-8263043828) |
| Samsung Galaxy Z Fold6 | Adreno 750 | Runs with Mesa Turnip |

<details>
<summary>Test versions, graphics settings and firmware</summary>

We tested Windows-built APKs from [RunnerBuilder 0.5.0](https://github.com/singlemate/RunnerRecompiled/releases/tag/builder-0.5.0) on the Lenovo and Redmi with the system GPU drivers. Both completed 20 minutes of movement and camera turns without a crash. The FPS figures are averages for different scenes and graphics settings.

- **Lenovo Legion Y700 Gen 4 (TB322FC)** (Snapdragon 8 Elite, Adreno 830) — **55.31 FPS** on the Prologue rooftops at 2024×1264. 62 FPS cap, 2× MSAA, 4× anisotropic filtering, dynamic shadows and bloom enabled.
- **Redmi Note 14 Pro 4G** (Helio G100 Ultra, Mali-G57 MC2) — **27.03 FPS** in the Training Area at 960×432. Mali-G57 preset with a 30 FPS cap, no MSAA, 2× anisotropic filtering, low world detail, dynamic shadows and bloom disabled. Occasional stutters.
- **Samsung Galaxy A34 5G (SM-A346E)** (Mali-G68 MC4) — **29.87 FPS** in the Training Area over 20 minutes at 936×432, 30 FPS cap, SGSR. Android 16, system driver r49p1. [Experimental build and test conditions](pc/dxvk/README.md#galaxy-a34-5g)

On the Galaxy A34, the Android 14 firmware we tested exposed Vulkan 1.1 and failed the launch check. The Android 16 firmware exposed Vulkan 1.3.278. If you see a Vulkan version error, check for a firmware update and include your phone model, firmware and driver version in any bug report.

</details>

## What works

- Swipe gestures, editable touch layouts and an optional performance monitor.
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

## FAQ

**Do I need a PC or a Windows emulator?** No. Install the standalone APK and import the GOG folder, ZIP or offline installer directly on Android.

**Will a Steam copy work?** Only the listed GOG builds are supported.

**Can I move the game to a memory card?** Android must expose a writable location. Keep a backup and check that the game launches after moving it. Testing on removable media is still needed.

## Troubleshooting

- **Game fails the Vulkan check** — check for a firmware update. Include your device model, firmware and GPU driver version in the report.
- **Android crash or visual issue** — open **Settings → Support → Report a bug** immediately after reproducing it.
- **APK installation failed** — retry from RunnerBuilder over USB or Wi-Fi. On Windows, select **[Install report](pc/BUILDER.md#installation-report)** and review the local `install-*.txt` file before attaching it. Installing from a file manager cannot generate this report. Keep full console logs private.

On Android, use **Settings → Support → Report a bug** to open GitHub with your app version, device, chip, Android version, driver and settings filled in. Describe what happened and how to reproduce it. If you open the form from this page, enter your device details manually.

In builds with **Prepare report**, review the diagnostic excerpt and choose **Open form**. Recognized entries are added to the logs field automatically. You can edit the text before submitting. If no entries match, describe the issue as usual.

**Full ZIP** (**Send logs** in 0.6.0) saves a ZIP in `Download/RunnerRecompiled` and opens the share sheet. Review the archive and attach it to the issue yourself. Reports are public. Keep game files, APKs, keys and saves private.

[Report a bug](https://github.com/singlemate/RunnerRecompiled/issues/new?template=bug_report.yml) · [Browse existing issues](https://github.com/singlemate/RunnerRecompiled/issues)

## Roadmap

The next tests focus on save migration between packages, a full build on Mac hardware, [removable storage](https://github.com/singlemate/RunnerRecompiled/issues/10), [import and touch controls](https://github.com/singlemate/RunnerRecompiled/issues/6) and [experimental Shatter effects](https://github.com/singlemate/RunnerRecompiled/issues/1). Reports with the build number, hardware and reproduction steps help us prioritize fixes.

## How it works

RunnerBuilder translates the game's x86 code to C ahead of time. The runtime provides Windows services and sends Direct3D 9 rendering to Vulkan through DXVK. No emulator runs during play.

[Manual build](pc/SELFBUILD.md) · [Lifter design](pc/LIFTER-DESIGN.md)

| Path | Contents |
|---|---|
| `pc/tools/` | The lifter from x86 to C, the build scripts and RunnerBuilder |
| `pc/runtime/` | Runtime: Win32 services, D3D9 bridge, input, audio and Unreal Engine 3 fixes |
| `pc/dxvk/` | Patches for DXVK Native on Android, and their licences |
| `pc/harness/` | Small test programs |
| `android/` | The Android app: launcher, first-run setup, game screen, controls |

Generated code, game data and build outputs stay in a private `work/` folder and are never committed.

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
