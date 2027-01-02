#!/bin/bash
# Run in the linux_qt directory after building the matching DEB.
set -euo pipefail
export LC_ALL=C.UTF-8
src=$PWD/packages
out=$PWD/out
mkdir "$out"
deb=(runnerbuilder_*_amd64.deb)
test "${#deb[@]}" = 1
version=$(dpkg-deb -f "$deb" Version)
[[ $version =~ ^[0-9]+\.[0-9]+\.[0-9]+-[0-9]+$ ]]
runtime=$PWD/runtime-x86_64
echo '2fca8b443c92510f1483a883f60061ad09b46b978b2631c807cd873a47ec260d  runtime-x86_64' | sha256sum -c -
work=$(mktemp -d)
cp "$deb" "$out/"
dpkg-deb -x "$deb" "$work/native"
install -m755 prepare "$work/prepare"
cd "$work"
python3 "$src/adapt.py" native
base=native/usr/lib/runnerbuilder
doc=native/usr/share/doc/runnerbuilder
mkdir portable
mv "$base"/{lib,plugins,qt.conf} portable/
mv "$doc"/*.copyright "$doc"/{LGPL-3,GPL-3} portable/
mv "$doc"/{README.md,build.sh,runnerbuilder} .
install -Dm644 "$base/LICENSE" native/usr/share/licenses/runnerbuilder/LICENSE

cp "$src/README.md" "$doc/"
cp -r "$src" "$doc/"
# Newer Arch Qt libraries disallow copy relocations for protected symbols.
g++ -std=c++17 -O2 -Wall -Wextra -fstack-protector-strong -fPIC -pie -Wl,-z,relro,-z,now \
    "$doc/main.cpp" $(pkg-config --cflags --libs Qt6Widgets Qt6Network) -s -o "$base/RunnerBuilder"
g++ -std=c++17 -fPIC -pie "$doc/test.cpp" $(pkg-config --cflags --libs Qt6Widgets Qt6Network) -o ui-test
cp -r "$base/pc" .
cp "$base/runner.png" .
for lang in ru_RU en_US; do
    LC_ALL=$lang.UTF-8 QT_QPA_PLATFORM=offscreen ./ui-test
done
rpmbuild -bb --define "builder_version ${version%-*}" --define "builder_revision ${version##*-}" --define "_topdir $work/rpmbuild" --define "payload $work/native" "$src/runnerbuilder.spec" >rpm.log
cp rpmbuild/RPMS/x86_64/*.rpm "$out/"
(
    cd native
    size=$(du -sb usr | cut -f1)
    cat > .PKGINFO <<EOF
pkgname = runnerbuilder
pkgbase = runnerbuilder
pkgver = ${version}
pkgdesc = Build an Android ARM64 APK from your GOG installation
url = https://github.com/singlemate/RunnerRecompiled
builddate = $(date +%s)
packager = RunnerRecompiled
size = $size
arch = x86_64
license = MIT
depend = python>=3.10
depend = qt6-base>=6.4
depend = llvm-libs
depend = openssl
depend = ca-certificates
depend = polkit
depend = xdg-utils
EOF
    bsdtar --uid 0 --gid 0 -czf .MTREE --format=mtree --options='!all,use-set,type,uid,gid,mode,time,size,sha256,link' .PKGINFO usr
    bsdtar --uid 0 --gid 0 -cf - .PKGINFO .MTREE usr | zstd -f -q -T2 -12 -o "$out/runnerbuilder-${version}-x86_64.pkg.tar.zst"
)
cp -a "$base/." portable/
cp -a "$doc" portable/sources
cp "$src/README.md" portable/
install -m755 native/usr/bin/runnerbuilder portable/AppRun
ln -s AppRun portable/runnerbuilder
cp native/usr/share/applications/runnerbuilder.desktop portable/
ln -s runner.png portable/runnerbuilder.png
ln -s runner.png portable/.DirIcon
python3 "$src/portable.py"
cp -a portable smoke
bash "$src/check.sh" "$work/smoke"
name=RunnerBuilder-${version}-x86_64
mksquashfs portable app.sfs -noappend -all-root -comp zstd -Xcompression-level 14 -processors 3 -no-progress
cat "$runtime" app.sfs > "$out/$name.AppImage"
chmod 755 "$out/$name.AppImage"
mv portable "$name"
XZ_OPT='-T2 -4' tar cJf "$out/$name.tar.xz" "$name"

cd "$out"
sha256sum *.deb *.rpm *.pkg.tar.zst *.AppImage *.tar.xz > "SHA256SUMS-linux-$version.txt"
