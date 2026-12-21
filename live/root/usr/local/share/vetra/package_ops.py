"""Read Debian state and prepare conservative package operations. No shell interpolation."""
import fcntl, gzip, hashlib, json, os, re, subprocess as sp, sys
from pathlib import Path

APT="/usr/bin/apt-get"
ADMIN="/usr/local/bin/vetra-packages-admin"
STATE=Path("/var/lib/vetra-store")
SNAP=Path(__file__).with_name("debian-apps.json.gz")
NAME=re.compile(r"[a-z0-9][a-z0-9+.\-]*[a-z0-9]\Z")
ENV={"PATH":"/usr/sbin:/usr/bin:/sbin:/bin","LC_ALL":"C","DEBIAN_FRONTEND":"noninteractive",
     "HOME":"/root" if os.geteuid()==0 else str(Path.home())}
COMMON=["-o","Acquire::AllowInsecureRepositories=false","-o","APT::Get::Purge=false","-o","APT::Get::AllowUnauthenticated=false",
        "-o","APT::Get::allow-Downgrades=false","-o","Dpkg::Use-Pty=0","-o","DPkg::Lock::Timeout=15",
        "-o","Dpkg::Options::=--force-confold","--no-install-recommends"]
def output(args):
    p=sp.run(args,env=ENV,stdin=sp.DEVNULL,stdout=sp.PIPE,stderr=sp.PIPE,text=True,errors="replace")
    if p.returncode: raise RuntimeError((p.stderr or p.stdout or "Comando sem êxito.").strip()[-3500:])
    return p.stdout

def is_live():
    try: return "boot=live" in Path("/proc/cmdline").read_text().split() or Path("/run/live/medium").is_mount()
    except OSError: return False
def target():
    try: return any(l.strip() in ('ID=vetra','ID="vetra"') for l in Path("/etc/os-release").read_text().splitlines())
    except OSError: return False
def indexes():
    return any(p.is_file() for p in Path("/var/lib/apt/lists").glob("*_Packages*"))
def catalog_apps():
    source=STATE/"debian-apps.json.gz"
    if not source.is_file(): source=SNAP
    try:
        with gzip.open(source,"rt",encoding="utf-8") as f: rows=json.load(f)["apps"]
    except (OSError,ValueError,KeyError):
        rows=[]
    return rows,source

def installed():
    rows=output(["/usr/bin/dpkg-query","-W","-f=${Package}\t${db:Status-Status}\t${Version}\n"])
    return {f[0]:f[2] for line in rows.splitlines() if len(f:=line.split("\t"))==3 and f[1]=="installed"}
def catalog():
    rows,source=catalog_apps()
    return {"apps":rows,"installed":installed(),"live":is_live(),"lists":indexes(),
            "managed":[p.name for p in (STATE/"managed").glob("*") if p.is_file()],
            "source":source.name,"refreshed":source.stat().st_mtime if source.exists() else None}

def operation_args(action,pkg):
    if action in ("install","remove"):
        if not NAME.fullmatch(pkg): raise ValueError("Nome de pacote inválido.")
        return (["--no-remove"] if action=="install" else [])+[action,"--",pkg]
    if pkg: raise ValueError("Argumento inesperado.")
    if action=="upgrade": return ["--no-remove","upgrade"]
    if action=="repair": return ["--no-remove","-f","install"]
    raise ValueError("Operação desconhecida.")

def plan(action,pkg=""):
    args=operation_args(action,pkg)
    if not indexes(): raise RuntimeError("Ainda não há listas APT. Usa «Sincronizar» e tenta novamente.")
    if action=="install":
        if not any(row[0]==pkg for row in catalog_apps()[0]):
            raise RuntimeError("Esta aplicação já não consta do catálogo. Sincroniza os índices.")
        # apt-get can interpret a missing name as a pattern in some releases.
        # Verify the exact package identity before even simulating the install.
        record=output(["/usr/bin/apt-cache","--no-all-versions","show","--",pkg])
        if "Package: "+pkg not in record.splitlines(): raise ValueError("Não existe um candidato exato para esta aplicação.")
    if action=="remove" and not (STATE/"managed"/pkg).is_file():
        raise RuntimeError("Por segurança, só removemos aplicações originalmente instaladas por esta loja.")
    raw=output([APT,"-s",*COMMON,*args])
    rows=[line for line in raw.splitlines() if line.startswith(("Inst ","Remv ","Conf ","Purg "))]
    removed=[line.split()[1] for line in rows if line.startswith(("Remv ","Purg "))]
    if removed and (action!="remove" or removed!=[pkg]):
        raise RuntimeError("Bloqueado: o APT propõe remover dependências ou outros pacotes.")
    if action=="remove" and any(l.startswith("Inst ") for l in rows):
        raise RuntimeError("A remoção também instalaria pacotes. Revê-a no administrador Debian.")
    evidence="\n".join([action,pkg]+rows)
    return {"changes":rows,"summary":raw.strip(),"seal":hashlib.sha256(evidence.encode()).hexdigest()}

