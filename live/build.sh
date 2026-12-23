#!/bin/bash
# Build inside a disposable Linux runner, from the exported Debian root.
set -euo pipefail
cd "$(dirname "$0")/.."
work=$(mktemp -d)
trap 'rm -rf -- "$work"' EXIT
root=$work/root
iso=$work/disc
mkdir -p "$root" "$iso"/{boot/grub,live} out
cp tools/Test-Vetra.ps1 out/
tar --zstd -xf base.tar.zst -C "$root" --numeric-owner
test -x "$root/usr/bin/startx"
rm -f "$root"/{.dockerenv,etc/resolv.conf}
ln -s /run/NetworkManager/resolv.conf "$root/etc/resolv.conf"
echo vetra > "$root/etc/hostname"
printf '127.0.0.1 localhost\n127.0.1.1 vetra\n::1 localhost\n' > "$root/etc/hosts"
ln -sf /proc/self/mounts "$root/etc/mtab"
rm -f "$root/etc/os-release"
cp -a live/root/. "$root/"
# Ship the native test gate alongside the CI-only guest checks.
mkdir -p "$root/usr/local/share/vetra/tests"
cp live/tests/dock_preview_smoke.py live/tests/native_apps_smoke.py live/tests/notification_bus_smoke.py live/tests/notification_ui_smoke.py live/tests/notification_panel_x11.py live/tests/explorer_workflow_smoke.py live/tests/test_file_search.py tests/test_file_ops.py tests/file_commands_ui_probe.py tools/test_vector_icons.py tools/test-desktop-refresh.py tools/test_preferences.py "$root/usr/local/share/vetra/tests/"
cp live/tests/music_search_guest.py "$root/usr/local/share/vetra/tests/"
# Validate the actual ship-root Python/Qt/Gio modules, plus appearance/gesture/transport
# regressions. Temporary HOME and tests live outside the installed desktop and are
# not included in the eventual SquashFS. No host files, sessions or credentials.
qa=$(mktemp -d "$root/tmp/vetra-ui.XXXXXXXX");qpath=${qa#"$root"}
mkdir -m 700 "$qa/home" "$qa/runtime" "$qa/cache"
cp tests/test_music_notch.py tests/test_global_search.py tests/test_seat_typography.py tests/test_greeter.py "$qa/"
chroot "$root" /usr/bin/env HOME="$qpath/home" XDG_RUNTIME_DIR="$qpath/runtime" XDG_CACHE_HOME="$qpath/cache" QT_QPA_PLATFORM=offscreen PYTHONDONTWRITEBYTECODE=1 PYTHONPATH=/usr/local/share/vetra     /usr/bin/python3 -c 'from gi.repository import Gio, GLib; from Xlib.ext import xinput; from PyQt6.QtMultimedia import QMediaPlayer; import music_link, music_notch, global_search, super_tap, seat_view'
for suite in test_music_notch test_global_search test_seat_typography; do
    chroot "$root" /usr/bin/env HOME="$qpath/home" XDG_RUNTIME_DIR="$qpath/runtime" XDG_CACHE_HOME="$qpath/cache" QT_QPA_PLATFORM=offscreen PYTHONDONTWRITEBYTECODE=1 PYTHONPATH=/usr/local/share/vetra         /usr/bin/python3 "$qpath/$suite.py"
done
rm -r -- "$qa"  # only this build's newly-created test directory
find "$root/usr/local/bin" -type f -exec chmod 755 {} +
chmod 0755 "$root/usr/local/sbin/vetra-enable-login"
mkdir -p "$root/home/vetra"/{"Ambiente de Trabalho",Transferências,Modelos,Público,Documentos,Música,Imagens,Vídeos}
chown -R 1000:1000 "$root/home/vetra"
chroot "$root" /usr/bin/python3 -m compileall -q /usr/local/share/vetra
chroot "$root" /usr/bin/python3 /usr/local/share/vetra/atlas.py
# Check dependencies in the actual final rootfs, not the runner. This does
# not replace the real guest login/lock and freedesktop notification gates.
for pair in libglib2.0-bin:gdbus systemd:loginctl systemd:systemd-detect-virt light-locker:light-locker; do
    pkg=${pair%:*}; path=/usr/bin/${pair#*:}
    if [[ ! -x "$root$path" ]] || ! chroot "$root" /usr/bin/dpkg-query -L "$pkg" | grep -Fx "$path" >/dev/null; then
        printf 'Missing session dependency in guest: %s (%s)\n' "$path" "$pkg" >&2; exit 1
    fi
done
chroot "$root" /usr/bin/gdbus help >/dev/null
chroot "$root" /usr/bin/loginctl --version >/dev/null
chroot "$root" /usr/bin/systemd-detect-virt --version >/dev/null
# The slim base uses --no-install-recommends. Check the real image, not the
# CI host: physical Wi-Fi needs an authentication backend and normal policy.
# Resolve Debian alternatives inside chroot (including regulatory.db.p7s).
chroot "$root" /bin/sh -eu -c '
    for pkg in network-manager wpasupplicant wireless-regdb polkitd; do
        [ "$(dpkg-query -W -f="\${Status}" "$pkg")" = "install ok installed" ]
    done
    /usr/sbin/wpa_supplicant -v >/dev/null
    for f in /usr/share/dbus-1/system-services/fi.w1.wpa_supplicant1.service \
             /usr/share/dbus-1/system-services/org.freedesktop.PolicyKit1.service \
             /usr/lib/firmware/regulatory.db /usr/lib/firmware/regulatory.db.p7s; do
        [ -s "$f" ] || { echo "Missing Wi-Fi runtime: $f" >&2; exit 1; }
    done
'
chroot "$root" /usr/bin/dpkg-query -W > out/packages.txt
if grep -Eq '^(plasma-|kwin-|kde-|sddm|libkf[56]|dolphin|konsole|breeze|xfce4|gnome-shell|openbox)' out/packages.txt; then
    echo "Unexpected desktop dependency" >&2
    exit 1
fi
echo "Vetra OS $(cat live/VERSION)" > "$root/etc/issue"
cp "$root"/boot/vmlinuz-* "$iso/live/vmlinuz"
cp "$root"/boot/initrd.img-* "$iso/live/initrd.img"
for extra in config System.map; do
    for path in "$root"/boot/"$extra"-*; do [[ -f $path ]] && cp "$path" "$iso/live/$extra"; done
done
# Verify the private compositor survives the source overlay. Stock is still default.
test -x "$root/usr/bin/picom"; test -x "$root/usr/local/share/vetra/optics/picom"
test -f "$root/usr/local/share/vetra/optics/COPYING"
test -f "$root/usr/local/share/vetra/optics_provider.py"
cp live/grub.cfg "$iso/boot/grub/grub.cfg"
mksquashfs "$root" "$iso/live/filesystem.squashfs" -noappend -comp zstd -Xcompression-level 8 -b 1M -no-progress -e boot
want=$(sha256sum "$root/usr/local/share/vetra/optics/picom" | cut -d" " -f1)
got=$(unsquashfs -cat "$iso/live/filesystem.squashfs" usr/local/share/vetra/optics/picom | sha256sum | cut -d" " -f1)
test "$want" = "$got"
# An independent blank, sparse disk. Test only copies, never the released image.
mkdir -p "$work/volume"
cp -a "$root/home/vetra" "$work/volume/home"
echo VETRA_HOME_1 > "$work/volume/.vetra-v1"
truncate -s 4G "$work/data.raw"
mkfs.ext4 -q -m 0 -L VETRA_DATA -d "$work/volume" "$work/data.raw"
qemu-img convert -f raw -O vdi "$work/data.raw" out/Vetra-Data.vdi
(cd out && sha256sum Vetra-Data.vdi > Vetra-Data.vdi.sha256)
bash live/build-installer-media.sh out
name="Vetra-OS-$(cat live/VERSION)-Live-amd64.iso"
grub-mkrescue -o "out/$name" "$iso" -volid VETRA_LIVE
xorriso -indev "out/$name" -report_el_torito plain 2>&1 | tee "$work/catalog"
grep -q BIOS "$work/catalog"
grep -q UEFI "$work/catalog"
(cd out && sha256sum "$name" | tee "$name.sha256")
