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
cp live/grub.cfg "$iso/boot/grub/grub.cfg"
mksquashfs "$root" "$iso/live/filesystem.squashfs" -noappend -comp zstd -Xcompression-level 8 -b 1M -no-progress -e boot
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
