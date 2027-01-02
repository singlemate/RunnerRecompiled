#!/bin/bash
# CI packaging step. Always start with the signed .app, never the PKG.
set -euo pipefail
version=$(python3 -c 'import json; print(json.load(open("version-builder.json"))["versionName"])')
app=RunnerBuilder.app
dmg="dist/RunnerBuilder-$version-1-macOS.dmg"
mkdir -p dist
codesign --verify --strict "$app"
test "$(plutil -extract CFBundleShortVersionString raw "$app/Contents/Info.plist")" = "$version"
swift packaging/DiskLayout.swift
tiffutil -cathidpicheck install.png install@2x.png -out install.tiff
dmgbuild -s packaging/dmg-settings.py "RunnerBuilder $version" "$dmg"
hdiutil verify "$dmg"
work=$(mktemp -d)
mount="$work/image"
mkdir "$mount" "$work/Applications"
hdiutil attach -readonly -nobrowse -mountpoint "$mount" "$dmg"
trap 'hdiutil detach "$mount"' EXIT
test "$(readlink "$mount/Applications")" = /Applications
test -s "$mount/.DS_Store"
test -x "$mount/$app/Contents/MacOS/RunnerBuilder"
codesign --verify --strict "$mount/$app"
ditto "$mount/$app" "$work/Applications/$app"
hdiutil detach "$mount"
trap - EXIT
copy="$work/Applications/$app"
diff -r "$app/Contents" "$copy/Contents"
codesign --verify --strict "$copy"
lipo "$copy/Contents/MacOS/RunnerBuilder" -verify_arch arm64 x86_64
"$copy/Contents/MacOS/RunnerBuilder" --self-test
test -x "$copy/Contents/Resources/RunnerBuilder/RunnerBuilder.command"
(cd dist && shasum -a 256 "$(basename "$dmg")" > "$(basename "$dmg").sha256")
