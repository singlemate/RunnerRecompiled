#!/bin/bash
# Build on Debian 12 amd64 with qt6-base-dev, qt6-wayland, dpkg-dev, g++, pkg-config and python3.
# Inputs: official portable archive and 256px runner.png in the current folder.
set -euo pipefail
export LC_ALL=C
out=$PWD
work=$(mktemp -d)
pkg=$work/pkg
base=$pkg/usr/lib/runnerbuilder
doc=$pkg/usr/share/doc/runnerbuilder
mkdir -p "$base/lib" "$pkg/DEBIAN" "$pkg/usr/bin" "$doc" "$work/debian"
tar -xzf RunnerBuilder-0.6.0-linux-x86_64.tar.gz --strip-components=1 -C "$base" \
    --exclude='*/pc/tools/builder-gui/linux_gui.py' --exclude='*/RunnerBuilder' --exclude='*/README.md'
cp runner.png "$base"
cp README.md "$doc"
cp "$base/LICENSE" "$doc/copyright"
cp main.cpp build.sh test.cpp runnerbuilder prepare runnerbuilder.desktop runner.png "$doc"
install -Dm644 runner.png "$pkg/usr/share/icons/hicolor/256x256/apps/runnerbuilder.png"
install -Dm644 runnerbuilder.desktop "$pkg/usr/share/applications/runnerbuilder.desktop"
install -m755 prepare "$base/prepare"
install -m755 prepare "$work/prepare"
install -m755 runnerbuilder "$pkg/usr/bin/runnerbuilder"
g++ -std=c++17 -O2 -Wall -Wextra -fstack-protector-strong -fPIE -pie -Wl,-z,relro,-z,now \
    -Wl,--disable-new-dtags,-rpath,'$ORIGIN/lib' main.cpp $(pkg-config --cflags --libs Qt6Widgets Qt6Network) -s -o "$base/RunnerBuilder"
printf '[Paths]\nPrefix=.\nPlugins=plugins\n' > "$base/qt.conf"
lib=/usr/lib/x86_64-linux-gnu
(
    cd "$lib/qt6/plugins"
    for plugin in platforms/libq{xcb,wayland-generic,wayland-egl,offscreen}.so \
                  wayland-{shell-integration,decoration-client}/*.so \
                  wayland-graphics-integration-client/libqt-plugin-wayland-egl.so \
                  xcbglintegrations/*.so platforminputcontexts/*.so tls/libqopensslbackend.so; do
        install -Dm644 "$plugin" "$base/plugins/$plugin"
    done
)
mapfile -t plugins < <(find "$base/plugins" -name "*.so")
ldd "$base/RunnerBuilder" "${plugins[@]}" | awk '/lib(Qt6|icu).* => / { print $1 }' | sort -u > "$work/libs"
while read -r name; do
    cp -L "$lib/$name" "$base/lib/"
done < "$work/libs"
for package in libqt6core6 qt6-wayland libicu72; do
    cp "/usr/share/doc/$package/copyright" "$doc/$package.copyright"
done
cp /usr/share/common-licenses/{LGPL-3,GPL-3} "$doc/"
g++ -std=c++17 test.cpp $(pkg-config --cflags --libs Qt6Widgets Qt6Network) -o "$work/ui-test"
cp -r "$base/pc" "$work/"
ln -s "$base/runner.png" "$work/runner.png"
for lang in en_US ru_RU; do
    LC_ALL=$lang.UTF-8 QT_QPA_PLATFORM=offscreen "$work/ui-test"
done
cd "$work"
printf 'Source: runnerbuilder\nSection: devel\nPriority: optional\n\nPackage: runnerbuilder\nArchitecture: amd64\n' > debian/control
# Private Qt platform libraries have no public Debian shlibs records.
deps=$(dpkg-shlibdeps --ignore-missing-info -O -e"$base/RunnerBuilder" "${plugins[@]}" "$base"/lib/*.so.* 2> deps.log || { cat deps.log >&2; exit 1; })
deps=$(echo "${deps#shlibs:Depends=}" | sed 's/, /\n/g' | grep -Ev '^(lib(qt6|icu)|qt6-)' | paste -sd, -)
cat > "$pkg/DEBIAN/control" <<EOF
Package: runnerbuilder
Version: 0.6.0-1
Architecture: amd64
Section: devel
Priority: optional
Maintainer: singlemate <98397643+singlemate@users.noreply.github.com>
Homepage: https://github.com/singlemate/RunnerRecompiled
Depends: python3 (>= 3.10), openssl, pkexec, ca-certificates, libssl3, xdg-utils, libllvm18 | libllvm15 | libllvm16 | libllvm17 | libllvm19 | libllvm20 | libllvm21, $deps
Description: Qt 6 desktop builder for personal Android ARM64 APKs
 Requires the installed GOG copy of Mirror's Edge. The Qt 6 runtime
 is bundled. Downloads Android build tools on first use.
EOF
cat "$pkg/DEBIAN/control"
dpkg-deb -Zxz -z5 --root-owner-group --build "$pkg" "$out/runnerbuilder_0.6.0-1_amd64.deb"
