#!/bin/bash
set -euo pipefail
app=RunnerBuilder.app
id=io.github.singlemate.runnerbuilder
pkg=RunnerBuilder-0.6.0-1-macOS.pkg
unzip -q RunnerBuilder-0.6.0-macOS.zip
mkdir -p "$app/Contents/MacOS" "$app/Contents/Resources"
cp packaging/Launcher.swift main.swift
for arch in arm64 x86_64; do
    xcrun swiftc -swift-version 5 -target "$arch-apple-macos12.0" -O main.swift packaging/Devices.swift -o "launcher-$arch"
done
lipo -create launcher-arm64 launcher-x86_64 -output "$app/Contents/MacOS/RunnerBuilder"
plist="$app/Contents/Info.plist"
plutil -create xml1 "$plist"
plutil -insert CFBundleExecutable -string RunnerBuilder "$plist"
plutil -insert CFBundlePackageType -string APPL "$plist"
plutil -insert LSMinimumSystemVersion -string 12.0 "$plist"
resources="$app/Contents/Resources"
cp packaging/Skyline.png packaging/Homebrew.sh "$resources/"
bash -n "$resources/Homebrew.sh"
bash packaging/test-homebrew.sh "$resources/Homebrew.sh"
mv RunnerBuilder-0.6.0-macOS "$resources/RunnerBuilder"
chmod 755 "$resources/RunnerBuilder/RunnerBuilder.command"
bash -n "$resources/RunnerBuilder/RunnerBuilder.command"
mkdir runner.iconset
for n in 16 32 128 256 512; do
    sips -z "$n" "$n" runner.png --out "runner.iconset/icon_${n}x${n}.png" >/dev/null
    sips -z "$((2*n))" "$((2*n))" runner.png --out "runner.iconset/icon_${n}x${n}@2x.png" >/dev/null
done
iconutil -c icns runner.iconset -o "$resources/runner.icns"
plist="$app/Contents/Info.plist"
plutil -insert CFBundleIconFile -string runner.icns "$plist"
plutil -insert CFBundleIdentifier -string "$id" "$plist"
plutil -insert CFBundleName -string RunnerBuilder "$plist"
plutil -insert CFBundleShortVersionString -string 0.6.0 "$plist"
plutil -insert CFBundleVersion -string 0.6.0.1 "$plist"
plutil -lint "$plist"
codesign --force --sign - "$app"
codesign --verify --strict "$app"
lipo -archs "$app/Contents/MacOS/RunnerBuilder"
pkgbuild --component "$app" --install-location /Applications --identifier "$id" --version 0.6.0.1 "dist/$pkg"
ditto -c -k --keepParent "$app" dist/RunnerBuilder-0.6.0-1-macOS.zip
sudo installer -pkg "dist/$pkg" -target /
pkgutil --pkg-info "$id"
codesign --verify --strict "/Applications/$app"
"/Applications/$app/Contents/MacOS/RunnerBuilder" --self-test
cd "/Applications/$resources/RunnerBuilder"
test -x RunnerBuilder.command
test -s pc/tools/builder.py
diff -r "$OLDPWD/$resources/RunnerBuilder" .
test -s prebuilt/RunnerRecompiled-shell.apk
python3 -I -X utf8 pc/tools/builder.py --help
