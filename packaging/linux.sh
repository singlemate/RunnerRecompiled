#!/bin/bash
set -euo pipefail
deb=runnerbuilder_0.3.7-1_amd64.deb
base=pkg/usr/lib/runnerbuilder
mkdir -p "$base" pkg/DEBIAN
tar xzf RunnerBuilder-0.3.7-linux-x86_64.tar.gz -C "$base" --strip-components=1
cat >pkg/DEBIAN/control <<'EOF'
Package: runnerbuilder
Version: 0.3.7-1
Architecture: amd64
Section: devel
Priority: optional
Maintainer: singlemate <98397643+singlemate@users.noreply.github.com>
Homepage: https://github.com/singlemate/RunnerRecompiled
Depends: python3 (>= 3.10), python3-tk, ca-certificates, xdg-utils, libllvm18 | libllvm15 | libllvm16 | libllvm17 | libllvm19 | libllvm20 | libllvm21
Description: Build a personal Android ARM64 APK from a GOG installation
 Includes the desktop interface and command line tool. Requires an installed
 GOG copy of Mirror's Edge. Downloads build tools on first use.
EOF
install -Dm644 runner.png pkg/usr/share/icons/hicolor/256x256/apps/runnerbuilder.png
install -Dm644 "$base/LICENSE" pkg/usr/share/doc/runnerbuilder/copyright
mkdir -p pkg/usr/bin pkg/usr/share/applications
cat >pkg/usr/bin/runnerbuilder <<'EOF'
#!/bin/sh
exec /usr/bin/python3 -I -X utf8 /usr/lib/runnerbuilder/pc/tools/builder-gui/linux_gui.py "$@"
EOF
chmod 755 pkg/usr/bin/runnerbuilder
cat >pkg/usr/share/applications/runnerbuilder.desktop <<'EOF'
[Desktop Entry]
Type=Application
Name=RunnerBuilder
Comment=Build a personal APK for Android ARM64
Comment[ru]=Собрать персональный APK для Android ARM64
Icon=runnerbuilder
Exec=runnerbuilder
Terminal=false
Categories=Development;
EOF
dpkg-deb --root-owner-group --build pkg "dist/$deb"
sudo apt-get update -qq
sudo apt-get install -y "./dist/$deb" desktop-file-utils xvfb xauth
desktop-file-validate /usr/share/applications/runnerbuilder.desktop
runnerbuilder --help
/usr/bin/python3 -c 'import sys; sys.path.insert(0,"/usr/lib/runnerbuilder/pc/tools"); import x86cfg; x86cfg.LLVMDisasm("/usr/bin")'
status=0
xvfb-run -a timeout 5s runnerbuilder || status=$?
test "$status" = 124
sudo apt-get remove -y runnerbuilder
test ! -e /usr/bin/runnerbuilder
