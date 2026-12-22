"""Session-owned background compositor. No framebuffer capture or server replacement."""
from pathlib import Path
import os
import shutil
import subprocess
import sys
import time
from PyQt6.QtCore import QTimer
from Xlib import Xatom,error

TAG="_VETRA_GLASS"
OWNER="_VETRA_GLASS_OWNER"

def permitted(cfg):
    # Explicit stored false always wins, as do the accessibility settings.
    return (cfg.get("live_glass",True) is True and not cfg.get("solid_surfaces")
            and not cfg.get("still") and cfg.get("theme")!="Contraste")

def compositor_args(exe,backend,present=True):
    # Only requested native windows are blurred. Opacity belongs to their own
    # layers; text never goes through blur. No animations, unbounded blur or
    # full-screen effects; redraw via XDamage. Software stays on a small kernel.
    # Direct XRender front-buffer drawing can leave CopyArea/resize trails even
    # after damage stops. Present supports synchronized double-buffer repaint.
    # Older X servers require a full *event-driven* update, not a spin on idle.
    partial=backend=="glx" or present
    args=[exe,"--config","/dev/null","--backend",backend,"--use-damage" if partial else "--no-use-damage",
          "--blur-background","--blur-background-fixed",
          "--blur-background-exclude","!_VETRA_GLASS","--log-level","warn"]
    if backend=="glx":return args+["--vsync","--blur-method","dual_kawase","--blur-strength","4"]
    return args+["--vsync" if present else "--no-vsync","--blur-method","gaussian","--blur-size","4","--blur-deviation","1.95"]

def one(prop):
    return int(prop.value[0]) if prop is not None and prop.format==32 and len(prop.value)==1 else 0

def stop_child(proc):
    if proc is None:return
    try:
        if proc.poll() is None:
            proc.terminate()
            try:proc.wait(.16)
            except subprocess.TimeoutExpired:
                proc.kill();proc.wait(.16)
    except (OSError,subprocess.TimeoutExpired):pass

class GlassSession:
    def __init__(self,app,display,desktop,surfaces):
        self.display,self.desktop,self.surfaces=display,desktop,surfaces
        self.root=display.screen().root
        self.selection=display.intern_atom(f"_NET_WM_CM_S{display.get_default_screen()}")
        self.marker=display.intern_atom(OWNER);self.pid_atom=display.intern_atom("_NET_WM_PID")
        self.present=bool(display.query_extension("Present"));self.tag=display.intern_atom(TAG);self.proc=None;self.probe=None
        self.attempted=False;self.active=False;self.advertised=0
        self.backend="";self.exe=None;self.deadline=0;self.ready_since=None;self.retiring_until=0
        for w in surfaces:
            if w.property("vetraPrivatePreview"):continue
            self.display.create_resource_object("window",int(w.winId())).change_property(self.tag,Xatom.CARDINAL,32,[1])
        display.sync();self.timer=QTimer(app);self.timer.timeout.connect(self.check)
        self.timer.start(120);app.aboutToQuit.connect(self.close);self.check()

    def set_active(self,owner=0):
        owner=int(owner)
        if owner==self.advertised and self.active==bool(owner):return
        try:
            if owner:self.root.change_property(self.marker,Xatom.WINDOW,32,[owner])
            elif self.advertised and one(self.root.get_full_property(self.marker,Xatom.WINDOW))==self.advertised:
                self.root.delete_property(self.marker)
            self.display.flush()
        except (OSError,error.XError,error.ConnectionClosedError):owner=0
        self.advertised=owner;self.active=bool(owner);self.desktop.live_glass_active=bool(owner)
        for w in self.surfaces:
            if w.isVisible():w.update()
    def close(self):
        self.set_active(0)
        stop_child(self.probe);self.probe=None
        stop_child(self.proc);self.proc=None
    def compositor_owner(self):return self.display.get_selection_owner(self.selection)
    def owns(self,res):
        return bool(res and self.proc and one(res.get_full_property(self.pid_atom,Xatom.CARDINAL))==self.proc.pid)
    def spawn(self,backend):
        if self.compositor_owner():return
        self.backend=backend;self.ready_since=None
        try:
            self.proc=subprocess.Popen([sys.executable,str(Path(__file__).with_name("glass_launcher.py")),str(os.getpid()),
                                        *compositor_args(self.exe,backend,self.present)],stdin=subprocess.DEVNULL,
                                       stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL,close_fds=True)
            self.deadline=time.monotonic()+3.5
        except OSError:self.proc=None
    def check(self):
        try:self._check()
        except (OSError,error.XError,error.ConnectionClosedError):
            self.close()
    def _check(self):
        if not permitted(self.desktop.cfg):
            # Announce opaque first. Give screen-owned clients one event turn
            # to paint their solid replacement before the compositor is stopped.
            if self.active:
                self.set_active(0);self.retiring_until=time.monotonic()+.13
                self.timer.setInterval(145);return
            if time.monotonic()<self.retiring_until:return
            self.close();self.attempted=False;self.timer.setInterval(720);return
        self.retiring_until=0
        if self.proc is None and self.probe is None:
            if self.attempted:
                self.timer.setInterval(720);return
            self.attempted=True
            if self.compositor_owner():
                self.timer.setInterval(720);return
            self.exe=shutil.which("picom")
            if not self.exe or any(not self.display.query_extension(x) for x in ("Composite","DAMAGE","RENDER","XFIXES")):return
            self.timer.setInterval(120)
            if self.display.query_extension("GLX"):
                try:
                    self.probe=subprocess.Popen([sys.executable,str(Path(__file__).with_name("glass_probe.py"))],
                        stdin=subprocess.DEVNULL,stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL,close_fds=True)
                    self.deadline=time.monotonic()+1.8
                    return
                except OSError:pass
            self.spawn("xrender");return
        if self.probe is not None:
            done=self.probe.poll()
            if done is None and time.monotonic()<self.deadline:return
            stop_child(self.probe);self.probe=None
            self.spawn("glx" if done==0 else "xrender");return
        res=self.compositor_owner()
        if self.proc.poll() is not None:
            retry=self.backend=="glx" and not self.active and not res
            self.close()
            if retry:self.spawn("xrender")
            else:self.timer.setInterval(720)
            return
        owned=self.owns(res)
        if owned:
            if not self.active:
                # A child briefly owns the selection while its graphics backend
                # starts. Never expose alpha for a child that fails immediately.
                now=time.monotonic()
                if self.ready_since is None:self.ready_since=now
                if now-self.ready_since<.20:return
            self.set_active(res.id);self.timer.setInterval(720);return
        if self.active or res or time.monotonic()>=self.deadline:
            retry=self.backend=="glx" and not self.active and not res
            self.close()
            if retry:self.spawn("xrender")
            else:self.timer.setInterval(720)
