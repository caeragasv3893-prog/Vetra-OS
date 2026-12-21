"""Dispatch a request to the actual locker of this authenticated local seat.

No overlay, "switch greeter" shortcut, marker, or password verification here.
The installed-seat VM release gate must pass on the same production code.
"""
import ast
import os
from pathlib import Path
import re
import subprocess
import sys

LOGIN = "org.freedesktop.login1"
DBUS = "org.freedesktop.DBus"
SAVER = "org.freedesktop.ScreenSaver"
LOCKER = "/usr/bin/light-locker"

def cmd(*args):
    try:
        p = subprocess.run(args,capture_output=True,timeout=4,text=True,
                           env={**os.environ,"LC_ALL":"C","PATH":"/usr/bin:/bin"})
    except (OSError,ValueError,subprocess.TimeoutExpired):
        return None
    return p.stdout.strip() if p.returncode==0 else None

def fdo(bus,dest,path,method,*args):
    return cmd("/usr/bin/gdbus","call",bus,"--timeout","3","--dest",dest,
               "--object-path",path,"--method",method,*args)

def session_class(installed,virt,sid,seatpath,has_bus,props,uid):
    if not installed or virt not in ("qemu","kvm") or uid<=0 or not has_bus: return False
    if not re.fullmatch(r"[a-zA-Z0-9_-]+",sid or ""): return False
    if not re.fullmatch(r"/org/freedesktop/DisplayManager/Seat[0-9]+",seatpath or ""): return False
    return (props.get("Service")=="lightdm" and props.get("Type")=="x11" and
            props.get("Class")=="user" and props.get("Remote")=="no" and
            props.get("User")==str(uid) and bool(props.get("Seat")) and
            str(props.get("VTNr","")).isdigit() and int(props["VTNr"])>0)

def session_id_path(result):
    # gdbus prints a typed GVariant tuple for an object path.
    m=re.fullmatch(r"\(objectpath '(/org/freedesktop/login1/session/[A-Za-z0-9_]+)',\)",result or "")
    return m.group(1) if m else None

def session_for_pid(pid):
    return session_id_path(fdo("--system",LOGIN,"/org/freedesktop/login1",LOGIN+".Manager.GetSessionByPID",str(pid)))

def read_props(sid):
    out=cmd("/usr/bin/loginctl","show-session",sid,"--no-pager",
            "-p","Service","-p","Type","-p","Class","-p","Remote","-p","User",
            "-p","VTNr","-p","Seat","-p","Active")
    return dict(line.split("=",1) for line in (out or "").splitlines() if "=" in line)

def unique_owner():
    result=fdo("--session",DBUS,"/org/freedesktop/DBus",DBUS+".GetNameOwner",SAVER)
    try:reply=ast.literal_eval(result or "")
    except (SyntaxError,ValueError):return None
    if isinstance(reply,tuple) and len(reply)==1 and isinstance(reply[0],str) and re.fullmatch(r":[0-9]+\.[0-9]+",reply[0]):
        return reply[0]
    return None

def owner_id(owner,field):
    result=fdo("--session",DBUS,"/org/freedesktop/DBus",DBUS+"."+field,owner)
    m=re.fullmatch(r"\(uint32 ([0-9]+),\)",result or "")
    return int(m.group(1)) if m else None

def same_locker(pid):
    try:return os.path.samefile("/proc/%d/exe"%pid,LOCKER)
    except (OSError,TypeError,ValueError):return False

def run(mode):
    sid=os.environ.get("XDG_SESSION_ID","")
    if not re.fullmatch(r"[A-Za-z0-9_-]+",sid):return False
    installed=Path("/etc/vetra/installed").is_file() and os.access(LOCKER,os.X_OK)
    if not installed:return False
    virt=cmd("/usr/bin/systemd-detect-virt","--vm")
    uid=os.getuid(); props=read_props(sid)
    if not session_class(installed,virt,sid,os.environ.get("XDG_SEAT_PATH",""),
                         os.environ.get("DBUS_SESSION_BUS_ADDRESS"),props,uid):return False
    session=session_id_path(fdo("--system",LOGIN,"/org/freedesktop/login1",LOGIN+".Manager.GetSession",sid))
    if not session or session_for_pid(os.getpid())!=session:return False
    if mode=="--configured":return True  # called before the locker is started
    if props.get("Active")!="yes":return False
    owner=unique_owner()
    if not owner:return False
    uid2=owner_id(owner,"GetConnectionUnixUser");pid=owner_id(owner,"GetConnectionUnixProcessID")
    if uid2!=uid or not pid or not same_locker(pid) or session_for_pid(pid)!=session:return False
    if mode=="--available":return True
    # Address the *unique* identity just verified. A service restart cannot
    # redirect the Lock call to a different owner. A reply is only a request receipt.
    return fdo("--session",owner,"/org/freedesktop/ScreenSaver",SAVER+".Lock")=="()"

if __name__=="__main__":
    args=sys.argv[1:]
    if args not in ([],["--configured"],["--available"]):sys.exit(2)
    if not run(args[0] if args else ""):
        if not args:print("Bloqueio indisponível: não foi possível confirmar o serviço da sessão instalada.",file=sys.stderr)
        sys.exit(1)
