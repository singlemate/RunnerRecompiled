Name: runnerbuilder
Version: %{builder_version}
Release: %{builder_revision}
Summary: Qt 6 builder for personal Android ARM64 APKs
License: MIT
URL: https://github.com/singlemate/RunnerRecompiled
Requires: python3 >= 3.10, llvm-libs, openssl, ca-certificates, xdg-utils, polkit, qt6-qtbase-gui >= 6.4
%global debug_package %{nil}
%global __brp_python_bytecompile %{nil}
%description
Build an Android APK from your own GOG installation. No game files are included.
%install
cp -a %{payload}/. %{buildroot}/
%files
/usr/bin/runnerbuilder
/usr/lib/runnerbuilder
/usr/share/applications/runnerbuilder.desktop
/usr/share/icons/hicolor/256x256/apps/runnerbuilder.png
/usr/share/doc/runnerbuilder
/usr/share/licenses/runnerbuilder
