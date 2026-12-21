"""Manage Vetra's optional XRender compositor without replacing a user's compositor."""
import shutil
import subprocess
from PyQt6.QtCore import QTimer
from Xlib import Xatom,error


class GlassSession:
    # Default surfaces render fully opaque wallpaper diffusion, even in ARGB
    # windows. Only the particular process started here may enable live glass.
    def __init__(self, app, display, desktop, surfaces):
        self.display, self.desktop, self.surfaces = display, desktop, surfaces
        self.selection=display.intern_atom(f"_NET_WM_CM_S{display.get_default_screen()}")
        self.proc=None
        self.attempted=False
        self.ticks=0
        self.active=False
        tag=display.intern_atom("_VETRA_GLASS")
        for w in surfaces:
            win=display.create_resource_object("window",int(w.winId()))
            win.change_property(tag,Xatom.CARDINAL,32,[1])
        display.sync()
        self.timer=QTimer(app)
        self.timer.setInterval(350)
        self.timer.timeout.connect(self.check)
        self.timer.start()
        app.aboutToQuit.connect(self.close)
        self.check()

    def set_active(self, value):
        if self.active!=value:
            self.active=value
            self.desktop.live_glass_active=value
            for w in self.surfaces:
                if w.isVisible(): w.repaint()

    def close(self):
        self.set_active(False)
        proc=self.proc
        self.proc=None
        if proc is not None and proc.poll() is None:
            proc.terminate()
            try: proc.wait(.2)
            except subprocess.TimeoutExpired:
                proc.kill()
                try: proc.wait(.2)
                except subprocess.TimeoutExpired: pass

    def check(self):
        cfg=self.desktop.cfg
        if not cfg.get("live_glass") or cfg.get("solid_surfaces") or cfg.get("theme")=="Contraste":
            self.close()
            self.attempted=False
            return
        if self.proc is None:
            if self.attempted: return  # retry only if deliberately toggled
            self.attempted=True
            try:
                # Do not compete for the compositor selection with another program.
                if self.display.get_selection_owner(self.selection): return
                exe=shutil.which("picom")
                if not exe: return
                self.proc=subprocess.Popen(
                    [exe,"--config","/dev/null","--backend","xrender","--no-vsync",
                     "--use-damage","--blur-background","--blur-background-fixed",
                     "--blur-method","gaussian","--blur-size","11","--blur-deviation","4",
                     "--blur-background-exclude","!_VETRA_GLASS","--log-level","warn"],
                    stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL)
                self.ticks=0
            except (OSError,error.XError): return
        if self.proc.poll() is not None:
            self.close()
            return
        if self.active: return
        try:
            registered=bool(self.display.get_selection_owner(self.selection))
        except error.XError:
            registered=False
        if registered:
            self.set_active(True)
        else:
            self.ticks+=1
            if self.ticks>=12: self.close()
