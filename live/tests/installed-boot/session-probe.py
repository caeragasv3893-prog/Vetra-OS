"""Attest seat transitions from INSIDE the throwaway guest. Never sends input or reads secrets."""
import os
import re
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
            if script.encode() in args or ("/usr/local/share/vetra/"+script).encode() in args:
                if script=="greeter.py" and not (Path("/run/vetra-ci-greeter-ready")/p.name).is_file():continue
                return int(p.name)
        except (FileNotFoundError,PermissionError,ProcessLookupError):pass

def observed_greeter(absent=0):
    # A launcher may also have the script path in argv. Wait for the process
    # actually running Qt, with its private observer and a fresh role record.
    pid=proc("lightdm","greeter.py",absent)
    if pid and (Path("/run/vetra-ci-greeter-ready")/str(pid)).is_file():return pid
    return None

def greeter_focus(pid, choices, after=0):
    # Only the role + monotonic revision of the field the test greeter reports
    # as actually mapped/active/focused. Never examine credentials or X11.
    state=Path("/run/vetra-ci-greeter-ready")/str(pid)
    prompted=False
    start=time.monotonic()
    def focused():
        nonlocal prompted
        try:
            if state.stat().st_uid!=pwd.getpwnam("lightdm").pw_uid:return None
            raw=state.read_text(encoding="ascii").strip()
        except (FileNotFoundError,ProcessLookupError):return None
        if raw.endswith(" none") and not prompted and not after and time.monotonic()-start>2:
            try: location=state.with_suffix(".target").read_text(encoding="ascii")
            except OSError:return None
            if re.fullmatch(r"[0-9]{1,5} [0-9]{1,5}",location):
                mark("CLICK_FIELD "+location)
                prompted=True
        match=re.fullmatch(r"([0-9]+) (none|account|secret|retry)",raw)
        if not match or int(match[1])<=after or match[2] not in choices:return None
        return int(match[1]),match[2]
    return wait(focused,"visible focused greeter: "+"/".join(choices),90)

def user_window(app, *, document=None):
    """Wait for a mapped, active desktop app, as the synthetic test account.
    The active session explicitly exports DISPLAY + XAUTHORITY via the user
    manager; no token, environment dump, greeter display or password is read.
    Called only BEFORE lock and AFTER correct authentication.
    """
    user=pwd.getpwnam("betatester")
    run="/run/user/"+str(user.pw_uid)
    command=["runuser","-u",user.pw_name,"--","env","XDG_RUNTIME_DIR="+run,
             "DBUS_SESSION_BUS_ADDRESS=unix:path="+run+"/bus",
             "systemd-run","--user","--pipe","--wait","--quiet","--collect","--",
             "xdotool","getactivewindow","getwindowpid"]
    result=sp.run(command,capture_output=True,text=True,timeout=7)
    if result.returncode or not result.stdout.strip().isdigit():return None
    pid=int(result.stdout.strip())
    try:
        path=Path("/proc")/str(pid)
        if path.stat().st_uid!=user.pw_uid:return None
        args=(path/"cmdline").read_bytes().split(b"\0")
        script=b"/usr/local/share/vetra/apps.py"
        if script not in args or args[args.index(script)+1]!=app.encode():return None
        if document and document.encode() not in args:return None
        return pid
    except (OSError,ValueError,IndexError):return None

def empty_fixture():
    # O_EXCL refuses pre-existing files; no user document is ever reused or
    # overwritten. The successful BIOS round removes its file before UEFI runs.
    user=pwd.getpwnam("betatester")
    target=Path(user.pw_dir)/"vetraseatwitness"
    fd=os.open(target,os.O_WRONLY|os.O_CREAT|os.O_EXCL|os.O_NOFOLLOW,0o600)
    try:os.fchown(fd,user.pw_uid,user.pw_gid)
    finally:os.close(fd)
    return target

def test_user_command(argv, gui=False):
    """Run only predetermined CI checks in the disposable test account."""
    tester=pwd.getpwnam("betatester")
    run="/run/user/"+str(tester.pw_uid)
    command=["runuser","-u",tester.pw_name,"--","env","XDG_RUNTIME_DIR="+run,
             "DBUS_SESSION_BUS_ADDRESS=unix:path="+run+"/bus"]
    if gui:
        command+=["systemd-run","--user","--pipe","--wait","--quiet","--collect","--"]
    return sp.run(command+argv,capture_output=True,text=True,timeout=8)

def issue_fixture_notice():
    # Normal, same-user notification API while the seat itself is inactive.
    # No X11 or greeter/credential inspection during lock. Zero timeout makes
    # a leaked post-resume banner observable rather than silently expiring.
    assert not session()
    r=test_user_command(["gdbus","call","--session","--dest","org.freedesktop.Notifications",
        "--object-path","/org/freedesktop/Notifications","--method","org.freedesktop.Notifications.Notify",
        "VetraCI","0","","Teste de retoma","Evento de ensaio", "[]","{}","0"])
    m=re.fullmatch(r"\(uint32 (\d+),\)",r.stdout.strip())
    if not m or r.returncode:raise AssertionError("local notification service did not accept synthetic event")
    return int(m[1])

