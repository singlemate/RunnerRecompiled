#!/bin/bash
set -eu
cd "$(dirname "$0")"
if [[ $(uname -s) != Darwin ]]; then
    echo "RunnerBuilder requires macOS."
    exit 1
fi
if [[ $(uname -m) == arm64 ]]; then
    export PATH="/opt/homebrew/bin:/usr/local/bin:$PATH"
else
    export PATH="/usr/local/bin:/opt/homebrew/bin:$PATH"
fi

lang=en
case $(defaults read -g AppleLocale 2>/dev/null || true) in
    ru*) lang=ru ;;
esac
message() {
    if [[ $lang == ru ]]; then echo "$1"; else echo "$2"; fi
}
dialog() {
    /usr/bin/osascript - "$@" <<'APPLESCRIPT'
on run argv
    set promptText to item 1 of argv
    if (count of argv) is 1 then
        return POSIX path of (choose folder with prompt promptText)
    end if
    set choices to items 2 thru -1 of argv
    return button returned of (display dialog promptText buttons choices default button -1 cancel button 1 with title "RunnerBuilder")
end run
APPLESCRIPT
}
cancel=$(message "Отмена" "Cancel")
kind=$(dialog "$(message "Источник игры" "Game source")" "$cancel" "ZIP" "GOG / Setup") || exit 0
if [[ $kind == ZIP ]]; then
    game=$(/usr/bin/osascript -e 'POSIX path of (choose file of type {"zip"})') || exit 0
else
    game=$(dialog "$(message "Выберите папку игры или установщика GOG" "Choose the game or GOG installer folder")") || exit 0
fi
out=$(dialog "$(message "Куда сохранить результат?" "Choose the output folder")") || exit 0
mode=$(dialog "$(message "Сохранить APK и архив или установить через ADB на подключённое устройство?" "Save the APK and ZIP or install on a connected device via ADB?")" "$cancel" "ADB" "APK + ZIP") || exit 0

prefix=/usr/local
if command -v brew >/dev/null; then prefix=$(brew --prefix); fi
export HOMEBREW_PREFIX="$prefix"
export LLVM_PREFIX="${LLVM_PREFIX:-$prefix/opt/llvm}"
export ANDROID_NDK_HOME="${ANDROID_NDK_HOME:-${ANDROID_NDK_ROOT:-$prefix/share/android-ndk}}"
missing=()
if [[ $(uname -m) != arm64 && -f "$game/setup_mirrors_edge_1.01_jpfix_(41238).exe" ]] && ! command -v innoextract >/dev/null; then missing+=(innoextract); fi
if ! command -v python3 >/dev/null || [[ $(command -v python3) == /usr/bin/python3 ]] || ! python3 -I -c 'import sys; sys.exit(sys.version_info < (3, 10))'; then
    missing+=(python)
fi
[[ -d "$LLVM_PREFIX/lib" ]] || missing+=(llvm)
[[ -d "$ANDROID_NDK_HOME/toolchains" ]] || missing+=(android-ndk)
args=()
if [[ $mode == ADB ]]; then
    connection=$(dialog "$(message "Подключение" "Connection")" "$cancel" "Wi-Fi" "USB") || exit 0
    if [[ $connection == Wi-Fi ]]; then
        address=$(/usr/bin/osascript -e 'text returned of (display dialog "Wireless debugging IP:port" default answer "")') || exit 0
        args+=(--connect "$address")
        pair=$(/usr/bin/osascript -e 'text returned of (display dialog "Pairing IP:port (leave blank if paired)" default answer "")') || exit 0
        if [[ -n $pair ]]; then
            code=$(/usr/bin/osascript -e 'text returned of (display dialog "Pairing code" default answer "" with hidden answer)') || exit 0
            args+=(--pair "$pair" --code "$code")
        fi
    fi
    args+=(--device)
    command -v adb >/dev/null || missing+=(android-platform-tools)
fi
if (( ${#missing[@]} )); then
    if ! command -v brew >/dev/null; then
        message "Установите Homebrew с https://brew.sh и повторите запуск." "Install Homebrew from https://brew.sh and try again."
        echo "Missing: ${missing[*]}"
        exit 1
    fi
    dialog "$(message "Установить через Homebrew" "Install via Homebrew") — ${missing[*]}?

Android SDK Terms: https://developer.android.com/studio/terms" "$cancel" "$(message "Принимаю, установить" "Accept and install")" >/dev/null || exit 0
    for tool in "${missing[@]}"; do
        case "$tool" in
            android-*) brew install --cask "$tool" ;;
            *) brew install "$tool" ;;
        esac
    done
    hash -r
fi
umask 077
if [[ $mode == ADB && -f "$out/RunnerRecompiled-pc-personal.apk" ]]; then
    action=$(dialog "$(message "В папке уже есть APK. Повторить установку с тем же источником?" "Existing APK found. Retry installation using the same game source?")" "$cancel" "Build" "Retry") || exit 0
    if [[ $action == Retry ]]; then
        python3 -I -X utf8 -u pc/tools/device.py --game "$game" --apk "$out/RunnerRecompiled-pc-personal.apk" \
            --home "$HOME/Library/Application Support/RunnerBuilder" --lang "$lang" "${args[@]:1}"
        exit
    fi
fi
python3 -I -X utf8 -u pc/tools/builder.py --game "$game" --out "$out" \
    --home "$HOME/Library/Application Support/RunnerBuilder" --lang "$lang" "${args[@]+"${args[@]}"}"
open "$out"
