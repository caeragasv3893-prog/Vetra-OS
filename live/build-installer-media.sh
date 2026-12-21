#!/bin/bash
# Called only by the ISO assembler. Create a NEW sparse file in a private temp dir, never a device.
set -euo pipefail
out=${1:?output directory}
[[ -d $out && ! -e $out/Vetra-Instalar.vdi ]] || { echo "Target image already exists or directory is missing" >&2; exit 1; }
scratch=$(mktemp -d)
trap 'rm -rf -- "$scratch"' EXIT
disk=$scratch/fresh.raw
truncate --size 16G "$disk"
python3 - "$disk" <<'PY'
import os,secrets,stat,sys
fd=os.open(sys.argv[1],os.O_RDWR|os.O_NOFOLLOW)
with os.fdopen(fd,"r+b",buffering=0) as f:
    assert stat.S_ISREG(os.fstat(f.fileno()).st_mode)
    f.write(b"VETRA-EMPTY-INSTALL-1\n"+secrets.token_hex(16).encode()+b"\n")
PY
qemu-img convert -f raw -O vdi "$disk" "$out/Vetra-Instalar.vdi"
(cd "$out" && sha256sum Vetra-Instalar.vdi > Vetra-Instalar.vdi.sha256)