def notice_restricted(mid):
    # Re-check ONLY *after* genuine return to the authenticated desktop, not
    # on LightDM's display. Ask for these two public generic window names.
    # Retain application's window focus; do not open the inbox to read history.
    assert session()
    query=["xdotool","search","--onlyvisible","--name","^(Aviso do painel|Notificações do painel)$"]
    for _ in range(3):
        r=test_user_command(query,gui=True)
        if r.returncode!=1 or r.stdout.strip() or r.stderr.strip():
            raise AssertionError("notification banner/panel visible, or authenticated X display unavailable")
        time.sleep(.5)
    # Inspect only the exact synthetic notification ID + constant fixture text
    # inside betatester's private history. Never dump a real notification log.
    code=("import sys,sqlite3;from pathlib import Path;"
          "db=Path.home()/'.local/share/vetra/inbox/events.sqlite3';"
          "con=sqlite3.connect(db.resolve().as_uri()+'?mode=ro',uri=True);"
          "row=con.execute('SELECT 1 FROM messages WHERE id=? AND app=? AND summary=? AND body=?',"
          "(int(sys.argv[1]),'VetraCI','Teste de retoma','Evento de ensaio')).fetchone();"
          "sys.exit(0 if row else 1)")
    if test_user_command(["python3","-I","-c",code,str(mid)]).returncode:
        raise AssertionError("synthetic notice missing from test user's own history")
def failures():
    # Only count PAM failure notices; no usernames, passwords or journal lines are exported.
    log=cmd("journalctl","-b","--no-pager","-o","cat","--grep",r"pam_unix\(lightdm:auth\): authentication failure")
    return sum("authentication failure" in x for x in log.splitlines())

if __name__=="__main__":
    assert Path("/sys/class/dmi/id/product_name").read_text().strip()=="VetraInstallCI"
    # Exercise exactly the shipping lock gate, never enable it with a CI-only marker.
    assert Path("/etc/vetra/installed").is_file()
    assert not Path("/etc/vetra/lock-seat-validated").exists()
    assert cmd("systemd-detect-virt","--vm").strip() in ("qemu","kvm")
    assert cmd("systemctl","is-active","lightdm").strip()=="active"
    try:
        first=wait(observed_greeter,"running greeter observer",35)
    except RuntimeError:
        # Only error categories. Never print logs, input or user values.
        folder=Path("/run/vetra-ci-greeter-ready")
        print("observer directory:",folder.is_dir(),"greeter process:",bool(proc("lightdm","greeter.py")),flush=True)
        for log in Path("/var/log/lightdm").glob("*greeter*.log"):
            codes=re.findall(r"^([a-zA-Z]+(?:Error|Exception)):",log.read_text(errors="replace"),re.M)
            print("greeter exceptions:",codes[-3:],flush=True)
        raise
    assert not session()
    rev,_=greeter_focus(first,("account",))
    n=failures();mark("GREETER_READY")
    rev,_=greeter_focus(first,("secret",),rev)
    mark("LOGIN_WRONG_READY")
    wait(lambda:failures()>n,"invalid PAM login")
    rev,_=greeter_focus(first,("retry",),rev)
    assert proc("lightdm","greeter.py")==first and not session()
    mark("LOGIN_REJECTED")
    rev,_=greeter_focus(first,("secret",),rev)
    mark("LOGIN_SECRET_READY")
    original=wait(session,"authenticated desktop")
    shell=wait(lambda:proc("betatester","shell.py"),"user desktop shell")
    wait(lambda:bool(cmd("pgrep","-u","betatester","-x","light-locker").strip()),"local lock daemon")
    witness=empty_fixture()
    mark("LOGIN_OK")
    wait(lambda:user_window("terminal"),"native terminal active on authenticated desktop")
    mark("APP_TERMINAL_READY")
    editor=wait(lambda:user_window("notes",document=witness.name),"native Notes editor active")
    assert witness.read_bytes()==b""
    mark("APP_NOTE_READY")
    second=wait(lambda:observed_greeter(first),"distinct locker greeter")
    wait(lambda:not session(),"original session deactivated")
    # No app, clipboard, or X11 connection is queried while the greeter owns
    # the seat. The fixture file has not been saved by the user at this point.
    assert witness.read_bytes()==b""
    notice=issue_fixture_notice()
    assert not session() and proc("lightdm","greeter.py",first)==second
    mark("LOCKED_NOTICE_ACCEPTED")
    rev,field=greeter_focus(second,("account","secret"))
    n=failures()
    if field=="account":
        mark("LOCK_USER_READY")
        rev,_=greeter_focus(second,("secret",),rev)
    mark("LOCK_WRONG_READY")
    wait(lambda:failures()>n,"invalid lock password")
    rev,_=greeter_focus(second,("retry",),rev)
    assert not session() and proc("lightdm","greeter.py",first)==second
    mark("LOCK_REJECTED")
    rev,_=greeter_focus(second,("secret",),rev)
    mark("LOCK_SECRET_READY")
    wait(lambda:session()==original,"same logind session unlocked")
    assert proc("betatester","shell.py")==shell
    mark("SAME_SESSION_UNLOCKED")
    assert wait(lambda:user_window("notes",document=witness.name),"previous Notes window active after unlock")==editor
    assert witness.read_bytes()==b""
    notice_restricted(notice)
    mark("NOTICE_RETAINED_WITHOUT_REPLAY")
    mark("APP_RESTORED_READY")
    wait(lambda:witness.read_bytes()==b"notaguardadadepois","pre-lock unsaved note saved after unlock")
    witness.unlink()
    mark("APP_DRAFT_PRESERVED")
