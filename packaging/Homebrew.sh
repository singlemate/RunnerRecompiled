#!/bin/bash
# Called only after approval in the macOS app. The user authorizes the signed
# package in Installer. No administrator credentials pass through RunnerBuilder.
set -euo pipefail
export PATH=/usr/bin:/bin:/usr/sbin:/sbin
lang=$1
marker=$2
say_line() {
    if [[ $lang == ru ]]; then echo "$1"; return; fi
    local table="$(dirname "$0")/RunnerBuilder/pc/tools/builder-gui/i18n/$lang.txt"
    if [[ -f "$table" ]]; then
        awk -F '\t' -v key="$1" -v fallback="$2" '$1 == key { print $2; found=1; exit } END { if (!found) print fallback }' "$table"
    else
        echo "$2"
    fi
}
brew=/opt/homebrew/bin/brew
if [[ $(uname -m) != arm64 ]]; then
    say_line "Установщик Homebrew требует Apple Silicon." "Homebrew Installer requires Apple Silicon."
    exit 1
fi
if [[ -x "$brew" ]]; then "$brew" --version; exit 0; fi

umask 077
work=$(mktemp -d "${TMPDIR:-/tmp}/RunnerBuilder.XXXXXXXX")
pkg="$work/Homebrew.pkg"
trap 'rm -f "$pkg"; rmdir "$work" || true' EXIT
trap 'exit 130' TERM INT
check_cancelled() {
    if [[ -f "$marker" ]]; then exit 130; fi
}
wait_step() {
    check_cancelled
    if (( SECONDS >= deadline )); then
        say_line "Время ожидания истекло. Повторите проверку." "Timed out. Check the tools again."
        exit 1
    fi
    sleep 2
}

if ! xcode-select -p >/dev/null 2>&1; then
    say_line "== Подтвердите установку Command Line Tools в macOS" "== Confirm Command Line Tools installation in macOS"
    xcode-select --install
    deadline=$((SECONDS + 3600))
    until xcode-select -p >/dev/null 2>&1; do wait_step; done
fi

check_cancelled
say_line "== Загрузка Homebrew…" "== Downloading Homebrew…"
# Update the URL and checksum together from the official Homebrew/brew release.
url=https://github.com/Homebrew/brew/releases/download/7.0.25/Homebrew.pkg
digest=a72222abac4d88e481b2e76cecf946424969d68c81afeb4369225f1327f2fb54
curl -q --proto '=https' --proto-redir '=https' --fail --silent --show-error --location \
    --connect-timeout 20 --max-time 240 --retry 1 --output "$pkg" "$url"
say_line "== Проверка Homebrew.pkg…" "== Verifying Homebrew.pkg…"
printf '%s  Homebrew.pkg\n' "$digest" | (cd "$work" && shasum -a 256 -c -)
pkgutil --check-signature "$pkg"
spctl --assess --type install "$pkg"

check_cancelled
say_line "== Завершите установку Homebrew и закройте окно установщика" "== Finish installing Homebrew and close Installer"
open -n -W -b com.apple.installer "$pkg" </dev/null >/dev/null 2>&1 &
installer=$!
deadline=$((SECONDS + 3600))
while kill -0 "$installer" 2>/dev/null; do wait_step; done
wait "$installer"
if [[ ! -x "$brew" ]]; then
    say_line "Homebrew не установлен. Остальные пакеты не устанавливались." "Homebrew was not installed. No other packages were installed."
    exit 130
fi
"$brew" --version
