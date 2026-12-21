"""Operations shared by the desktop and the file manager."""
import json, os, shutil, uuid, zipfile, time, fcntl
from pathlib import Path
from datetime import datetime
from PyQt6.QtCore import QMimeData, QUrl
from PyQt6.QtWidgets import QApplication,QInputDialog,QMessageBox

HOME=Path.home()
DESK=HOME/"Ambiente de Trabalho"
STATE=HOME/".local/share/vetra"
TRASH=STATE/"reciclagem"
HISTORY=STATE/"historico"
CONFIG=STATE/"desktop.json"
for p in (DESK,STATE,TRASH,HISTORY): p.mkdir(exist_ok=True,parents=True)

def read_json(path,default):
    try: return json.loads(path.read_text(encoding="utf-8"))
    except (ValueError,OSError): return default

def write_json(path,value):
    temp=path.with_name(str(uuid.uuid4())+".tmp")
    # State files may contain private names and device preferences. Avoid a
    # world-readable intermediate or leaving a temporary file after failure.
    try:
        fd=os.open(temp,os.O_WRONLY|os.O_CREAT|os.O_EXCL,0o600)
        with os.fdopen(fd,"w",encoding="utf-8") as out:
            json.dump(value,out,ensure_ascii=False)
        temp.replace(path)
    finally:
        try: temp.unlink()
        except FileNotFoundError: pass

def prefs():
    value=read_json(CONFIG,{})
    return value if isinstance(value,dict) else {}

def modify(**values):
    # A desktop drag and a settings toggle can happen at the same time.
    # Serialize the read/merge/replace rather than lose either preference.
    fd=os.open(CONFIG.with_suffix(".lock"),os.O_CREAT|os.O_WRONLY|os.O_NOFOLLOW,0o600)
    with os.fdopen(fd,"w") as lock:
        fcntl.flock(lock,fcntl.LOCK_EX)
        write_json(CONFIG,{**prefs(),**values})

def notify(text,app="Vetra",body=""):
    from inbox import local
    local().post(app,str(text),str(body))

def unique(path):
    if not os.path.lexists(path): return path
    for i in range(2,10000):
        alt=path.with_name(f"{path.stem} ({i}){path.suffix}")
        if not os.path.lexists(alt): return alt
    raise OSError("Demasiados ficheiros com o mesmo nome.")

def check_name(name):
    name=name.strip()
    if name in ("",".","..") or "/" in name or "\0" in name:
        raise ValueError("Nome inválido.")
    return name

def prompt(owner,folder,kind,old=None):
    text={"folder":"Nova pasta","txt":"Nova nota.txt","rename":old.name if old else ""}
    value,ok=QInputDialog.getText(owner,"Mudar nome" if old else "Criar","Nome",text=text[kind])
    if not ok: return
    target=folder/check_name(value)
    if old==target: return
    if os.path.lexists(target): raise ValueError("O nome já está a ser usado.")
    if old:
        commands().run("rename",[old],name=value)
    elif kind=="folder": target.mkdir()
    else: target.touch(exist_ok=False)
    return target

def protect(p):
    p=Path(p)
    if p.parent.resolve()==HOME.resolve() and p.name in ("Documentos","Imagens","Transferências","Música","Vídeos","Ambiente de Trabalho","Modelos","Público"):
        raise ValueError("Esta pasta faz parte do ambiente de trabalho.")
    if not p.parent.resolve().is_relative_to(HOME) or p==HOME or p in STATE.parents or p in (STATE,TRASH,HISTORY):
        raise ValueError("Escolhe um item da tua pasta pessoal.")

def clipboard(paths,move=False):
    if not paths: return
    mime=QMimeData()
    urls=[QUrl.fromLocalFile(str(p)) for p in paths]
    mime.setUrls(urls)
    mime.setData("x-special/gnome-copied-files",b"\n".join([b"cut" if move else b"copy"]+[bytes(u.toEncoded()) for u in urls]))
    if move:
        mime.setData("application/x-vetra-move",b"1")
        mime.setData("application/x-kde-cutselection",b"1")
    QApplication.clipboard().setMimeData(mime)

def commands():
    global _commands
    if "_commands" not in globals():
        from file_ops import Commands
        _commands=Commands(HOME,TRASH,DESK)
    return _commands

