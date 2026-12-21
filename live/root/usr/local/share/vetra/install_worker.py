"""Offline installer for a specially prepared, empty Vetra VM disk. Root component.

No arbitrary command, path, mountpoint, URL or new partition layout is accepted.
Passwords arrive via an anonymous stdin pipe, never in argv, progress or log files.
"""
import contextlib
import fcntl
import json
import os
from pathlib import Path
import re
import stat
import subprocess as sp
import sys
import tempfile
import time

MAGIC = b"VETRA-EMPTY-INSTALL-1\n"
MIN_SIZE = 12 * 1024**3
MEDIA = Path("/run/live/medium/live")
SAFE_NAME = re.compile(r"(sd|vd)[a-z]$")
FIXED_ENV = {"PATH":"/usr/sbin:/usr/bin:/sbin:/bin", "LC_ALL":"C", "DEBIAN_FRONTEND":"noninteractive"}
class Refused(Exception): pass


def run(argv, *, data=None, allowed=(0,)):
    result = sp.run(list(map(str, argv)), input=data, text=True, stdout=sp.PIPE, stderr=sp.PIPE,
                    env=FIXED_ENV, cwd="/", timeout=None)
    if result.returncode not in allowed:
        # Never leak stdin (which can include credentials) or a target account's output.
        raise Refused(f"{Path(argv[0]).name}: operação recusada (código {result.returncode}).")
    return result.stdout.strip()


def live_platform():
    if "boot=live" not in Path("/proc/cmdline").read_text().split() or not (MEDIA/"filesystem.squashfs").is_file():
        raise Refused("O instalador só está disponível a partir da ISO Live do Vetra.")
    platform = run(["systemd-detect-virt", "--vm"], allowed=(0,1))
    if platform not in ("oracle", "kvm", "qemu"):
        raise Refused("Só são suportados discos virtuais dedicados no VirtualBox ou QEMU/KVM.")
    if Path("/sys/firmware/efi").is_dir():
        flags = list(Path("/sys/firmware/efi/efivars").glob("SecureBoot-*"))
        if len(flags) != 1 or flags[0].read_bytes()[4:] != b"\0":
            raise Refused("Desativa o Secure Boot na VM. Esta edição não assina o arranque.")
    return platform


def eligible(d, platform, virtio, holders, block, marker, signatures):
    """Pure conservative decision. Even on a VM, passthrough/USB disks are not eligible."""
    name = str(d.get("kname", "")); model = (d.get("model") or "").strip().upper()
    if (not SAFE_NAME.fullmatch(name) or d.get("type") != "disk" or d.get("ro") not in (False,0)
        or d.get("rm") not in (False,0) or d.get("hotplug") not in (False,0)
        or d.get("tran") in ("usb","iscsi","fc","sas","nvme") or d.get("children")
        or any(d.get("mountpoints") or []) or d.get("fstype") or d.get("pttype")
        or not block or holders or signatures or int(d.get("size",0)) < MIN_SIZE):
        return None
    if not ((platform=="oracle" and model=="VBOX HARDDISK")
            or (platform in ("kvm","qemu") and
                ((virtio and name.startswith("vd")) or model=="QEMU HARDDISK"))):
        return None
    matched = re.fullmatch(re.escape(MAGIC) + rb"([0-9a-f]{32})\n", marker.rstrip(b"\0"))
    if not matched: return None
    serial=matched[1].decode(); dev="/dev/"+name
    return {"device":dev,"bytes":d["size"],"model":model or "VirtIO","id":serial+":"+d["maj:min"],
            "confirm":"INSTALAR "+name.upper()+" "+serial[-6:].upper()}


def signatures(dev):
    return run(["wipefs","--no-act","--noheadings","--output","TYPE",dev])


def disks():
    platform=live_platform()
    objects=json.loads(run(["lsblk","--json","--bytes","-o",
                            "KNAME,TYPE,SIZE,RO,RM,HOTPLUG,TRAN,MODEL,FSTYPE,PTTYPE,MOUNTPOINTS,MAJ:MIN"]))["blockdevices"]
    result=[]
    for d in objects:
        name=d.get("kname","")
        if not SAFE_NAME.fullmatch(name) or d.get("type")!="disk" or d.get("children"): continue
        dev=Path("/dev")/name; sysdev=Path("/sys/class/block")/name
        try:
            if dev.is_symlink() or not stat.S_ISBLK(dev.stat().st_mode): continue
            if (sysdev/"dev").read_text().strip()!=d["maj:min"]: continue
            # This label lives only in a purpose-built blank VM image. No blanket blank disk erasure.
            with dev.open("rb",buffering=0) as f: marker=f.read(512)
            if not marker.startswith(MAGIC): continue
            found=eligible(d,platform,"/virtio" in str(sysdev.resolve()),any((sysdev/"holders").iterdir()),
                     True,marker,signatures(dev))
            if found: result.append(found)
        except (OSError,ValueError,Refused): continue
    return result


