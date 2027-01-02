# RunnerBuilder 0.6.1 for Linux x86_64

Install the DEB package on a Debian-compatible x86_64 system from the download directory.

```sh
sudo apt install ./runnerbuilder_0.6.1-1_amd64.deb
```

Open RunnerBuilder from the desktop or run `runnerbuilder` as a regular user. Qt 6 is included. Select an installed GOG folder, an installed ZIP or the four-part offline installer (41238). Allow 16, 28 or 37 GiB respectively in addition to the source. Choose APK + ZIP, USB or Wi-Fi. Read and accept the Android SDK terms before the first tool download. The command line is available through `runnerbuilder --help`.

При первом запуске выберите источник игры GOG и папку результата. Для ручной установки выберите **APK + ZIP**. Для подключения по USB или Wi-Fi включите отладку на Android и подтвердите подключение. Для повторной установки оставьте RunnerRuntime.rr рядом с RunnerBuilder.apk.

The build cache lives in `$XDG_DATA_HOME/RunnerBuilder` or `~/.local/share/RunnerBuilder`. Keep your game files and RunnerRuntime.rr private. The APK already carries the official release signature. The updater checks the stable feed by default. Select **Pre-release** for previews. **Notify** only checks, **Auto-download** saves the package under Downloads/RunnerBuilder and **Auto-install** requests system authorization via pkexec. Restart the application after installation. On desktops without a policy agent use the manual APT command above.

## Building all five formats

The Linux job in `.github/workflows/build-all.yml` generates the desktop shell archive and icon, then builds inside Debian 12 x86_64. Run the scripts from this directory in a clean checkout with the same dependencies as CI. Download the AppImage Type 2 runtime from the pinned release listed in `packages/README.md` as `runtime-x86_64`.

1. Run `bash build.sh` to build the Qt DEB.
2. Run `bash packages/build.sh` to check the runtime hash, extract the DEB and create the RPM, Arch, AppImage and TAR.XZ packages. All five files and the checksum list go into `out/`.
3. Run `bash packages/verify.sh` to unpack and check the artifacts. The DEB supports automatic updates. The other formats notify users of new versions.

## Licenses

The GUI dynamically links unmodified Debian 12 Qt 6 libraries (LGPL 3) and ICU.
The copyright and license files are in /usr/share/doc/runnerbuilder alongside
the GUI sources. You may replace the shared libraries with compatible versions.
Corresponding Debian source packages, including Debian patches and build scripts:

* https://snapshot.debian.org/package/qt6-base/6.4.2%2Bdfsg-10/
* https://snapshot.debian.org/package/qt6-wayland/6.4.2-1/
* https://snapshot.debian.org/package/icu/72.1-3%2Bdeb12u1/