def clip_items():
    mime=QApplication.clipboard().mimeData()
    if not mime:return [],False
    gnome=bytes(mime.data("x-special/gnome-copied-files"))
    if len(gnome)>4*1024*1024:raise ValueError("Seleção demasiado grande.")
    foreign=gnome.splitlines() if gnome else []
    if foreign and foreign[0] not in (b"copy",b"cut"):raise ValueError("Área de transferência inválida.")
    urls=mime.urls() if mime.hasUrls() else [QUrl.fromEncoded(u) for u in foreign[1:] if u]
    if not urls:return [],False
    if not urls or any(not u.isLocalFile() or u.host() not in ("","localhost") for u in urls):
        raise ValueError("Só se podem colar ficheiros locais.")
    paths=[Path(u.toLocalFile()) for u in urls]
    if any(not p.is_absolute() for p in paths):raise ValueError("Caminho inválido na área de transferência.")
    move=bytes(mime.data("application/x-vetra-move"))==b"1" or bytes(mime.data("application/x-kde-cutselection"))==b"1"
    if foreign and foreign[0]==b"cut":
        # A conflicting secondary format must never turn a copy into a move.
        if [QUrl.fromEncoded(u) for u in foreign[1:] if u]!=urls:raise ValueError("Seleção ambígua na área de transferência.")
        move=True
    return paths,move

def transfer(paths,folder,move=False):
    return commands().run("move" if move else "copy",paths,folder)

def paste(folder):
    paths,move=clip_items()
    if not paths:return
    result=transfer(paths,folder,move)
    if move and result and clip_items()==(paths,move):QApplication.clipboard().clear()
    return result

def recycle(paths):
    if not paths:return []
    results=commands().run("trash",paths)
    notify("Item movido para a Reciclagem" if len(results)==1 else f"{len(results)} itens movidos para a Reciclagem",
           "Ficheiros",paths[0].name if len(results)==1 else "")
    return results

def recycled():return commands().recycled()

def restore(p):
    target=commands().restore(p)
    notify("Item restaurado","Ficheiros",target.name)
    return target

def preserve(path):
    if not path or not path.is_file() or path.is_symlink() or path.stat().st_size>30_000_000: return
    where=HISTORY/uuid.uuid4().hex
    where.mkdir()
    shutil.copy2(path,where/"data")
    write_json(where/"info.json",{"path":str(path),"time":time.time()})

def pack(paths):
    if not paths:return
    target,=commands().run("zip",paths)
    notify("Arquivo ZIP criado","Arquivo",target.name)
    return target

def unpack(path, destination=None, selection=None):
    """Extract to a fresh directory; never merge with an existing user folder."""
    import stat
    from pathlib import PurePosixPath
    parent=Path(destination) if destination is not None else path.parent
    folder=unique(parent/(path.stem or "Arquivo"))
    with zipfile.ZipFile(path) as z:
        items=z.infolist()
        if len(items)>6000: raise ValueError("Arquivo demasiado grande para esta sessão.")
        if selection is not None:
            selected=set(selection)
            directories=tuple(n for n in selected if n.endswith("/"))
            items=[i for i in items if i.filename in selected or i.filename.startswith(directories)]
        if not items: raise ValueError("Não há entradas para extrair.")
        if sum(i.file_size for i in items)>min(512*1024**2,shutil.disk_usage(parent).free//2):
            raise ValueError("Arquivo demasiado grande para esta sessão.")
        names=set()
        for item in items:
            member=PurePosixPath(item.filename)
            if not member.parts or member.is_absolute() or ".." in member.parts or "\\" in item.filename:
                raise ValueError("Caminho inválido no ZIP.")
            if member in names: raise ValueError("O ZIP contém nomes repetidos.")
            names.add(member)
            if item.flag_bits & 1 or stat.S_ISLNK(item.external_attr >> 16):
                raise ValueError("Ligações e entradas protegidas não são suportadas.")
        folder.mkdir(mode=0o700)
        try:
            for item in items:
                out=folder.joinpath(*PurePosixPath(item.filename).parts)
                if item.is_dir(): out.mkdir(parents=True,exist_ok=True)
                else:
                    out.parent.mkdir(parents=True,exist_ok=True)
                    with z.open(item) as src,out.open("xb") as dst:
                        shutil.copyfileobj(src,dst,length=1024*1024)
        except Exception:
            # This directory was created above; do not leave partial results.
            shutil.rmtree(folder)
            raise
    try: notify("Arquivo ZIP extraído","Arquivo",folder.name)
    except OSError: pass
    return folder

def safely(owner,fn):
    try: return fn()
    except (ValueError,RuntimeError,KeyError,OSError,zipfile.BadZipFile) as exc:
        QMessageBox.warning(owner,"Vetra",str(exc))

def remember(path,kind):
    path=Path(path)
    if not path.is_file() or path.suffix.lower() not in (".pdf",".txt",".docx",".pptx",".xlsx",".png",".jpg",".mp3",".mp4",".md",".csv",".zip"): return
    recent=STATE/"recent.json"
    old=read_json(recent,[])
    write_json(recent,([[str(path),kind]]+[r for r in old if r[0]!=str(path)])[:12])
