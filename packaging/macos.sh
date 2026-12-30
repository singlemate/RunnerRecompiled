#!/bin/bash
set -euo pipefail
app=RunnerBuilder.app
id=io.github.singlemate.runnerbuilder
pkg=RunnerBuilder-0.3.7-macOS.pkg
unzip -q RunnerBuilder-0.3.7-macOS.zip
osacompile -o "$app" packaging/launcher.applescript
resources="$app/Contents/Resources"
mv RunnerBuilder-0.3.7-macOS "$resources/RunnerBuilder"
chmod 755 "$resources/RunnerBuilder/RunnerBuilder.command"
bash -n "$resources/RunnerBuilder/RunnerBuilder.command"
mkdir runner.iconset
for n in 16 32 128 256 512; do
    sips -z "$n" "$n" runner.png --out "runner.iconset/icon_${n}x${n}.png" >/dev/null
    sips -z "$((2*n))" "$((2*n))" runner.png --out "runner.iconset/icon_${n}x${n}@2x.png" >/dev/null
done
iconutil -c icns runner.iconset -o "$resources/runner.icns"
plist="$app/Contents/Info.plist"
plutil -replace CFBundleIconFile -string runner.icns "$plist"
plutil -replace CFBundleIdentifier -string "$id" "$plist"
plutil -replace CFBundleName -string RunnerBuilder "$plist"
plutil -replace CFBundleShortVersionString -string 0.3.7 "$plist"
plutil -replace CFBundleVersion -string 0.3.7 "$plist"
plutil -lint "$plist"
codesign --force --sign - "$app"
codesign --verify --strict "$app"
lipo -archs "$app/Contents/MacOS/applet"
pkgbuild --component "$app" --install-location /Applications --identifier "$id" --version 0.3.7 "dist/$pkg"
sudo installer -pkg "dist/$pkg" -target /
pkgutil --pkg-info "$id"
codesign --verify --strict "/Applications/$app"
cd "/Applications/$resources/RunnerBuilder"
test -x RunnerBuilder.command
test -s pc/tools/builder.py
diff -r "$OLDPWD/$resources/RunnerBuilder" .
test -s prebuilt/RunnerRecompiled-shell.apk
python3 -I -X utf8 pc/tools/builder.py --help
