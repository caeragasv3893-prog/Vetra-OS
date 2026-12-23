"""Optional private compositor. No PATH lookup or unverified executable fallback."""
import os
from pathlib import Path
from Xlib import Xatom,error

PRIVATE=Path(__file__).resolve().with_name("optics")/"picom"

def executable(cfg):
    if (cfg.get("experimental_optics") is not True or cfg.get("live_glass",True) is not True
            or cfg.get("still") or cfg.get("solid_surfaces") or cfg.get("theme")=="Contraste"):return None
    try:
        # Fixed install path; never accept an executable path from preferences.
        if PRIVATE.is_symlink() or PRIVATE.parent.is_symlink():return None
        if PRIVATE.is_file() and os.access(PRIVATE,os.X_OK):return PRIVATE
    except OSError:pass
    return None

def owner_matches(d,owner):
    try:
        p=owner.get_full_property(d.intern_atom("_NET_WM_PID"),Xatom.CARDINAL)
        if not p or p.format!=32 or len(p.value)!=1 or int(p.value[0])<2:return False
        return os.path.samefile("/proc/%d/exe"%int(p.value[0]),PRIVATE)
    except (OSError,ValueError,error.XError):return False
