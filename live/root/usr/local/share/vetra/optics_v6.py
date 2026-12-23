"""Bounded event-driven pointer reflection. Never polls global pointer or screen."""
import weakref
from PyQt6.QtCore import QEvent,QObject,QTimer
from PyQt6.QtWidgets import QApplication,QWidget
from Xlib import Xatom,error

class Light(QObject):
    def __init__(self,w,display,eligible,active_rect=None):
        super().__init__(w)
        self.w=weakref.ref(w);self.d=display;self.allowed=eligible;self.region=active_rect
        self.last=None;self.target=None;self.closed=False
        self.atom=display.intern_atom("_VETRA_LAB_POINTER");self.ids=int(w.winId())
        self.win=display.create_resource_object("window",self.ids)
        # One-shot event coalescing, no idle polling, touch, pulse or opacity change.
        self.timer=QTimer(self);self.timer.setSingleShot(True);self.timer.setInterval(16)
        self.timer.timeout.connect(self.flush)
        self.targets=[w]+w.findChildren(QWidget)
        for obj in self.targets:
            obj.setMouseTracking(True);obj.installEventFilter(self)
    def eventFilter(self,obj,ev):
        w=self.w(); typ=ev.type()
        if not w:return False
        if not self.allowed():
            self.target=None;self.timer.stop();return False
        if typ in (QEvent.Type.MouseMove,QEvent.Type.Enter) and hasattr(ev,"globalPosition"):
            pt=w.mapFromGlobal(ev.globalPosition().toPoint());d=w.devicePixelRatioF()
            if w.rect().contains(pt) and (not self.region or self.region().contains(pt)):
                self.target=(round(pt.x()*d),round(pt.y()*d),max(24,min(240,round(90*d))))
            else:self.target=None
            if not self.timer.isActive():self.timer.start()
        elif obj is w and typ in (QEvent.Type.Hide,QEvent.Type.Leave,QEvent.Type.WindowDeactivate):
            self.target=None;self.timer.stop();self.flush()
        return False
    def flush(self):
        w=self.w();app=QApplication.instance()
        if not w or self.closed:return
        val=self.target if w.isVisible() and self.allowed() and not getattr(app,"still",False) and not getattr(app,"solidNativeControls",False) else None
        xid=int(w.effectiveWinId() or 0)
        if not xid:return
        if xid!=self.ids:
            self.ids=xid;self.win=self.d.create_resource_object("window",xid);self.last=None
        if self.last==val:return
        self.last=val
        try:
            if val:self.win.change_property(self.atom,Xatom.CARDINAL,32,val,onerror=lambda *_:True)
            else:self.win.delete_property(self.atom,onerror=lambda *_:True)
            self.d.flush()
        except (OSError,error.XError,error.ConnectionClosedError):self.closed=True

def mount(w,d,eligible,rect=None):
    if d and not getattr(w,"_optics6Light",None):
        w._optics6Light=Light(w,d,eligible,rect)

def caption_ready(w):
    sub=getattr(w,"_nativeSurface",None)
    return bool(sub and sub.active and sub.hub.optics_v6 and w.nativeGlass() and
                w.isVisible() and not w.property("vetraPrivatePreview") and not w.property("vetraNoGlass")
                and not getattr(QApplication.instance(),"still",False))

def clear(w,display,*,force=False):
    light=getattr(w,"_optics6Light",None)
    if light:
        light.target=None;light.timer.stop();light.last=None
    key=getattr(w,"_optics6Caption",None) or getattr(w,"_v6key",None)
    if key is None and not force:return
    # Without a mapped native id there is nothing to publish or allocate.
    xid=int(w.effectiveWinId() or 0)
    if xid and display:
        try:
            win=display.create_resource_object("window",xid)
            for name in ("_VETRA_LAB_POINTER","_VETRA_LAB_LENSES","_VETRA_LAB_GUARDS","_VETRA_LAB_INK"):
                win.delete_property(display.intern_atom(name),onerror=lambda *_:True)
            display.flush()
        except (OSError,error.XError,error.ConnectionClosedError):pass
    w._optics6Caption=None;w._v6key=None

def caption(w):
    # Caller verifies the session-owned provider before requesting a lens.
    from Xlib import Xatom
    from native_chrome import FRAME_RADIUS
    dd=w._cmDisplay
    if dd is None or not w.isVisible():return False
    win=dd.create_resource_object("window",int(w.winId()))
    ready=caption_ready(w)
    if ready:
        d=w.devicePixelRatioF()
        # The body clips at caption bottom; extend its lower corners behind
        # opaque document paper. Top round shape follows the real outer frame.
        from PyQt6.QtCore import QRect,QPoint
        title=w.caption.title
        start=title.mapTo(w,QPoint(0,0));visible=w.caption.geometry().bottom()+w.contentsMargins().top()+1
        radius=0 if w.isMaximized() or w.isFullScreen() else min(round(FRAME_RADIUS*d),round(visible*d)//2)
        W,H=round(w.width()*d),round(w.height()*d)
        height=min(H,round(visible*d)+radius)
        gx=max(0,min(W-2,round(start.x()*d)));gy=max(0,min(height-2,round(start.y()*d)))
        gw=max(1,min(W-gx,round(title.width()*d)));gh=max(1,min(height-gy,round(title.height()*d)))
        a=QApplication.palette().base().color().lightness()
        values=([0,0,W,height,radius],[gx,gy,gw,gh,max(1,min(32,round(10*d)))],[2 if a<128 else 1])
        mount(w,dd,lambda:caption_ready(w),lambda:QRect(0,0,w.width(),w.caption.geometry().bottom()+w.contentsMargins().top()+1))
    else:values=([],[],[])
    key=(win.id,tuple(tuple(x) for x in values))
    if getattr(w,"_optics6Caption",None)!=key:
        w._optics6Caption=key
        for n,val in zip(("_VETRA_LAB_LENSES","_VETRA_LAB_GUARDS","_VETRA_LAB_INK"),values):
            atom=dd.intern_atom(n)
            if val:win.change_property(atom,Xatom.CARDINAL,32,val)
            else:win.delete_property(atom)
        dd.flush()
    return ready