def credentials(user, password):
    if (not re.fullmatch(r"[a-z][a-z0-9_-]{0,30}",user) or user in
            {"root","daemon","bin","sys","sync","nobody","_apt","systemd-network"}):
        raise Refused("Nome de utilizador inválido.")
    if (not 8 <= len(password) <= 128 or any(ord(c)<32 or ord(c)==127 for c in password)
        or ":" in password):
        raise Refused("Usa uma palavra-passe de 8 a 128 caracteres, sem dois-pontos ou caracteres de controlo.")


def target(request):
    found=[d for d in disks() if d["device"]==request.get("device") and d["id"]==request.get("id")
           and d["confirm"]==request.get("confirm")]
    if len(found)!=1: raise Refused("O disco mudou ou a confirmação não corresponde. Nenhuma escrita iniciada.")
    return found[0]


def report(stage):
    print(json.dumps({"stage":stage},ensure_ascii=False),flush=True)


def verify_blank_disk(handle, disk, progress=None):
    """Read every byte from the already identity-checked, read-only disk descriptor."""
    size=disk["bytes"]
    serial=disk["id"].partition(":")[0]
    if size<512 or not re.fullmatch(r"[a-f0-9]{32}",serial):
        raise Refused("Não foi possível verificar o tamanho ou a marca do disco.")
    marker=(MAGIC+serial.encode("ascii")+b"\n").ljust(512,b"\0")
    # Starting at zero avoids a recurring 512-byte misalignment. Compare complete
    # native bytes buffers in C; no sparse-file assumptions or metadata shortcuts.
    zero=bytes(4*1024*1024)
    offset=0; next_percent=25
    handle.seek(0)
    while offset<size:
        count=min(len(zero),size-offset)
        chunk=handle.read(count)
        if len(chunk)!=count:
            raise Refused("Leitura incompleta do disco. Não foi modificado.")
        if offset==0:
            clean=chunk[:512]==marker and chunk[512:]==zero[:count-512]
        else:
            clean=chunk==(zero if count==len(zero) else zero[:count])
        if not clean:
            raise Refused("O disco contém dados ou a sua marca mudou. Não foi modificado.")
        offset+=count
        if progress and offset*100>=size*next_percent:
            progress(offset*100//size)
            next_percent=(offset*100//size//25+1)*25


def install(request):
    user=request.get("username",""); password=request.get("password","")
    credentials(user,password)
    if user!="vetra" and any(run(["getent", db, user],allowed=(0,2)) for db in ("passwd","group")):
        raise Refused("Esse nome já pertence a uma conta ou grupo.")
    if not Path("/usr/local/sbin/vetra-enable-login").is_file(): raise Refused("A configuração de sessão não está disponível nesta ISO.")
    d=target(request); dev=d["device"]
    lockdir=Path("/run/vetra-installer")
    lockdir.mkdir(mode=0o700,exist_ok=True)
    st=lockdir.lstat()
    if not stat.S_ISDIR(st.st_mode) or st.st_uid or st.st_mode & 0o077: raise Refused("Não foi possível bloquear o instalador.")
    with (lockdir/"active").open("a") as guard, open(dev,"rb",buffering=0) as handle:
        fcntl.flock(guard,fcntl.LOCK_EX|fcntl.LOCK_NB)
        d=target(request)
        fdstat=os.fstat(handle.fileno())
        if f"{os.major(fdstat.st_rdev)}:{os.minor(fdstat.st_rdev)}"!=d["id"].split(":",1)[1]:
            raise Refused("O identificador do disco mudou.")
        for f in ("filesystem.squashfs","vmlinuz","initrd.img"):
            if not (MEDIA/f).is_file(): raise Refused("A ISO está incompleta.")
        # root and installer tools are all supplied by the immutable live image.
        import shutil
        for name in ("sfdisk","udevadm","mkfs.fat","mkfs.ext4","unsquashfs","grub-install","update-grub","chroot","mount","umount"):
            if shutil.which(name,path=FIXED_ENV["PATH"]) is None: raise Refused("A ISO não inclui "+name+".")
        report("A verificar que todo o disco está vazio")
        verify_blank_disk(handle,d,lambda percent:print(json.dumps({"scan_percent":percent}),flush=True))
        target(request)
        report("A preparar o disco virtual")
        run(["sfdisk","--lock=yes","--wipe","never","--wipe-partitions","never",dev],
            data="label: gpt\nsize=2MiB,type=21686148-6449-6E6F-744E-656564454649\nsize=512MiB,type=U\ntype=L\n")
        run(["udevadm","settle","--timeout=30"])
        esp,root=dev+"2",dev+"3"
        for part in (esp,root):
            if (not Path(part).is_block_device() or run(["lsblk","-dn","-o","PKNAME",part])!=Path(dev).name
                or run(["findmnt","-no","TARGET","--source",part],allowed=(0,1))):
                raise Refused("A tabela de partições não pôde ser confirmada. Instalação interrompida.")
        run(["mkfs.fat","-F","32","-n","VETRA_EFI",esp])
        run(["mkfs.ext4","-q","-m","1","-L","VETRA_OS",root])
        with contextlib.ExitStack() as mounts:
            top=Path(tempfile.mkdtemp(prefix="vetra-install-",dir="/run"))
            # Never recursively delete a mountpoint when a cleanup command failed.
            mounts.callback(top.rmdir)
            def mount(args,p):
                p.mkdir(parents=True,exist_ok=True)
                run(["mount",*args,p])
                mounts.callback(run,["umount","-R",p])
            mount([root],top)
            report("A copiar o sistema da ISO")
            run(["unsquashfs","-no-progress","-processors","2","-f","-d",top,MEDIA/"filesystem.squashfs"])
            (top/"boot").mkdir(exist_ok=True)
            version=os.uname().release
            for src,dst in (("vmlinuz","vmlinuz-"),("initrd.img","initrd.img-"),("config","config-"),("System.map","System.map-")):
                if (MEDIA/src).is_file(): shutil.copyfile(MEDIA/src,top/"boot"/(dst+version))
            mount([esp],top/"boot/efi")
            a=run(["blkid","-s","UUID","-o","value",root]); b=run(["blkid","-s","UUID","-o","value",esp])
            if not a or not b: raise Refused("Não foi possível ler os identificadores das partições.")
            (top/"etc/fstab").write_text(f"UUID={a} / ext4 defaults 0 1\nUUID={b} /boot/efi vfat umask=0077 0 2\n")
            def ch(*args, data=None): return run(["chroot",top,*args],data=data)
            report("A configurar a conta e a sessão")
            if user!="vetra":
                # Never reuse system users; check the target too, before renaming its live account.
                ch("usermod","-l",user,"-d","/home/"+user,"-m","vetra")
                ch("groupmod","-n",user,"vetra")
            ch("chpasswd",data=user+":"+password+"\n")
            (top/"usr/share/applications/vetra-install.desktop").unlink(missing_ok=True)
            ch("passwd","-l","root")
            # os-release may be a symlink: replace /etc/os-release atomically inside
            # the target rather than following an absolute symlink into the live OS.
            release=(Path("/etc/os-release").read_text(encoding="utf-8").splitlines())
            for i,line in enumerate(release):
                if line.startswith('PRETTY_NAME="') and line.endswith(' Live"'):
                    release[i]=line[:-6]+'"'
            tmp=top/"etc/.vetra-os-release"
            with tmp.open("x",encoding="utf-8") as f:f.write("\n".join(release)+"\n")
            tmp.replace(top/"etc/os-release")
            (top/"etc/vetra-installed").write_text("VETRA_INSTALLED_1\n")
            for folder in ("dev","proc","sys"):
                mount(["--rbind","/"+folder],top/folder)
                run(["mount","--make-rslave",top/folder])
            ch("/usr/local/sbin/vetra-enable-login",user)
            if (top/"etc/sudoers.d/90-vetra-live").exists(): raise Refused("A política de privilégios Live não foi removida.")
            report("A instalar o arranque BIOS e UEFI")
            ch("grub-install","--target=i386-pc","--recheck",dev)
            ch("grub-install","--target=x86_64-efi","--efi-directory=/boot/efi","--bootloader-id=Vetra","--removable","--no-nvram")
            ch("update-grub")
            if (not (top/"boot/efi/EFI/BOOT/BOOTX64.EFI").is_file()
                or not (top/"boot/grub/grub.cfg").is_file()): raise Refused("A verificação do arranque falhou.")
            os.sync()
        report("Instalação concluída")


def main():
    if os.getuid()!=0 or os.geteuid()!=0: raise Refused("Esta operação requer o serviço de instalação da sessão Live.")
    if sys.argv[1:]==["list"]:
        print(json.dumps(disks()));return
    if sys.argv[1:]==["apply"]:
        line=sys.stdin.buffer.readline(4097)
        if len(line)>4096: raise Refused("Pedido demasiado longo.")
        request=json.loads(line)
        if not isinstance(request,dict): raise Refused("Pedido inválido.")
        install(request);return
    raise Refused("Comando desconhecido.")


if __name__=="__main__":
    try: main()
    except Exception as exc:
        # Reraise explicitly user-facing validation only. Never include command input or credentials.
        message=str(exc) if isinstance(exc,Refused) else "A verificação ou instalação falhou. Não desligues o computador até o instalador terminar."
        print(json.dumps({"error":message},ensure_ascii=False),flush=True)
        sys.exit(1)
