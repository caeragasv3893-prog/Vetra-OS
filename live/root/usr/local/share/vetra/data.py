"""Operations shared by the desktop and the file manager."""
import json, os, shutil, uuid, zipfile, time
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
    temp.write_text(json.dumps(value,ensure_ascii=False),encoding="utf-8")
    temp.replace(path)

def prefs():
    return read_json(CONFIG,{})

def modify(**values):
    write_json(CONFIG,{**prefs(),**values})

def notify(text):
    p=STATE/"events.json"
    write_json(p,([[datetime.now().strftime("%H:%M"),text]]+read_json(p,[]))[:50])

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
        protect(old)
        old.rename(target)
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
    mime.setUrls([QUrl.fromLocalFile(str(p)) for p in paths])
    if move: mime.setData("application/x-vetra-move",b"1")
    QApplication.clipboard().setMimeData(mime)

def transfer(paths,folder,move=False):
    folder=folder.resolve()
    if not folder.is_relative_to(HOME): raise ValueError("Escolhe uma pasta pessoal de destino.")
    for p in paths:
        if not p.is_absolute() or not p.name: raise ValueError("Caminho inválido.")
        if p.is_dir() and folder.is_relative_to(p.resolve()): raise ValueError("Não podes copiar uma pasta para dentro de si própria.")
        if move and p.parent==folder: continue
        target=unique(folder/p.name)
        if move:
            protect(p)
            p.rename(target)
        elif p.is_symlink(): raise ValueError("Escolhe o ficheiro original.")
        elif p.is_dir(): shutil.copytree(p,target,symlinks=True)
        elif p.is_file(): shutil.copy2(p,target)
        else: raise ValueError("Este item não é um ficheiro normal.")

def paste(folder):
    mime=QApplication.clipboard().mimeData()
    if not mime or not mime.hasUrls(): return
    paths=[Path(u.toLocalFile()) for u in mime.urls() if u.isLocalFile()]
    move=mime.hasFormat("application/x-vetra-move")
    transfer(paths,folder,move)
    if move: QApplication.clipboard().clear()

def recycle(paths):
    for p in paths:
        protect(p)
        dest=TRASH/uuid.uuid4().hex
        dest.mkdir()
        write_json(dest/"source.json",{"path":str(p),"time":time.time()})
        p.rename(dest/"item")
    if paths: notify(f"{len(paths)} item(ns) na Reciclagem")

def recycled():
    out=[]
    for p in TRASH.iterdir():
        record=read_json(p/"source.json",{})
        if "path" in record and os.path.lexists(p/"item"): out.append((record["time"],Path(record["path"]),p))
    return sorted(out,reverse=True)

def restore(p):
    original=Path(read_json(p/"source.json",{})["path"])
    protect(original)
    target=unique(original if original.parent.is_dir() else DESK/original.name)
    (p/"item").rename(target)
    (p/"source.json").unlink()
    p.rmdir()
    notify("Restaurado · "+target.name)

def preserve(path):
    if not path or not path.is_file() or path.is_symlink() or path.stat().st_size>30_000_000: return
    where=HISTORY/uuid.uuid4().hex
    where.mkdir()
    shutil.copy2(path,where/"data")
    write_json(where/"info.json",{"path":str(path),"time":time.time()})

def pack(paths):
    if not paths: return
    target=unique(paths[0].parent/(paths[0].stem+".zip"))
    with zipfile.ZipFile(target,"x",compression=zipfile.ZIP_DEFLATED) as z:
        for p in paths:
            for f in ([p]+list(p.rglob("*")) if p.is_dir() else [p]):
                if not f.is_symlink() and (f.is_dir() or f.is_file()): z.write(f,f.relative_to(p.parent))
    notify(target.name+" criado")
    return target

def unpack(path):
    folder=unique(path.with_suffix(""))
    with zipfile.ZipFile(path) as z:
        items=z.infolist()
        if len(items)>6000 or sum(i.file_size for i in items)>min(512*1024**2,shutil.disk_usage(path.parent).free//2):
            raise ValueError("Arquivo demasiado grande para esta sessão.")
        for item in items:
            if Path(item.filename).is_absolute() or ".." in Path(item.filename).parts:
                raise ValueError("Caminho inválido no ZIP.")
        folder.mkdir()
        z.extractall(folder)
    notify("Extraído · "+folder.name)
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
