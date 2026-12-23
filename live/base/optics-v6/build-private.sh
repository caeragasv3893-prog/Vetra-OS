#!/bin/sh
# Build inside a Debian trixie development environment. Never write to the
# host session, fetch source, or replace /usr/bin/picom. Usage: SOURCE DESTDIR
set -eu
[ "$#" -eq 2 ] || { echo "usage: $0 picom-12.5.tar.gz staging-root" >&2; exit 2; }
src=$(realpath "$1"); dst=$(realpath -m "$2"); [ "$dst" != / ] || exit 2
sum=627fa5d7c590df3ba8d2c41eb35d3859f7826bd28fa49e92a0e04fb60ed77904
printf '%s  %s\n' "$sum" "$src" | sha256sum --check --status || { echo 'Incorrect Picom archive' >&2; exit 2; }
here=$(CDPATH= cd -- "$(dirname -- "$0")" && pwd); tmp=$(mktemp -d)
trap 'rm -rf -- "$tmp"' EXIT HUP INT TERM
# Keep volatile staging paths out of traces, DWARF and build-ids.
export SOURCE_DATE_EPOCH=1731456000 LC_ALL=C TZ=UTC
export CFLAGS="${CFLAGS:-} -ffile-prefix-map=$tmp=. -fdebug-prefix-map=$tmp=."
mkdir "$tmp/src";tar -xf "$src" --strip-components=1 -C "$tmp/src"
(cd "$tmp/src" && git apply --check "$here/v6-from-upstream.patch" && git apply "$here/v6-from-upstream.patch")
meson setup "$tmp/build" "$tmp/src" --buildtype=release -Dregex=false -Ddbus=false -Dopengl=true -Dcompton=false -Dwith_docs=false -Dunittest=false --wrap-mode=nodownload
ninja -C "$tmp/build" -j2 src/picom
lib="$dst/usr/local/share/vetra/optics"
strip --strip-unneeded "$tmp/build/src/picom"
install -D -m 755 "$tmp/build/src/picom" "$lib/picom"
install -D -m 644 "$tmp/src/COPYING" "$lib/COPYING"
cp -R "$tmp/src/LICENSES" "$lib/"
