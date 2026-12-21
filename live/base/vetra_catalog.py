"""Distill Debian's signed Packages targets into a small, offline desktop catalog."""
import gzip
import json
import os
import re
import subprocess as sp
import sys
import tempfile
from pathlib import Path

FIELDS = {"Package","Version","Description","Section","Tag","Size","Installed-Size","Architecture"}
NAME = re.compile(r"[a-z0-9][a-z0-9+.\-]*[a-z0-9]\Z")
def records(lines):
    block={}; key=None
    for line in lines:
        line=line.rstrip("\r\n")
        if not line:
            if block: yield block
            block={}; key=None
        elif line.startswith(" "):
            if key=="Tag": block[key]+=" "+line.strip()
        else:
            key,sep,value=line.partition(":")
            if sep and key in FIELDS: block[key]=value.strip()
            else: key=None
    if block: yield block

def summarize(x):
    n=x.get("Package",""); tags=set(t.strip() for t in x.get("Tag","").split(","))
    if not NAME.fullmatch(n) or not ({"interface::graphical","interface::x11","x11::application"} & tags): return
    if {"role::shared-lib","role::devel-lib","role::app-data","role::plugin","role::metapackage"} & tags: return
    if n.startswith(("lib","fonts-","gir1.2-")) or n.endswith(("-common","-data","-dev","-doc")): return
    if "role::program" not in tags and "x11::application" not in tags: return
    if not x.get("Version") or not x.get("Description"): return
    return [n,x["Description"],x.get("Section","").split("/")[-1],x["Version"],int(x.get("Size") or 0),int(x.get("Installed-Size") or 0)]

def index_files():
    raw=sp.check_output(["/usr/bin/apt-get","indextargets","--format","$(FILENAME)","Identifier: Packages"],text=True)
    return [Path(p) for p in raw.splitlines() if p and Path(p).is_file()]

def generate(output,files):
    if not files: raise RuntimeError("Não há índices de repositórios locais. Atualiza as listas Debian.")
    apps={}
    for path in files:
        with sp.Popen(["/usr/lib/apt/apt-helper","cat-file",str(path)],stdout=sp.PIPE,text=True,errors="replace") as proc:
            for x in records(proc.stdout):
                item=summarize(x)
                if item:
                    last=apps.get(item[0])
                    if not last or (item[3]!=last[3] and sp.run(["/usr/bin/dpkg","--compare-versions", item[3],"gt",last[3]]).returncode==0):
                        apps[item[0]]=item
            if proc.wait(): raise RuntimeError("O APT não conseguiu ler o índice.")
    if not apps: raise RuntimeError("O índice não inclui aplicações gráficas etiquetadas.")
    output=Path(output); output.parent.mkdir(parents=True,exist_ok=True)
    fd,tmp=tempfile.mkstemp(dir=output.parent); os.close(fd)
    try:
        with gzip.open(tmp,"wt",encoding="utf-8",compresslevel=7) as f:
            json.dump({"format":1,"apps":sorted(apps.values())},f,ensure_ascii=False,separators=(",",":"))
        os.chmod(tmp,0o644); os.replace(tmp,output)
    finally:
        Path(tmp).unlink(missing_ok=True)
    return len(apps)

if __name__=="__main__":
    print(generate(sys.argv[1],index_files()))
