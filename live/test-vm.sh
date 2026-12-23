#!/bin/bash
set -euo pipefail
mkdir -p evidence
accel=(-accel tcg,thread=multi -cpu max)
if [[ -c /dev/kvm && -n "${GITHUB_ACTIONS:-}" ]]; then
    sudo chgrp "$(id -gn)" /dev/kvm
    sudo chmod g+rw /dev/kvm
    accel=(-accel kvm -cpu host)
fi
cp out/Vetra-Data.vdi test-data.vdi
qemu-system-x86_64 "${accel[@]}" -smbios type=1,product=VetraCI -m 4096 -smp 2 -vga std -display none -nic none \
    -serial file:evidence/serial.log -monitor unix:monitor.sock,server,nowait \
    -drive file=test-data.vdi,format=vdi,if=virtio -boot d -cdrom out/*.iso -no-reboot &
pid=$!
trap 'kill "$pid" 2>/dev/null || true' EXIT
for n in $(seq 1 40); do
    sleep 5
    kill -0 "$pid"
    if grep -qE 'VETRA_DESKTOP_READY|VETRA_VM_FAILED|Traceback' evidence/serial.log; then
        sleep 4
        break
    fi
done
python3 - <<'PY'
import socket,time
s=socket.socket(socket.AF_UNIX)
s.connect("monitor.sock")
s.recv(2048)
for name,key in [('desktop',''), ('start','ctrl-esc'), ('files','ret')]:
    if key:
        s.sendall(f"sendkey {key}\n".encode())
        time.sleep(6 if name=="files" else 3)
    s.sendall(f"screendump {name}.ppm\n".encode())
    time.sleep(1)
from pathlib import Path
for _ in range(60):
    log=Path("evidence/serial.log").read_bytes()
    if b"VETRA_QUICK" in log or b"Traceback" in log or b"VETRA_VM_FAILED" in log: break
    time.sleep(.25)
s.sendall(b"screendump quick.ppm\n")
time.sleep(1)
pending={"drag","settings","personal","calendar","music","modes"}
deadline=time.monotonic()+80
while pending and time.monotonic()<deadline:
    log=Path("evidence/serial.log").read_bytes()
    if any(v in log for v in [b"Traceback",b"VETRA_VM_FAILED",b"VETRA_SUITE_OK"]): break
    for name in list(pending):
        if ("VETRA_CAPTURE "+name).encode() in log:
            s.sendall(f"screendump {name}.ppm\n".encode())
            pending.remove(name)
            time.sleep(.6)
    time.sleep(.2)
PY
for pic in drag settings personal calendar music modes; do
    if [[ -s "$pic.ppm" ]]; then convert "$pic.ppm" -quality 95 "evidence/$pic.jpg"; fi
done
for n in $(seq 1 95); do
    grep -qE 'VETRA_SUITE_OK|VETRA_VM_FAILED|Traceback' evidence/serial.log && break
    sleep 2
done
if grep -q VETRA_SUITE_OK evidence/serial.log; then
    python3 - <<'LIGHT'
import socket,time
with socket.socket(socket.AF_UNIX) as s:
    s.connect("monitor.sock")
    s.recv(2048)
    s.sendall(b"screendump light.ppm\n")
    time.sleep(1)
LIGHT
    convert light.ppm -quality 95 evidence/light.jpg
fi
kill "$pid" 2>/dev/null || true
wait "$pid" || true
trap - EXIT
for pic in desktop start quick files; do
    convert "$pic.ppm" -quality 95 "evidence/$pic.jpg"
    echo "VETRA_VIEW_$pic"
    base64 -w 512 "evidence/$pic.jpg"
    echo "VETRA_END_$pic"
done
tail -100 evidence/serial.log
grep -q VETRA_SUITE_OK evidence/serial.log
grep -q VETRA_NOTIFICATION_PANEL_OK evidence/serial.log
grep -q VETRA_EXPLORER_OK evidence/serial.log
grep -q VETRA_MUSIC_SEARCH_GUEST_OK evidence/serial.log
grep -q VETRA_FILES_READY evidence/serial.log
grep -q VETRA_DESKTOP_READY evidence/serial.log
qemu-img convert -f vdi -O raw test-data.vdi test-data.raw
debugfs -R 'cat /home/Documentos/ci-check.txt' test-data.raw 2>/dev/null | grep -q '^VETRA_PERSIST_OK$'
echo VETRA_PERSIST_OK
