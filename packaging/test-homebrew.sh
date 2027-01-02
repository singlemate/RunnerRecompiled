#!/bin/bash
# Exercise the packaged bootstrap logic without downloading or installing anything.
set -eu
source_file=$1
root=$(mktemp -d)
trap 'rm -f "$root"/{test.sh,brew,opened,clt,cancel}; rmdir "$root"' EXIT
export root
# Override macOS commands in a disposable copy. The shipping script has a
# fixed system PATH and never accepts a custom installer, digest or prefix.
{
cat <<'MOCK'
uname() { echo "${machine:-arm64}"; }
xcode-select() {
    if [[ $1 == --install ]]; then touch "$root/clt"; else [[ -e "$root/clt" ]]; fi
}
curl() { touch "$pkg"; }
shasum() { cat >/dev/null; [[ $scenario != corrupt ]]; }
pkgutil() { [[ $scenario != unsigned ]]; }
spctl() { [[ $scenario != blocked ]]; }
open() {
    touch "$root/opened"
    if [[ $scenario == success ]]; then
        printf '#!/bin/bash\necho Homebrew\n' > "$brew"
        chmod +x "$brew"
    fi
}
sleep() { command sleep 0.1; }
MOCK
sed 's|^brew=/opt/homebrew/bin/brew$|brew="$root/brew"|' "$source_file"
} > "$root/test.sh"
export scenario
for scenario in corrupt unsigned blocked; do
    if /bin/bash "$root/test.sh" en "$root/cancel"; then exit 1; fi
    test ! -f "$root/opened"
done
test -f "$root/clt"
if machine=x86_64 /bin/bash "$root/test.sh" en "$root/cancel"; then exit 1; fi
test ! -f "$root/opened"
scenario=success
touch "$root/cancel"
rc=0
/bin/bash "$root/test.sh" en "$root/cancel" || rc=$?
test "$rc" = 130
test ! -f "$root/opened"
rm "$root/cancel"
scenario=cancel
rc=0
/bin/bash "$root/test.sh" en "$root/cancel" || rc=$?
test "$rc" = 130
test -f "$root/opened"
test ! -f "$root/brew"
scenario=success
/bin/bash "$root/test.sh" en "$root/cancel"
test -x "$root/brew"
rm "$root/opened"
/bin/bash "$root/test.sh" en "$root/cancel"
test ! -f "$root/opened"
echo 'Homebrew setup checks passed'
