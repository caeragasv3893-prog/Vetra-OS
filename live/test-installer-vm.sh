#!/bin/bash
# Starts two isolated QEMU guests. Never accepts a disk argument and never touches users' VMs.
set -euo pipefail
cd "$(dirname "$0")/.."
work=$(mktemp -d); pid=; keyboard=
touch "$work/VETRA_CREATED_CI_GUEST"
umask 077; python3 -c 'import secrets,string; print("".join(secrets.choice(string.ascii_lowercase) for _ in range(24)))' >"$work/test-secret"
trap '[[ -z $keyboard ]] || kill "$keyboard" 2>/dev/null || true; [[ -z $pid ]] || kill "$pid" 2>/dev/null || true; rm -rf -- "$work"' EXIT
mkdir -p evidence "$work/overlay/scripts/init-bottom"
shopt -s nullglob
media=(out/Vetra-OS-*-Live-amd64.iso)
[[ ${#media[@]} == 1 && -f out/Vetra-Instalar.vdi && ! -L out/Vetra-Instalar.vdi ]]
(cd out && sha256sum -c Vetra-Instalar.vdi.sha256)
qemu-img convert -f vdi -O qcow2 out/Vetra-Instalar.vdi "$work/install.qcow2"
xorriso -osirrox on -indev "${media[0]}" -extract /live/vmlinuz "$work/kernel" -extract /live/initrd.img "$work/initrd"
# Only the extracted QA copy is writable; the shipped ISO is unchanged.
chmod u+w "$work/initrd"
install -m755 live/tests/installed-boot/zz-vetra-install-fixture "$work/overlay/scripts/init-bottom/zz-vetra-installer"
install -m755 live/tests/installed-boot/install "$work/overlay/vetra-ci-install"
install -m755 live/tests/installed-boot/firstboot "$work/overlay/vetra-ci-firstboot"
install -m644 live/tests/installed-boot/greeter-ready.py "$work/overlay/vetra-ci-greeter-ready"
install -m644 live/tests/installed-boot/session-probe.py "$work/overlay/vetra-ci-session"
install -m600 "$work/test-secret" "$work/overlay/vetra-ci-pass"
# initramfs-tools runs the precomputed ORDER files. Append only the new entry to the REAL list.
unmkinitramfs "$work/initrd" "$work/original"
orig=$(find "$work/original" -path '*/scripts/init-bottom/ORDER' -type f -print -quit)
test -n "$orig"
cat "$orig" >"$work/overlay/scripts/init-bottom/ORDER"
echo '/scripts/init-bottom/zz-vetra-installer "$@"' >>"$work/overlay/scripts/init-bottom/ORDER"
(cd "$work/overlay"; find . -print0 | cpio --null -o -H newc --owner 0:0 | gzip -1) >> "$work/initrd"
accel=(-accel tcg,thread=multi -cpu max)
if [[ -r /dev/kvm && -w /dev/kvm ]]; then accel=(-accel kvm -cpu host); fi
boot() {
    local mark=$1 log=$2; shift 2
    local tag="" monitor=()
    if [[ $mark == VETRA_INSTALLED_DISK_BOOT_OK ]]; then
        tag=bios; [[ $log != *uefi* ]] || tag=uefi
        ln -s "$PWD/$log" "$work/serial-$tag"
        rm -f -- "$work/keyboard.sock"
        monitor=(-usb -device usb-tablet -monitor "unix:$work/keyboard.sock,server=on,wait=off")
    fi
    qemu-system-x86_64 "${accel[@]}" -m 4096 -smp 2 -vga std -display none -nic none \
      -smbios type=1,product=VetraInstallCI -drive "file=$work/install.qcow2,if=virtio,format=qcow2" \
      -serial "file:$log" "${monitor[@]}" -no-reboot "$@" & pid=$!
    if [[ -n $tag ]]; then
        python3 live/tests/installed-boot/host-input.py "$work" "$tag" & keyboard=$!
    fi
    for _ in {1..300}; do
        if grep -qE 'VETRA_(DISPOSABLE_INSTALL|INSTALLED_BOOT)_FAILED' "$log" 2>/dev/null; then tail -60 "$log"; return 1; fi
        if grep -q "$mark" "$log" 2>/dev/null; then
            for _ in {1..60}; do kill -0 "$pid" 2>/dev/null || break; sleep .5; done
            if kill -0 "$pid" 2>/dev/null; then kill "$pid"; fi
            wait "$pid" || true;pid=
            if [[ -n $keyboard ]]; then wait "$keyboard"; keyboard=; fi
            return 0
        fi
        kill -0 "$pid" 2>/dev/null || break; sleep 2
    done
    tail -70 "$log" || true; return 1
}
# The injected installer owns ttyS0. Do not let agetty hang up its open
# progress stream while the full-disk scan is running. CI live boot only.
boot VETRA_DISPOSABLE_INSTALL_OK evidence/install.log -cdrom "${media[0]}" -kernel "$work/kernel" -initrd "$work/initrd" \
    -append 'boot=live components console=tty0 console=ttyS0,115200n8 systemd.mask=serial-getty@ttyS0.service hostname=vetra username=vetra'
# No -kernel, initrd, optical drive, or persistence image: firmware must boot the installed disk.
boot VETRA_INSTALLED_DISK_BOOT_OK evidence/installed-boot-bios.log -boot c
if [[ -r /usr/share/OVMF/OVMF_CODE_4M.fd && -r /usr/share/OVMF/OVMF_VARS_4M.fd ]]; then
    cp /usr/share/OVMF/OVMF_VARS_4M.fd "$work/vars.fd"
    boot VETRA_INSTALLED_DISK_BOOT_OK evidence/installed-boot-uefi.log -boot c \
       -drive if=pflash,unit=0,format=raw,readonly=on,file=/usr/share/OVMF/OVMF_CODE_4M.fd \
       -drive "if=pflash,unit=1,format=raw,file=$work/vars.fd"
else
    echo 'Required UEFI VM firmware unavailable' >&2; exit 1
fi
echo 'VETRA_INSTALLER_BOOT_SUITE_OK'
