#!/bin/bash
set -eu
cd "$(dirname "$0")"
if [[ $(uname -s) != Darwin ]]; then
    echo "RunnerBuilder requires macOS."
    exit 1
fi
if [[ $(uname -m) == arm64 ]]; then
    export PATH="${RUNNER_ADB_DIR:+$RUNNER_ADB_DIR:}/opt/homebrew/bin:/usr/local/bin:$PATH"
else
    export PATH="${RUNNER_ADB_DIR:+$RUNNER_ADB_DIR:}/usr/local/bin:/opt/homebrew/bin:$PATH"
fi

lang=en
case $(defaults read -g AppleLocale 2>/dev/null || true) in
    ru*|de*|fr*|es*|pt*|pl*|zh*) lang=$(defaults read -g AppleLocale | cut -c1-2) ;;
esac
message() {
    if [[ $lang == ru ]]; then echo "$1"; return; fi
    local table="pc/tools/builder-gui/i18n/$lang.txt"
    if [[ -f "$table" ]]; then
        awk -F '\t' -v key="$1" -v fallback="$2" '$1 == key { print $2; found=1; exit } END { if (!found) print fallback }' "$table"
    else
        echo "$2"
    fi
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
# The app supplies explicit paths and a serial, never a shell command string.
serial=""
cancel_status=0
if [[ ${1:-} == --probe || ${1:-} == --install-tools ]]; then
    game=$2
    mode=$3
elif [[ ${1:-} == --gui ]]; then
    [[ $# == 5 ]] || exit 2
    game=$2
    out=$3
    serial=$4
    lang=$5
    cancel_status=130
    mode="APK + ZIP"
    if [[ -n "$serial" ]]; then
        mode=ADB
        [[ $(adb -s "$serial" get-state) == device ]] || {
            message "Устройство отключено. Проверьте подключение." "Device disconnected. Check the connection."
            exit 1
        }
    fi
else
    kind=$(dialog "$(message "Источник игры" "Game source")" "$cancel" "ZIP" "GOG / Setup") || exit "$cancel_status"
    if [[ $kind == ZIP ]]; then
        game=$(/usr/bin/osascript -e 'POSIX path of (choose file of type {"zip"})') || exit "$cancel_status"
    else
        game=$(dialog "$(message "Выберите папку игры или установщика GOG" "Choose the game or GOG installer folder")") || exit "$cancel_status"
    fi
    out=$(dialog "$(message "Куда сохранить результат?" "Choose the output folder")") || exit "$cancel_status"
    mode=$(dialog "$(message "Сохранить APK и архив или установить через ADB на подключённое устройство?" "Save the APK and ZIP or install on a connected device via ADB?")" "$cancel" "ADB" "APK + ZIP") || exit "$cancel_status"
fi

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
if ! compgen -G "$LLVM_PREFIX/lib/libLLVM*.dylib" >/dev/null; then missing+=(llvm); fi
ndk_bin="$ANDROID_NDK_HOME/toolchains/llvm/prebuilt/darwin-x86_64/bin"
[[ -x "$ndk_bin/clang" && -x "$ndk_bin/ld.lld" ]] || missing+=(android-ndk)
if [[ $mode == ADB ]] && ! command -v adb >/dev/null; then missing+=(android-platform-tools); fi

install_missing() {
    for tool in "${missing[@]}"; do
        echo "== Homebrew · $tool"
        case "$tool" in
            android-*) brew install --cask "$tool" ;;
            *) brew install "$tool" ;;
        esac
    done
    hash -r
}

if [[ ${1:-} == --probe ]]; then
    echo "TOOLS ${missing[*]-}"
    exit 0
elif [[ ${1:-} == --install-tools ]]; then
    # Only install the exact set shown in the confirmation dialog.
    [[ ${missing[*]-} == "$4" ]] || { echo "Tools changed. Refresh and retry."; exit 1; }
    if (( ${#missing[@]} )); then install_missing; fi
    exit 0
fi
args=()
if [[ $mode == ADB ]]; then
    if [[ -n "$serial" ]]; then
        args+=("--serial=$serial")
    else
        connection=$(dialog "$(message "Подключение" "Connection")" "$cancel" "Wi-Fi" "USB") || exit "$cancel_status"
        if [[ $connection == Wi-Fi ]]; then
            address=$(/usr/bin/osascript -e 'text returned of (display dialog "Wireless debugging IP:port" default answer "")') || exit "$cancel_status"
            args+=(--connect "$address")
            pair=$(/usr/bin/osascript -e 'text returned of (display dialog "Pairing IP:port (leave blank if paired)" default answer "")') || exit "$cancel_status"
            if [[ -n $pair ]]; then
                code=$(/usr/bin/osascript -e 'text returned of (display dialog "Pairing code" default answer "" with hidden answer)') || exit "$cancel_status"
                args+=(--pair "$pair" --code "$code")
            fi
        fi
    fi
fi
if (( ${#missing[@]} )); then
    if ! command -v brew >/dev/null; then
        message "Установите Homebrew с https://brew.sh и повторите запуск." "Install Homebrew from https://brew.sh and try again."
        echo "Missing: ${missing[*]}"
        exit 1
    fi
    dialog "$(message "Установить через Homebrew" "Install via Homebrew") — ${missing[*]}?

Android SDK Terms: https://developer.android.com/studio/terms" "$cancel" "$(message "Принимаю, установить" "Accept and install")" >/dev/null || exit "$cancel_status"
    install_missing
fi
umask 077
if [[ $mode == ADB && -f "$out/RunnerBuilder.apk" && -f "$out/RunnerRuntime.rr" ]]; then
    action=$(dialog "$(message "В папке уже есть APK. Повторить установку с тем же источником?" "Existing APK found. Retry installation using the same game source?")" "$cancel" "Build" "Retry") || exit "$cancel_status"
    if [[ $action == Retry ]]; then
        python3 -I -X utf8 -u pc/tools/device.py --game "$game" --apk "$out/RunnerBuilder.apk" \
            --home "$HOME/Library/Application Support/RunnerBuilder" --lang "$lang" "${args[@]+"${args[@]}"}"
        exit
    fi
fi
if [[ $mode == ADB ]]; then args+=(--device); fi
python3 -I -X utf8 -u pc/tools/builder.py --game "$game" --out "$out" \
    --home "$HOME/Library/Application Support/RunnerBuilder" --lang "$lang" "${args[@]+"${args[@]}"}"
if [[ ${1:-} != --gui ]]; then open "$out"; fi
