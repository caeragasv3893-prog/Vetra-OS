"""Non-overwriting native file operations for Vetra. No shell/elevation/permanent delete."""
import ctypes
import errno
import json
import math
import os
import shutil
import stat
import tempfile
import threading
import time
import uuid
import zipfile
from collections import deque
from dataclasses import dataclass
from pathlib import Path

_SYSTEM = {"Documentos","Imagens","Transferências","Música","Vídeos","Ambiente de Trabalho","Modelos","Público"}
_AT_FDCWD=-100
def _rename(src,dst):
    """Linux atomic RENAME_NOREPLACE, including directory and dangling-symlink collisions."""
    fn=getattr(ctypes.CDLL(None,use_errno=True),"renameat2",None)
    if fn is None: raise OSError("O sistema não permite mover sem substituir; nada foi alterado.")
    if fn(_AT_FDCWD,os.fsencode(src),_AT_FDCWD,os.fsencode(dst),1):
        err=ctypes.get_errno()
        if err==errno.EXDEV:raise OSError(err,"Não é possível mover entre estes volumes. Usa Copiar; o original foi mantido.")
        raise OSError(err,os.strerror(err),str(dst))

def name_ok(name):
    if not isinstance(name,str) or not name.strip() or name in (".","..") or "/" in name or any(ord(c)<32 or ord(c)==127 for c in name):
        raise ValueError("Escolhe um nome válido, sem barras nem caracteres de controlo.")
    return name

def _entry(path):
    p=Path(path)
    if not p.is_absolute() or not p.name or p.name in (".",".."):raise ValueError("Caminho inválido.")
    # Resolve the CONTAINING directory only. Never dereference the selected link itself.
    return p.parent.resolve(strict=True)/p.name

def _names(path, directory=False):
    yield path
    ext="" if directory else path.suffix
    stem=path.name[:-len(ext)] if ext else path.name
    for i in range(2,10001):yield path.with_name(f"{stem} ({i}){ext}")
    raise OSError("Demasiados itens com o mesmo nome.")

def _move_free(src,target):
    isdir=stat.S_ISDIR(src.lstat().st_mode)
    for candidate in _names(target,isdir):
        try:_rename(src,candidate);return candidate
        except FileExistsError:continue

def _copy_file(src,dst,fd=None):
    # Reject non-regular input before reading (in particular, a named pipe cannot block us).
    with os.fdopen(os.open(src,os.O_RDONLY|os.O_NOFOLLOW|os.O_NONBLOCK,dir_fd=fd),"rb") as source:
        st=os.fstat(source.fileno())
        if not stat.S_ISREG(st.st_mode):raise ValueError("Só se copiam ficheiros normais, pastas e ligações simbólicas.")
        with open(dst,"xb") as target:
            shutil.copyfileobj(source,target,1024*1024)
            os.fchmod(target.fileno(),stat.S_IMODE(st.st_mode)&0o777)
        os.utime(dst,ns=(st.st_atime_ns,st.st_mtime_ns))
    return dst

def _copy_dir(src,dst,parent_fd=None):
    # Open each actual directory without following substituted links while walking.
    fd=os.open(src,os.O_RDONLY|os.O_DIRECTORY|os.O_CLOEXEC|os.O_NOFOLLOW,dir_fd=parent_fd)
    try:
        st=os.fstat(fd);dst.mkdir(mode=0o700)
        for child in os.listdir(fd):
            mode=os.stat(child,dir_fd=fd,follow_symlinks=False).st_mode;out=dst/child
            if stat.S_ISLNK(mode):out.symlink_to(os.readlink(child,dir_fd=fd))
            elif stat.S_ISDIR(mode):_copy_dir(child,out,fd)
            elif stat.S_ISREG(mode):_copy_file(child,out,fd)
            else:raise ValueError("Não se copiam itens especiais como canais ou dispositivos.")
        dst.chmod(stat.S_IMODE(st.st_mode)&0o777)
        os.utime(dst,ns=(st.st_atime_ns,st.st_mtime_ns))
    finally:os.close(fd)

