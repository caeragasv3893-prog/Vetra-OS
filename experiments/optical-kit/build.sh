#!/bin/bash
# Build-only companion: never installs software or contacts a display or the network.
set -euo pipefail
export LC_ALL=C TZ=UTC SOURCE_DATE_EPOCH=1731456000
umask 022
[[ $# == 2 && -f $1 && -d $2 ]] || { echo "usage: bash build.sh PICOM_12.5_ORIG_TAR_GZ EXISTING_OUTPUT_DIR" >&2; exit 2; }
src=$(realpath -- "$1"); dest=$(realpath -- "$2")
here=$(cd -- "$(dirname -- "$0")" && pwd -P)
out=$dest/vetra-optical-kit-12.5-amd64.tar.gz
[[ ! -e "$out" && ! -L "$out" ]] || { echo "Refusing to overwrite $out" >&2; exit 1; }
[[ $(uname -m) == x86_64 && $(dpkg --print-architecture) == amd64 ]] || { echo "Tested build target: Debian trixie amd64" >&2; exit 1; }
tmp=$(mktemp -d); publication=''
trap 'rm -rf -- "$tmp"; if [[ -n "$publication" ]]; then rm -f -- "$publication"; fi' EXIT
bundle=$tmp/kit
mkdir -p "$bundle"/{bin,licenses,source}
cp -- "$src" "$bundle/source/picom_12.5.orig.tar.gz"
cp -- "$here"/{refraction.patch,no-external-plugins.patch,build.sh,README.md} "$bundle/source/"
(cd "$bundle/source" && sha256sum --strict -c - <<'HASHES'
627fa5d7c590df3ba8d2c41eb35d3859f7826bd28fa49e92a0e04fb60ed77904  picom_12.5.orig.tar.gz
b53b0746cbe80468f28621b3e1cc4172908167580aef69aa2e6a6e068711066d  refraction.patch
db82026717c18ae02de67a8e23ab3265f62f7332dc4ede5ab8d00b5b5887473f  no-external-plugins.patch
HASHES
)
mkdir "$tmp/src"
tar -xzf "$bundle/source/picom_12.5.orig.tar.gz" --strip-components=1 --no-same-owner -C "$tmp/src"
(cd "$tmp/src" && patch --batch --fuzz=0 -p1 <"$bundle/source/refraction.patch" && patch --batch --fuzz=0 -p1 <"$bundle/source/no-external-plugins.patch")
cp -- "$tmp/src"/{COPYING,CONTRIBUTORS,LICENSE.spdx} "$tmp/src"/LICENSES/{MIT,MPL-2.0} "$bundle/licenses/"
export GIT_CEILING_DIRECTORIES="$tmp" CFLAGS="-O2 -ffile-prefix-map=$tmp=. -fdebug-prefix-map=$tmp=."
# No fallback downloads, no optional D-Bus service and no install/autostart targets.
meson setup "$tmp/build" "$tmp/src" --buildtype=release --wrap-mode=nodownload \
    -Dopengl=true -Ddbus=false -Dregex=false -Dcompton=false -Dwith_docs=false -Dunittest=true
meson compile -C "$tmp/build" -j 4 picom
env -u DISPLAY -u VETRA_REFRACTION_LAB meson test -C "$tmp/build" --no-rebuild --print-errorlogs
install -m 755 "$tmp/build/src/picom" "$bundle/bin/vetra-optical-lab"
strip --strip-unneeded "$bundle/bin/vetra-optical-lab"
readelf -d "$bundle/bin/vetra-optical-lab" > "$tmp/dynamic"
if grep -Eq '\((RUNPATH|RPATH)\)' "$tmp/dynamic"; then echo 'Embedded library path not allowed' >&2; exit 1; fi
readelf --dyn-syms --wide "$bundle/bin/vetra-optical-lab" > "$tmp/symbols"
if grep -Eq ' UND +dlopen(@|$)' "$tmp/symbols"; then echo 'Unexpected external plugin loader' >&2; exit 1; fi
sed -n 's/.*(NEEDED).*\[\([^]]*\)\].*/\1/p' "$tmp/dynamic" | sort -u >"$bundle/NEEDED"
test -s "$bundle/NEEDED"
cp -- "$here/README.md" "$bundle/README.md"
(cd "$bundle" && sha256sum bin/* source/* licenses/* NEEDED README.md > SHA256SUMS)
publication=$(mktemp "$dest/.vetra-optical-publish.XXXXXX")
tar --sort=name --owner=0 --group=0 --numeric-owner --mtime="@$SOURCE_DATE_EPOCH" --mode='u+rwX,go+rX,go-w' \
    -C "$tmp" -cf - kit | gzip -n -9 >"$publication"
chmod 644 "$publication"
ln -- "$publication" "$out"  # atomic publication; never overwrites an existing result
sha256sum "$out"
