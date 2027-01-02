#!/bin/bash
# Check the actual release files after compression without installing them.
set -euo pipefail
src=$PWD
cd out
sha256sum -c SHA256SUMS-linux-*.txt
version=$(dpkg-deb -f ./*.deb Version)
test "$(rpm -qp --qf '%{VERSION}-%{RELEASE}' ./*.rpm)" = "$version"
bsdtar -xOf ./*.pkg.tar.zst .PKGINFO | grep -Fx "pkgver = $version"
work=$(mktemp -d)
check_runtime() {
    python3 -I -B -c '
import sys, pathlib
root = pathlib.Path(sys.argv[1])
sys.path.insert(0, str(root/"pc/tools"))
import runtime_bundle
identity, package = runtime_bundle.inspect_apk(root/"prebuilt/RunnerRecompiled-shell.apk")
assert package == runtime_bundle.MOBILE
print(sys.argv[2], package, identity)
' "$1" "$2"
}
for format in deb rpm pkg.tar.zst; do
    mkdir "$work/$format"
    if [[ $format == deb ]]; then
        dpkg-deb -x ./*.deb "$work/$format"
    else
        bsdtar -xf ./*."$format" -C "$work/$format"
    fi
    base="$work/$format/usr/lib/runnerbuilder"
    cmp "$base/version-builder.json" "$work/deb/usr/lib/runnerbuilder/version-builder.json"
    cmp "$base/prebuilt/RunnerRecompiled-shell.apk" "$work/deb/usr/lib/runnerbuilder/prebuilt/RunnerRecompiled-shell.apk"
    check_runtime "$base" "$format"
    test -x "$base/RunnerBuilder"
    bash "$base/prepare" cli --help >/dev/null
done
name=RunnerBuilder-$version-x86_64
tar -xJf "$name.tar.xz" -C "$work"
image=$PWD/$name.AppImage
cd "$work"
"$image" --appimage-extract >/dev/null
for folder in "$name" squashfs-root; do
    cmp "$folder/version-builder.json" deb/usr/lib/runnerbuilder/version-builder.json
    cmp "$folder/prebuilt/RunnerRecompiled-shell.apk" deb/usr/lib/runnerbuilder/prebuilt/RunnerRecompiled-shell.apk
    check_runtime "$folder" "$folder"
    bash "$src/packages/check.sh" "$work/$folder"
done
echo "All five Linux packages verified for $version"
