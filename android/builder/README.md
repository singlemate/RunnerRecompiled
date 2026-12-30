# Android RunnerBuilder 0.4.0 (personal test)

This variant installs as org.mirrorsedge.research.offline. It has separate saves
and storage. The existing Windows builder and the desktop shell keep their own
package, provider and transfer socket. Use build.py for the offline variant.

## Tablet test

1. Install the personal ARM64 APK. Allow at least 16 GiB free in addition to
   the game archive, connect power and keep the app in the foreground.
2. On the welcome screen optionally run **Test compiler**. This checks x86
   decoding, compiles and links a threaded C++ test and loads it locally.
3. Choose the ZIP of your installed GOG copy (Binaries, Engine and TdGame
   at the archive root). A GOG installer executable is not a game archive.
4. After import, choose **Build game**. The first run checks supported binary
   hashes, catalogs and translates x86, then compiles and links for ARM64.
   Completed modules are cached. If Android kills the process, reopen the
   launcher and start the build again.
5. After **Build complete**, select **Back** and **Play**. Subsequent launches
   reuse the verified library. No secondary APK installation, Termux, USB
   connection or online compiler is required.

This is a debuggable development APK. It includes four files from the user's
personal dependency folder (msvcp80.dll, msvcr80.dll, PhysXCore.dll and
PhysXCooking.dll). Keep it private. A public variant needs a different
dependency import flow and a review of third-party distribution terms.
Never commit the game archive, dependencies, APK or personal key.

## Building the development APK

Development host inputs used for testing were Python 3, Java with ECJ, Android
SDK platform 35 and build tools with aapt2 and lib/d8.jar, the ARM64 parts of
NDK 30 (Clang 21), the 0.3.8 empty shell APK, a personal pc-deps folder with
its rebased subdirectory and a RunnerBuilder signing key. Keep the same key
for updates. Run from the repository root, substituting your local paths.

    python -I android/builder/toolchain.py --cache debs --download --out tools.tar
    python -I android/builder/build.py --ecj ecj.jar --android-jar sdk/platforms/android-35/android.jar --build-tools sdk/build-tools/35.0.0 --tools tools.tar --ndk ndk/toolchains/llvm/prebuilt/windows-x86_64 --shell RunnerRecompiled-shell.apk --deps pc-deps --key personal-key.json --out Runner-0.4.0-offline.apk

The first command verifies the pinned SHA-256 of every Termux ARM64 package.
Omit --download to use only cached files named PACKAGE.deb. The upstream
repository may rotate versions, so retain a verified cache. The test NDK
subset contained sysroot/usr/include, the aarch64-linux-android static C++
libraries and API 29 link inputs, plus AArch64 compiler builtins and unwind
under lib/clang/21/lib/linux. A complete NDK will increase APK size.

The installer supplies native executables via nativeLibraryDir. Java expands
the compiler resources into no_backup, then launches the bundled Python.
The build log is no_backup/arm64-040-2/build.log under the app's private
directory. Each tool check or build replaces it. The game library is marked
read-only and loaded to verify required exports before atomic replacement.
Bump BuilderActivity.REV for incompatible compiler or runtime changes to
invalidate the cached library. Test on a modern ARM64 device with Vulkan.
The manifest minimum alone does not ensure toolchain or GPU compatibility.
