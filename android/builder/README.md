# RunnerBuilder on Android

[Stable APK](../../README.md#downloads) · [Русская инструкция](../../README.ru.md#на-android-без-компьютера) · [Tested devices](../../README.md#devices)

The standalone APK builds directly on Android. Version 0.5.4 desktop builds produce separate personal APKs. The [0.6.0 preview](../../README.md#060-preview) also accepts transfers from the desktop in the same standalone app. Back up your save and check [migration steps](../../pc/BUILDER.md#save-migration) before changing packages.

You need your own supported GOG copy, a 64-bit ARM device running Android 10 or later and a compatible Vulkan 1.3 GPU driver. Check the [driver requirements](../../pc/dxvk/README.md) before importing. A Vulkan 1.3 system loader alone does not guarantee that the GPU meets them.

## First installation

1. Install the ARM64 APK on Android 10 or later. Keep the app in the foreground
   and connect power. After saving the source, allow 21 GiB free for offline installers
   or 16 GiB for installed files.
2. On the welcome screen optionally run **Test compiler**. This checks x86
   decoding, compiles and links a threaded C++ test and loads it locally.
3. Choose the [GOG installer folder](GOG-INSTALLERS.md) for build 41238,
   or import an installed game as a folder or ZIP containing Binaries, Engine and TdGame.
4. After import, choose **Build game**. The first run checks supported binary
   hashes, catalogs and translates x86, then compiles and links for ARM64.
   Completed modules are cached. If Android kills the process, reopen the
   launcher and start the build again.
5. After **Build complete**, select **Back** and **Play**. Subsequent launches
   reuse the verified library. No secondary APK installation, Termux, USB
   connection or online compiler is required.

## Game storage (issue #10)

Choose **Game folder** before importing, or use **Files → Choose folder or move game**
after installation. Pick device storage or a writable card listed by Android and
enter a folder name. The default `pc` preserves the old installation path.
Other names use `Android/data/<package>/files/installs/<name>/MirrorsEdge` on
the selected volume. The game needs direct file paths, so the list is limited
to app-specific storage. Android can remove these files when the app is uninstalled.

- The game content moves. Saves, settings, dependencies, logs, the compiler and
  compiled modules remain on the device. A move alone needs no recompilation.
- Allow space for a second copy, about 11 GiB, until verification finishes.
  Keep the app open and both volumes mounted. Cancel before the final switch
  to retain the original installation. Existing game folders are not overwritten.
- For GOG installers on removable storage, allow 10 GiB of internal temporary
  space and 12 GiB on the card, in addition to the original installers.
  Compilation requires at least 3 GiB free internally.
- If the card is missing, reconnect it before launching. Selecting another
  folder while it is missing changes the location without moving the old data.
- The standalone APK and personal APKs from Windows each have their own
  storage. Select the destination in the Android launcher before USB transfer.

## Controls (issue #6)

Open **Settings → Controls**
before launching the game. Both standalone and Windows-built APKs use the same settings.

- Set **Controller dead zone** (10% by default) and **Touch stick dead zone**
  (5%) independently. Increase the controller threshold if the camera drifts.
  The remapping assumes the original GOG input bindings. Set both to 30% and
  sensitivity to 100% to reproduce the original stick response.
- Select **Swipe** to look around on the free right half of the screen.
  Lifting a finger ends the swipe. The left stick and buttons stay available.
  Camera sensitivity ranges from 25% to 200% and also affects the right stick.
- **Edit touch layout** lets you drag controls and scale the selected item
  from 60% to 170%. Save to apply, cancel to discard or reset to restore
  defaults. Stick positions are resting positions. The active sticks still
  follow the initial touch in their respective halves.
- The optional **Performance monitor** measures up to 600 successful D3D
  Present intervals. After 100 intervals it shows the reciprocal of the
  average duration of the slowest 1%. It resets on pause. Chip readings
  depend on device access to a labelled SoC sensor or the Android CPU
  temperature API. A dash means unavailable. BAT is battery temperature.

Rebuild the JNI shell from this branch before packaging either builder.
Rebuild the game once after updating. To test, hold forward while swiping,
jump, interrupt a gesture by leaving the app, resume and check for drift.
Repeat with a DualSense and compare thresholds at 10% and 30%.

### First-build downloads

The APK contains no game executable, compiled game library or Windows DLLs.
The first build needs internet access to Microsoft and NVIDIA. The app
downloads the Visual C++ 2005 x86 and PhysX 9.23.1019 installers over HTTPS
and verifies their SHA-256 values before extraction. It never runs them.
It selects msvcp80.dll, msvcr80.dll, PhysXCore.dll and PhysXCooking.dll by
hash, rebases the two PhysX files, verifies the final bytes and removes the
installers. The URLs and hashes come from pc/tools/builder.py and selfbuild.py.
If a download fails, check the connection and tap **Build game** again.
Valid downloads and completed modules are reused. If a vendor changes the
installer, report the checksum error instead of using an unverified DLL.

The app needs an ARM64 device with a compatible Vulkan driver.
The on-device builder does not create a second APK to share.
Never publish an archive of your game, the generated files or the signing key.

## Updating and keeping saves

Install the standalone APK over your existing standalone installation. Keep your import and tap **Build game** once. The compiler selects an ARM target based on CPU features and reuses compatible modules. If UE3 regenerates `TdEngine.ini`, the runtime reapplies your language and frame cap.

The standalone package (`org.mirrorsedge.research.mobile`) has its own files and saves. For a legacy personal APK, follow [the migration guide](../../pc/BUILDER.md#save-migration).

Stable updates are the default. Your previous explicit choice is preserved. To receive preview builds, enable **Updates → Pre-release channel**. See [automatic updates and signing](../../updates/README.md).

## Graphics and controls

On the Training Area, try Settings → Graphics → Mali-G57 after first launch.
Apply sets a 30 FPS cap, 2/5 resolution (960x432 on 2400x1080), 2x anisotropic
filtering and the Economy effects settings. It also disables dynamic shadows,
bloom, static and dynamic decals and enhanced PhysX, and sets world detail
to 0. These are one-time changes to regular controls. Selecting 2/5 limits
the redraw frequency of moving on-screen sticks to about 15 Hz. Touch
input and button presses still use their original update path.
Note your old settings before applying. To keep higher detail, try 1/2
resolution first. The CPU scheduling and BC upload improvements are automatic.

If launch fails with a Vulkan version error, check for system updates. Reducing the rendering resolution cannot add missing driver features. After a failed launch, open **Settings → Support → Send logs** and review the report before sharing it.

Open **Settings → Controls** to choose **Swipe** or the default right stick, adjust sensitivity and dead zones, or use **Edit touch layout**. Enable **Performance monitor** for FPS, 1% lows and available temperature readings. A dash means the device did not provide that reading.

## Single-player options

The Cheats tab offers experimental single-player invincibility, bullet
protection, fall protection and rapid recovery. They default to off and
apply at next game start. Disable all and restart to restore normal play.
Any active option disables Runner achievement recording for that session.
Scripted deaths and out-of-bounds resets can still occur.

Changing cheats does not require recompilation. See also [Shatter physics](../../SHATTER.md) and the [REDLINE feasibility review](REDLINE.md).

## Building the development APK

Development host inputs used for testing were Python 3, Java with ECJ, Android
SDK platform 35 and build tools with aapt2 and lib/d8.jar, the ARM64 parts of
NDK 30 (Clang 21), an empty shell rebuilt with matching DXVK and Vulkan probe libraries and a dedicated
Android signing key. Keep the same key
for updates. Run from the repository root, substituting your local paths.

    python -I android/builder/toolchain.py --cache debs --download --out tools.tar
    python -I android/builder/build.py --ecj ecj.jar --android-jar sdk/platforms/android-35/android.jar --build-tools sdk/build-tools/35.0.0 --tools tools.tar --ndk ndk/toolchains/llvm/prebuilt/windows-x86_64 --shell RunnerRecompiled-shell.apk --key mobile-release.json --out RunnerBuilder-0.6.0.apk

The first command verifies the pinned SHA-256 of every Termux ARM64 package.
Omit --download to use only cached files named PACKAGE.deb. The upstream
repository may rotate versions, so retain a verified cache. The test NDK
subset contained sysroot/usr/include, the aarch64-linux-android static C++
libraries and API 29 link inputs, plus AArch64 compiler builtins and unwind
under lib/clang/21/lib/linux. A complete NDK will increase APK size.

Before publishing, run the following checks on the signed APK with Android
SDK build tools on PATH. The Python check reads both ZIP layers and checks
the vendor metadata, known input hashes and toolchain links.

    python -I android/builder/check_apk.py RunnerBuilder-0.6.0.apk
    apksigner verify --verbose RunnerBuilder-0.6.0.apk
    zipalign -c -P 16 4 RunnerBuilder-0.6.0.apk

The installer supplies native executables via nativeLibraryDir. Java expands
the compiler resources into no_backup, then launches the bundled Python.
The build log is no_backup/arm64-040-2/build.log under the app's private
directory. Each tool check or build replaces it. The game library is marked
read-only and loaded to verify required exports before atomic replacement.
Bump BuilderActivity.REV for incompatible compiler or runtime changes to
invalidate the cached library. Test on a modern ARM64 device with Vulkan.
The manifest minimum alone does not ensure toolchain or GPU compatibility.
