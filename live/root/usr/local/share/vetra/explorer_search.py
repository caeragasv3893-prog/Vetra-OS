"""Filename-only, cancellable desktop search. Does not read file contents."""
import os
from collections import deque
from pathlib import Path
import stat
import unicodedata

TYPES={"Todos":None,"Pastas":set(),"Documentos":{".pdf",".doc",".docx",".odt",".rtf",".txt",".md",".csv",".xlsx",".ods",".odp",".pptx",".epub"},
       "Imagens":{".png",".jpg",".jpeg",".webp",".gif",".bmp",".svg",".tif",".tiff",".avif"},
       "Áudio e vídeo":{".mp3",".ogg",".flac",".wav",".aac",".m4a",".mp4",".mkv",".webm",".mov"},
       "Arquivos":{".zip",".7z",".tar",".gz",".xz",".bz2"}}

def folded(text):
    return "".join(c for c in unicodedata.normalize("NFD",str(text).casefold()) if not unicodedata.combining(c))

def walk_names(folder,query,kind,hidden,cancel,send,limit=400,budget=100000):
    """Emit filename batches; never descend through a symlink or another device.
    Results label their actual containing folder, even when names repeat.
    """
    folder=Path(folder)
    tokens=sorted(folded(query).split(),key=len,reverse=True)
    if not tokens and kind=="Todos": return
    if kind not in TYPES: raise ValueError("Tipo de pesquisa desconhecido.")
    flags=os.O_RDONLY|os.O_DIRECTORY|os.O_NOFOLLOW
    root=os.open(folder,flags);device=os.fstat(root).st_dev
    todo=deque([()]);visited=set();batch=[];hits=seen=skipped=0;why=""
    try:
        while todo and not cancel.is_set() and not why:
            parts=todo.popleft();parent=folder.joinpath(*parts)
            fd=os.dup(root)
            try:
                # A queued folder may have been replaced while we searched an
                # earlier sibling. Resolve EACH hop against the opened root,
                # never via a newly inserted symlink or another filesystem.
                for part in parts:
                    child=os.open(part,flags,dir_fd=fd);os.close(fd);fd=child
                    if os.fstat(fd).st_dev!=device:raise OSError("outra unidade")
                st=os.fstat(fd);ident=(st.st_dev,st.st_ino)
                if ident in visited:continue
                visited.add(ident)
                with os.scandir(fd) as entries:
                    for e in entries:
                        if cancel.is_set():return
                        if not hidden and e.name.startswith("."):continue
                        seen+=1
                        if seen>budget:why="Limite de pesquisa atingido.";break
                        try:
                            isdir=e.is_dir(follow_symlinks=False);linked=e.is_symlink()
                            if isdir:
                                if e.stat(follow_symlinks=False).st_dev==device:todo.append(parts+(e.name,))
                                else:skipped+=1
                        except OSError:
                            skipped+=1;continue
                        if kind=="Pastas" and not isdir:continue
                        if kind not in ("Todos","Pastas") and (isdir or Path(e.name).suffix.casefold() not in TYPES[kind]):continue
                        namekey=folded(e.name)
                        # "rio relatório" needs two real matches: don't count
                        # the suffix of relatório a second time for rio.
                        for token in tokens:
                            pos=namekey.find(token)
                            if pos<0:break
                            namekey=namekey[:pos]+"\0"+namekey[pos+len(token):]
                        else:pos=0
                        if pos<0:continue
                        batch.append((e.name,str(parent),isdir,linked));hits+=1
                        if len(batch)>=35:
                            send("rows",batch);batch=[]
                        if hits>=limit:
                            why=f"Limite de {limit} resultados. Refina a pesquisa.";break
            except OSError:skipped+=1
            finally:os.close(fd)
    finally:os.close(root)
    if cancel.is_set():return
    if batch:send("rows",batch)
    send("done",(hits,skipped,why))
