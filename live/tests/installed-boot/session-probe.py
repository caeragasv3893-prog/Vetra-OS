"""Attest seat transitions from INSIDE the throwaway guest. Never sends input or reads secrets."""
import os
from pathlib import Path
import pwd
import subprocess as sp
import time
def cmd(*args):
    return sp.run(args,stdout=sp.PIPE,stderr=sp.DEVNULL,text=True,timeout=8).stdout
def wait(check,why,seconds=65):
    end=time.monotonic()+seconds
    while time.monotonic()<end:
        value=check()
        if value:return value
        time.sleep(.35)
    raise RuntimeError("timeout: "+why)
def mark(msg):print("VETRA_CI_"+msg,flush=True)
def session():
    for line in cmd("loginctl","list-sessions","--no-legend").splitlines():
        bits=line.split()
        if len(bits)<3 or bits[2]!="betatester":continue
        sid=bits[0]
        props=dict(l.split("=",1) for l in cmd("loginctl","show-session",sid,"-p","Type","-p","Service","-p","Active").splitlines() if "=" in l)
        if props=={"Type":"x11","Service":"lightdm","Active":"yes"}:return sid
def proc(user,script,absent=0):
    uid=pwd.getpwnam(user).pw_uid
    for p in Path("/proc").glob("[0-9]*"):
        try:
            if int(p.name)==absent or p.stat().st_uid!=uid: continue
            args=(p/"cmdline").read_bytes().split(b"\0")
            if script.encode() in args or ("/usr/local/share/vetra/"+script).encode() in args:return int(p.name)
        except (FileNotFoundError,PermissionError,ProcessLookupError):pass

def failures():
    # Only count PAM failure notices; no usernames, passwords or journal lines are exported.
    log=cmd("journalctl","-b","--no-pager","-o","cat","--grep",r"pam_unix\(lightdm:auth\): authentication failure")
    return sum("authentication failure" in x for x in log.splitlines())

if __name__=="__main__":
    assert Path("/sys/class/dmi/id/product_name").read_text().strip()=="VetraInstallCI"
    assert Path("/etc/vetra/lock-seat-validated").is_file()
    first=wait(lambda:proc("lightdm","greeter.py"),"greeter")
    assert not session()
    n=failures();mark("GREETER_READY")
    wait(lambda:failures()>n,"invalid PAM login")
    time.sleep(2.8) # PAM rate limiting + greeter retry state
    assert proc("lightdm","greeter.py")==first and not session()
    mark("LOGIN_REJECTED")
    original=wait(session,"authenticated desktop")
    shell=wait(lambda:proc("betatester","shell.py"),"user desktop shell")
    wait(lambda:bool(cmd("pgrep","-u","betatester","-x","light-locker").strip()),"local lock daemon")
    mark("LOGIN_OK")
    second=wait(lambda:proc("lightdm","greeter.py",first),"distinct locker greeter")
    wait(lambda:not session(),"original session deactivated")
    n=failures();mark("LOCK_READY")
    # Depending on LightDM's select-user hint, the field is account or password.
    # Host types the test account first: if it was a password field, that is the failed password.
    start=time.monotonic()
    while failures()<=n and time.monotonic()-start<7:time.sleep(.4)
    if failures()<=n:
        mark("LOCK_NEEDS_WRONG")
        wait(lambda:failures()>n,"invalid lock password")
    time.sleep(2.8)
    assert not session() and proc("lightdm","greeter.py",first)==second
    mark("LOCK_REJECTED")
    wait(lambda:session()==original,"same logind session unlocked")
    assert proc("betatester","shell.py")==shell
    mark("SAME_SESSION_UNLOCKED")
