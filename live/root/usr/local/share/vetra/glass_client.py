"""Opt-in live backdrop for native X11 windows, no screen capture or image IPC.
One small X connection per native process, driven by property/selection events.
"""
import weakref
from PyQt6.QtCore import QEvent,QObject,QSocketNotifier,QTimer,Qt
from PyQt6.QtWidgets import QApplication
from Xlib import X,Xatom,display as xd,error
from Xlib.ext import xfixes
from glass_session import OWNER,TAG,one

class _Hub(QObject):
    def __init__(self,app):
        super().__init__(app)
        self.display=None;self.active=False;self.optics_v6=False;self.members=weakref.WeakSet();self.scheduled=False
        if app.platformName()!="xcb":return
        try:
            self.display=xd.Display();d=self.display
            self.root=d.screen().root;self.marker=d.intern_atom(OWNER);self.tag=d.intern_atom(TAG)
            self.selection=d.intern_atom(f"_NET_WM_CM_S{d.get_default_screen()}")
            self.root.change_attributes(event_mask=X.PropertyChangeMask)
            d.xfixes_query_version()
            d.xfixes_select_selection_input(self.root,self.selection,
                xfixes.XFixesSetSelectionOwnerNotifyMask|xfixes.XFixesSelectionWindowDestroyNotifyMask|xfixes.XFixesSelectionClientCloseNotifyMask)
            d.sync()
            self.socket=QSocketNotifier(d.fileno(),QSocketNotifier.Type.Read,self)
            self.socket.activated.connect(self.drain)
            self.refresh()
            app.aboutToQuit.connect(self.close)
        except (OSError,ValueError,AttributeError,error.DisplayError,error.XError,error.ConnectionClosedError):
            self.close()
    def change(self,value):
        self.active=bool(value)
        if not self.active:self.optics_v6=False
        for sub in list(self.members):sub.sync()
    def refresh(self):
        if self.display is None:return
        try:
            marker=one(self.root.get_full_property(self.marker,Xatom.WINDOW))
            owner=self.display.get_selection_owner(self.selection) if marker else None
            owned=bool(owner and owner.id==marker)
            from optics_provider import owner_matches
            self.optics_v6=owned and owner_matches(self.display,owner)
            self.change(owned)
        except (OSError,error.XError,error.ConnectionClosedError):self.close()
    def drain(self,*_):
        if self.display is None:return
        try:
            changed=False
            while self.display.pending_events():
                e=self.display.next_event()
                if (e.type==X.PropertyNotify and e.atom==self.marker) or getattr(e,"selection",None)==self.selection:changed=True
            if changed:self.refresh()
        except (OSError,error.XError,error.ConnectionClosedError):self.close()
    def tag_window(self,xid,value):
        if self.display is None:return False
        try:
            w=self.display.create_resource_object("window",xid)
            if value:w.change_property(self.tag,Xatom.CARDINAL,32,[1],onerror=lambda *_:None)
            else:w.delete_property(self.tag,onerror=lambda *_:None)
            self.display.flush()
            return bool(value)
        except (OSError,error.XError,error.ConnectionClosedError):return False
    def close(self):
        if getattr(self,"socket",None) is not None:self.socket.setEnabled(False)
        d,self.display=self.display,None
        if d is not None:
            try:d.close()
            except (OSError,error.ConnectionClosedError):pass
        self.change(False)

class Surface(QObject):
    def __init__(self,w,hub,on_change):
        super().__init__(w)
        self.widget=w;self.hub=hub;self.callback=on_change;self.active=False
        self.xid=0;self.eligible=False;self.dead=False;self.queued=False
        hub.members.add(self);w.installEventFilter(self);w.destroyed.connect(self.detach)
        self.retag_later()
    def detach(self,*_):
        self.dead=True;self.hub.members.discard(self);self.callback=None;self.widget=None
    def sync(self):
        if self.dead:return
        value=bool(self.eligible and self.hub.active)
        if not value or not self.hub.optics_v6:
            from optics_v6 import clear
            clear(self.widget,self.hub.display)
        if value==self.active:return
        self.active=value
        if self.callback:self.callback(value)
        self.widget.update()
    def retag_later(self):
        if self.queued or self.dead:return
        self.queued=True;QTimer.singleShot(0,self.retag)
    def retag(self):
        self.queued=False
        if self.dead:return
        w=self.widget
        # Do not force a native surface for hidden/offscreen applications.
        if self.hub.display is None or not w.testAttribute(Qt.WidgetAttribute.WA_WState_Created):
            self.eligible=False;self.sync();return
        xid=int(w.effectiveWinId() or 0)
        private=bool(w.property("vetraPrivatePreview") or w.property("vetraNoGlass"))
        allowed=bool(xid and w.isWindow() and not private)
        if xid!=self.xid or allowed!=self.eligible:
            if self.xid and self.eligible:self.hub.tag_window(self.xid,False)
            self.xid=xid;self.eligible=self.hub.tag_window(xid,True) if allowed else False
        self.sync()
    def eventFilter(self,obj,ev):
        typ=ev.type()
        if typ in (QEvent.Type.WinIdChange,QEvent.Type.Show):self.retag_later()
        elif typ==QEvent.Type.DynamicPropertyChange and bytes(ev.propertyName()) in (b"vetraPrivatePreview",b"vetraNoGlass"):
            self.retag()
        return False

def attach_surface(widget,on_change=None):
    """Call once for an ARGB top-level; defaults opaque until compositor verifies."""
    existing=getattr(widget,"_vetra_live_material_subscription",None)
    if existing is not None:return existing
    app=QApplication.instance()
    hub=getattr(app,"_vetra_glass_hub",None)
    if hub is None:hub=_Hub(app);app._vetra_glass_hub=hub
    sub=Surface(widget,hub,on_change);widget._vetra_live_material_subscription=sub
    return sub