def _copy(src,target):
    with tempfile.TemporaryDirectory(prefix=".vetra-copia-",dir=target.parent) as temp:
        staged=Path(temp)/"item"; mode=src.lstat().st_mode
        if stat.S_ISLNK(mode):staged.symlink_to(os.readlink(src))
        elif stat.S_ISREG(mode):_copy_file(src,staged)
        elif stat.S_ISDIR(mode):
            _copy_dir(src,staged)
        else:raise ValueError("Este item não é um ficheiro normal.")
        return _move_free(staged,target)

def identity(path):
    st=path.lstat()
    # Two writes can share a ctime tick on the live filesystem.
    return (st.st_dev,st.st_ino,st.st_ctime_ns,stat.S_IFMT(st.st_mode),
            st.st_size,st.st_mtime_ns)

@dataclass(frozen=True)
class Entry:
    kind:str
    old:Path
    new:Path
    ident:tuple
    prior:tuple=()

class Commands:
    def __init__(self,home,trash,desktop):
        self.home=Path(home).resolve(strict=True);self.trash=Path(trash);self.desktop=Path(desktop)
        self.state=self.trash.parent;self.steps=deque(maxlen=32);self._lock=threading.RLock()
    def _personal(self,p):
        if not p.is_relative_to(self.home) or p==self.home or p.is_relative_to(self.state) or p in self.state.parents:
            raise ValueError("Escolhe um item da tua pasta pessoal, fora dos dados internos do Vetra.")
        if p.parent==self.home and p.name in _SYSTEM:raise ValueError("Esta pasta faz parte do ambiente de trabalho.")
    def _folder(self,p):
        p=Path(p).resolve(strict=True)
        if not p.is_dir() or not p.is_relative_to(self.home) or p.is_relative_to(self.state):
            raise ValueError("Escolhe uma pasta pessoal de destino.")
        return p
    def _sources(self,paths,action,dest=None):
        items=list(dict.fromkeys(_entry(path) for path in paths))
        if not items:raise ValueError("Seleciona pelo menos um item.")
        if len(items)>4096:raise ValueError("Seleciona menos itens de cada vez.")
        dirs=set()
        for p in items:
            info=p.lstat()
            if stat.S_ISDIR(info.st_mode):
                dirs.add(p)
                if dest and dest.is_relative_to(p):raise ValueError("Uma pasta não pode ser colocada dentro de si própria.")
                if self.state.is_relative_to(p) and action in ("copy","duplicate"):
                    raise ValueError("Escolhe pastas individuais, não a pasta pessoal completa nem os dados internos do Vetra.")
            if action in ("move","trash","rename"):self._personal(p)
            if action=="duplicate":self._folder(p.parent)
        if any(any(a in dirs for a in p.parents) for p in items):
            raise ValueError("Seleciona a pasta ou os seus itens, não ambos ao mesmo tempo.")
        return items
    def _trash_root(self):
        if self.trash.resolve()!=self.trash or not self.trash.is_relative_to(self.home):
            raise ValueError("A Reciclagem não está disponível nesta pasta pessoal.")
        self.trash.mkdir(parents=True,mode=0o700,exist_ok=True)
        st=self.trash.lstat()
        if not stat.S_ISDIR(st.st_mode) or st.st_uid!=os.getuid():raise ValueError("Reciclagem inválida.")
        if stat.S_IMODE(st.st_mode)!=0o700:self.trash.chmod(0o700)
    def _recycle(self,p):
        self._personal(p); self._trash_root()
        record=self.trash/uuid.uuid4().hex;record.mkdir(mode=0o700);meta=record/"source.json"
        try:
            fd=os.open(meta,os.O_WRONLY|os.O_CREAT|os.O_EXCL,0o600)
            with os.fdopen(fd,"w",encoding="utf-8") as file:
                json.dump({"path":str(p),"time":time.time()},file)
            _rename(p,record/"item")
        except BaseException:
            meta.unlink(missing_ok=True);record.rmdir();raise
        return record
    def _record(self,folder):
        f=Path(folder)
        if f.parent!=self.trash or len(f.name)!=32 or any(c not in "0123456789abcdef" for c in f.name):
            raise ValueError("Registo da Reciclagem inválido.")
        st=f.lstat()
        if not stat.S_ISDIR(st.st_mode) or st.st_uid!=os.getuid():raise ValueError("Registo da Reciclagem inválido.")
        with os.fdopen(os.open(f/"source.json",os.O_RDONLY|os.O_NOFOLLOW|os.O_NONBLOCK),"rb") as io:
            st=os.fstat(io.fileno())
            if not stat.S_ISREG(st.st_mode) or st.st_size>65536:raise ValueError("Registo da Reciclagem inválido.")
            d=json.loads(io.read(65537));ori=Path(d["path"]);when=float(d["time"])
            if not math.isfinite(when) or when<0 or when>253402300799:raise ValueError("Data inválida.")
        if not ori.is_absolute() or ".." in ori.parts or not ori.name:raise ValueError("Caminho de restauro inválido.")
        self._personal(ori)
        if not os.path.lexists(f/"item"):raise ValueError("Item indisponível.")
        return when,ori,f
    def recycled(self):
        self._trash_root();out=[]
        for f in self.trash.iterdir():
            try:out.append(self._record(f))
            except (OSError,ValueError,TypeError,KeyError,OverflowError):continue
        return sorted(out,reverse=True)
    def restore(self,record):
        self._trash_root();_,old,r=self._record(record)
        try:
            parent=self._folder(old.parent)
            if parent!=old.parent:raise ValueError("A localização original foi substituída por uma ligação.")
        except FileNotFoundError:parent=self._folder(self.desktop)
        out=_move_free(r/"item",parent/old.name)
        # The file is already safe. Unexpected leftover metadata must never remove another item.
        try:(r/"source.json").unlink();r.rmdir()
        except OSError:pass
        return out
    def _pack(self,paths):
        items=self._sources(paths,"copy");dest=self._folder(items[0].parent)
        candidate=dest/(items[0].stem+".zip")
        with tempfile.TemporaryDirectory(prefix=".vetra-zip-",dir=dest) as stage:
            document=Path(stage)/"item"; roots=set();count=0
            with zipfile.ZipFile(document,"x",compression=zipfile.ZIP_DEFLATED) as z:
                def store(src,relative,fd=None):
                    nonlocal count
                    count+=1
                    if count>6000:raise ValueError("A seleção ultrapassa o limite de 6000 entradas.")
                    st=os.stat(src,dir_fd=fd,follow_symlinks=False);mode=st.st_mode
                    if stat.S_ISLNK(mode):raise ValueError("A seleção contém uma ligação simbólica. Seleciona o original para o comprimir.")
                    if not (stat.S_ISDIR(mode) or stat.S_ISREG(mode)):raise ValueError("Um ZIP só pode conter ficheiros normais e pastas.")
                    isdir=stat.S_ISDIR(mode)
                    info=zipfile.ZipInfo(relative+("/" if isdir else ""))
                    # Retain ordinary timestamps when representable by ZIP.
                    clock=time.localtime(st.st_mtime)[:6]
                    if 1980<=clock[0]<=2107:info.date_time=clock
                    info.external_attr=(mode&0xffff)<<16|(0x10 if isdir else 0)
                    if isdir:
                        childfd=os.open(src,os.O_RDONLY|os.O_DIRECTORY|os.O_NOFOLLOW,dir_fd=fd)
                        try:
                            z.writestr(info,b"")
                            for name in sorted(os.listdir(childfd)):store(name,relative+"/"+name,childfd)
                        finally:os.close(childfd)
                    else:
                        info.compress_type=zipfile.ZIP_DEFLATED
                        with os.fdopen(os.open(src,os.O_RDONLY|os.O_NOFOLLOW|os.O_NONBLOCK,dir_fd=fd),"rb") as stream:
                            if not stat.S_ISREG(os.fstat(stream.fileno()).st_mode):raise ValueError("O ficheiro mudou durante a leitura.")
                            with z.open(info,"w",force_zip64=st.st_size>=2**31) as out:shutil.copyfileobj(stream,out,1024*1024)
                for x in items:
                    for alt in _names(Path(x.name),stat.S_ISDIR(x.lstat().st_mode)):
                        if alt.name not in roots:break
                    roots.add(alt.name);store(x,alt.name)
            out=_move_free(document,candidate)
        self.steps.append([Entry("zip",out,out,identity(out))])
        return [out]
    def run(self,action,paths=(),folder=None,name=None):
        with self._lock:return self._run(action,paths,folder,name)
    def _run(self,action,paths,folder,name):
        if action=="undo":return self.undo()
        if action=="zip":return self._pack(paths)
        if action not in ("new","copy","move","duplicate","trash","rename"):raise ValueError("Ação desconhecida.")
        records=[];out=[]
        dest=self._folder(folder) if action in ("new","copy","move") else None
        try:
            if action=="new":
                dst=dest/name_ok(name);dst.mkdir();records.append(Entry("new",dst,dst,identity(dst)));return [dst]
            items=self._sources(paths,action,dest)
            if action=="rename" and len(items)!=1:raise ValueError("Seleciona um único item para mudar o nome.")
            for p in items:
                kind=action;prior=identity(p)
                if kind=="trash":
                    dst=self._recycle(p); ident=identity(dst/"item")
                else:
                    if kind=="rename":
                        dst=p.with_name(name_ok(name))
                        if dst==p:continue
                        _rename(p,dst)
                    elif kind=="move":
                        if p.parent==dest:continue
                        dst=_move_free(p,dest/p.name)
                    else:dst=_copy(p,(p.parent if kind=="duplicate" else dest)/p.name)
                    ident=identity(dst)
                records.append(Entry(kind,p,dst,ident,prior));out.append(dst)
            return out
        except Exception as exc:
            if records:raise ValueError(f"{len(records)} item(ns) concluído(s); restantes não alterados. {exc}") from exc
            raise
        finally:
            if records:self.steps.append(records)
    def undo_label(self):
        try:last=self.steps[-1][-1].kind
        except IndexError:return ""
        return {"zip":"criação de ZIP","copy":"cópia","duplicate":"duplicação","move":"movimento","rename":"mudança de nome","trash":"envio para a Reciclagem","new":"criação de pasta"}[last]
    def undo(self):
        with self._lock:
            if not self.steps:return []
            group=self.steps[-1];out=[]
            # Work backwards; retain the not-yet-reversed suffix on partial failure.
            while group:
                e=group[-1];item=e.new/"item" if e.kind=="trash" else e.new
                if identity(item)!=e.ident:raise ValueError("O item mudou após a operação. Nada será substituído.")
                if e.kind=="trash":out.append(self.restore(e.new))
                elif e.kind in ("copy","duplicate","new","zip"):out.append(self._recycle(item))
                else:
                    if self._folder(e.old.parent)!=e.old.parent:raise ValueError("A pasta de origem foi substituída por uma ligação.")
                    self._personal(_entry(item));_rename(item,e.old);out.append(e.old)
                group.pop()
                if e.prior and out[-1]==e.old:
                    # An intentional rename changes ctime. Refresh only OUR preceding entry
                    # with the exact identity observed before that rename, not a reused name.
                    for older in reversed(self.steps):
                        for i,rec in enumerate(older):
                            if rec.new==e.old and rec.ident==e.prior:
                                older[i]=Entry(rec.kind,rec.old,rec.new,identity(e.old),rec.prior)
            self.steps.pop();return out