def check():
    a=sp.run(["/usr/bin/dpkg","--audit"],env=ENV,capture_output=True,text=True)
    b=sp.run([APT,"-s","check"],env=ENV,capture_output=True,text=True)
    audit=(a.stdout+a.stderr).strip();apt=(b.stdout+b.stderr).strip()
    ap=apt.casefold();dp=audit.casefold()
    limits=("permission denied","unable to read","could not open","no such file or directory","operation not permitted")
    dp_blocked=any(x in dp for x in limits);apt_blocked=any(x in ap for x in limits);blocked=dp_blocked or apt_blocked
    dp_issue=not a.returncode and bool(a.stdout.strip()) and not dp_blocked
    apt_issue=not apt_blocked and any(word in ap for word in ("unmet dependencies","broken packages","dependency problems","but it is not installed"))
    # apt-get -s deliberately never takes privileged locks. A successful dry run
    # cannot certify the entire system; inaccessible files make that especially important.
    state="issues" if dp_issue or apt_issue else "partial"
    return {"state":state,"limited":True,"restricted":blocked or bool(a.stderr or b.stderr or a.returncode or b.returncode),
            "audit":audit or "Nenhum problema indicado pelo dpkg.",
            "apt":apt,"live":is_live()}

def journal():
    logs=[]
    for path in [Path("/var/log/apt/history.log"),Path("/var/log/apt/term.log")]:
        try:
            with path.open("rb") as f:
                f.seek(0,2); f.seek(max(0,f.tell()-12000)); logs.append(path.name+"\n"+f.read().decode(errors="replace").strip())
        except OSError: continue
    return {"text":"\n\n".join(logs) or "Ainda não há registos APT disponíveis."}

def apply(action,pkg,digest):
    if not target() or os.geteuid()!=0: raise RuntimeError("Aplicação de pacotes apenas no Vetra, por um administrador autorizado.")
    STATE.mkdir(parents=True,exist_ok=True)
    with (STATE/"transaction.lock").open("a") as lock:
        try:fcntl.flock(lock,fcntl.LOCK_EX|fcntl.LOCK_NB)
        except BlockingIOError:raise RuntimeError("Outra operação Vetra já está em curso.")
        return apply_locked(action,pkg,digest)

def apply_locked(action,pkg,digest):
    if action=="sync":
        if pkg or digest: raise ValueError("Argumentos inesperados.")
        rc=sp.call([APT,*COMMON,"--error-on=any","update"],env=ENV,stdin=sp.DEVNULL)
        if rc: return rc
        rc=sp.call(["/usr/bin/python3","-I","/usr/local/share/vetra/vetra_catalog.py",str(STATE/"debian-apps.json.gz")],env=ENV,stdin=sp.DEVNULL)
        return rc
    current=plan(action,pkg)
    if not current["changes"] or current["seal"]!=digest: raise RuntimeError("O plano mudou ou já foi aplicado. Volta a verificar antes de confirmar.")
    before=installed()
    STATE.mkdir(parents=True,exist_ok=True)
    path=STATE/"before-last.tsv"
    temp=path.with_suffix(".tmp")
    with temp.open("w",encoding="utf-8") as f:
        for k,v in sorted(before.items()): f.write(k+"\t"+v+"\n")
    temp.replace(path)
    rc=sp.call([APT,"-y",*COMMON,*operation_args(action,pkg)],env=ENV,stdin=sp.DEVNULL)
    if rc: return rc
    mark=STATE/"managed"/pkg
    if action=="install" and pkg not in before and pkg in installed():
        mark.parent.mkdir(parents=True,exist_ok=True); mark.write_text("installed\n")
    if action=="remove": mark.unlink(missing_ok=True)
    return 0

def main(argv):
    if not argv: raise ValueError("Falta o comando.")
    if argv[0]=="admin" and len(argv)==4:
        return apply(*argv[1:])
    cmd=argv[0]
    if cmd=="catalog" and len(argv)==1: result=catalog()
    elif cmd=="plan" and len(argv)==3: result=plan(*argv[1:])
    elif cmd=="check" and len(argv)==1: result=check()
    elif cmd=="journal" and len(argv)==1: result=journal()
    else: raise ValueError("Comando inválido.")
    print(json.dumps(result,ensure_ascii=False))
    return 0
if __name__=="__main__":
    try: sys.exit(main(sys.argv[1:]))
    except (RuntimeError,OSError,ValueError) as err:
        print(str(err),file=sys.stderr); sys.exit(1)
