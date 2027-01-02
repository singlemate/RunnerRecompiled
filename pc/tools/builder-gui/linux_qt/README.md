# RunnerBuilder 0.3.7-3 • Linux x86_64

Install or upgrade from the download directory with
```
sudo apt install ./runnerbuilder_0.3.7-3_amd64.deb
```
Start RunnerBuilder from the application menu or run `runnerbuilder` as a regular user.
Qt 6 is included. APT installs Python, LLVM and the system libraries. The CLI works
without a display. Use `runnerbuilder --help` for the available options.

On startup RunnerBuilder checks the public GitHub releases for Linux amd64 packages,
including previews. Click the version button to open the release in your browser
or the refresh button to check again. No update is installed automatically.
You can build while the check is running or when GitHub is unavailable.

Select your installed GOG copy of Mirror’s Edge (Binaries, Engine and TdGame),
an output folder and APK + ZIP, USB or Wi-Fi. Allow 16 GiB free. Review and accept
the Android SDK terms, then press Build. For manual installation copy the APK and
MirrorsEdge-GOG.zip to Android, install the APK and select the ZIP in the app.
Keep the APK, game archive and signing key private. The existing key and cache
remain in ~/.local/share/RunnerBuilder or $XDG_DATA_HOME/RunnerBuilder.

The GUI dynamically links unmodified Debian 12 Qt 6 libraries (LGPL 3) and ICU.
The copyright and license files are in /usr/share/doc/runnerbuilder alongside
the GUI sources. You may replace the shared libraries with compatible versions.
Corresponding Debian source packages, including Debian patches and build scripts:

* https://snapshot.debian.org/package/qt6-base/6.4.2%2Bdfsg-10/
* https://snapshot.debian.org/package/qt6-wayland/6.4.2-1/
* https://snapshot.debian.org/package/icu/72.1-3%2Bdeb12u1/
