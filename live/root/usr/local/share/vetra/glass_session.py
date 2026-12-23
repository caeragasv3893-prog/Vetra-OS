"""Session-owned background compositor. No framebuffer capture or server replacement."""
from pathlib import Path
import os
import shutil
import subprocess
import sys
import time
from optics_provider import executable
import weakref
from PyQt6 import sip
from PyQt6.QtCore import QEvent,QObject,QTimer,Qt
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
          "--blur-background-exclude","!(_VETRA_GLASS@ = 1)","--log-level","warn"]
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


class _ShellSurface(QObject):
    """Own only this registered QWidget's CURRENT native surface, not child or foreign windows."""
    def __init__(self,session,widget):
        super().__init__(widget)
        self.session=session;self.widget=widget;self.xid=0;self.queued=False
        widget.installEventFilter(self);widget.destroyed.connect(self.detach)

    def detach(self,*_):
        # Destruction also destroys its X properties. Never tag a recycled resource ID.
        self.widget=None;self.xid=0

    def write(self,xid,on):
        try:
            w=self.session.display.create_resource_object("window",xid)
            if on:w.change_property(self.session.tag,Xatom.CARDINAL,32,[1],onerror=lambda *_:True)
            else:w.delete_property(self.session.tag,onerror=lambda *_:True)
            self.session.display.flush()
        except (OSError,error.XError,error.ConnectionClosedError):pass

    def clear(self):
        if self.xid:
            self.write(self.xid,False);self.xid=0

    def sync(self):
        self.queued=False
        w=self.widget;s=self.session
        if w is None:return
        try:
            if not (w.isWindow() and w.isVisible() and s.active and permitted(s.desktop.cfg)
                    and not w.property("vetraPrivatePreview") and not w.property("vetraNoGlass")
                    and w.testAttribute(Qt.WidgetAttribute.WA_WState_Created)
                    and (s.visibility is None or not s.visibility.obscured())):
                self.clear();return
            # effectiveWinId does not allocate/recreate a hidden QWidget's native handle.
            xid=int(w.effectiveWinId() or 0)
            if xid==self.xid:return
            if self.xid:self.clear()
            own=s.compositor_owner()
            if xid and own and own.id==s.advertised and s.owns(own):
                self.write(xid,True);self.xid=xid
        except (RuntimeError,OSError,error.XError,error.ConnectionClosedError):self.clear()

    def schedule(self):
        if not self.queued and self.widget is not None:
            self.queued=True;QTimer.singleShot(0,self.sync)

    def eventFilter(self,obj,ev):
        typ=ev.type()
        if typ==QEvent.Type.Hide:self.clear()
        elif typ in (QEvent.Type.Show,QEvent.Type.WinIdChange):
            # Handle Show synchronously when the native handle already exists.
            # Coalesced retry covers platform events before WA_WState_Created.
            self.sync();self.schedule()
        elif typ==QEvent.Type.DynamicPropertyChange and bytes(ev.propertyName()) in (b"vetraPrivatePreview",b"vetraNoGlass"):self.sync()
        return False

class GlassSession:
    def __init__(self,app,display,desktop,surfaces,visibility=None):
        self.display,self.desktop=display,desktop
        self.surfaces=weakref.WeakValueDictionary({id(w):w for w in surfaces})
        self.root=display.screen().root
        self.selection=display.intern_atom(f"_NET_WM_CM_S{display.get_default_screen()}")
        self.marker=display.intern_atom(OWNER);self.pid_atom=display.intern_atom("_NET_WM_PID")
        self.present=bool(display.query_extension("Present"));self.tag=display.intern_atom(TAG);self.proc=None;self.probe=None
        self.attempted=False;self.active=False;self.advertised=0
        self.backend="";self.exe=None;self.deadline=0;self.ready_since=None;self.retiring_until=0
        self.visibility=visibility
        self.registered={id(w):_ShellSurface(self,w) for w in surfaces if not w.property("vetraPrivatePreview")}
        for w in surfaces:
            w.destroyed.connect(lambda *_,key=id(w):self.forget_surface(key))
        if visibility is not None:visibility.changed.connect(self.check)
        display.sync();self.timer=QTimer(app);self.timer.timeout.connect(self.check)
        self.timer.start(120);app.aboutToQuit.connect(self.close);self.check()

    def forget_surface(self,key):
        self.surfaces.pop(key,None)
        self.registered.pop(key,None)

    def sync_surfaces(self):
        for surface in tuple(self.registered.values()):
            if not sip.isdeleted(surface):surface.sync()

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
        self.desktop.optics_v6_active=bool(owner and getattr(self,"_useV6",False))
        if not self.desktop.optics_v6_active:
            from optics_v6 import clear
            for w in tuple(self.surfaces.values()):
                if not sip.isdeleted(w):clear(w,self.display)
        self.sync_surfaces()
        for w in tuple(self.surfaces.values()):
            if not sip.isdeleted(w) and w.isVisible():w.update()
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
        target=executable(self.desktop.cfg) if backend=="glx" else None
        self._useV6=bool(target);env=None
        argv=compositor_args(self.exe,backend,self.present)
        if target:
            # Only the confirmed accelerated GLX path may try a private backend.
            # XRender continues to use the distro binary and original arguments.
            argv[:1]=[str(target)]
            argv=argv[:argv.index("--blur-method")]+["--blur-method","gaussian","--blur-size","1","--blur-deviation","0.45"]
            env={**os.environ,"VETRA_OPTICS_V6":"1"}

        try:
            self.proc=subprocess.Popen([sys.executable,str(Path(__file__).with_name("glass_launcher.py")),str(os.getpid()),
                                        *argv],env=env,stdin=subprocess.DEVNULL,
                                       stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL,close_fds=True)
            self.deadline=time.monotonic()+3.5
        except OSError:self.proc=None
    def check(self):
        try:self._check()
        except (OSError,error.XError,error.ConnectionClosedError):
            self.close()
    def _check(self):
        wanted=self.desktop.cfg.get("experimental_optics") is True
        if not hasattr(self,"_v6request"):self._v6request=wanted
        if self._v6request!=wanted:
            self._v6request=wanted;self.set_active(0);self.close();self.attempted=False
        if not permitted(self.desktop.cfg) or (self.visibility is not None and self.visibility.obscured()):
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
            retry=self.backend=="glx" and (not self.active or getattr(self,"_useV6",False)) and not res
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
            retry=self.backend=="glx" and (not self.active or getattr(self,"_useV6",False)) and not res
            self.close()
            if retry:self.spawn("xrender")
            else:self.timer.setInterval(720)
