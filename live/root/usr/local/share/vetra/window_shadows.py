"""Keep fallback shadows in step with X11 windows, in the desktop's logical coordinates.

Picom is used for blur only. All managed windows get one event-driven shadow,
including in solid mode: only the old/new footprint is invalidated. No
screen reads, full-window bitmap cache, frame polling or extra shell animations.
"""
from math import floor,ceil
from PyQt6.QtCore import QObject,QSocketNotifier,QTimer,QEvent,QRect
from PyQt6.QtGui import QRegion
from Xlib import X,Xatom,display as xd,error

def bounds(native, origin, scale):
    x,y,w,h=native; ox,oy=origin
    x0=floor((x-ox)/scale);y0=floor((y-oy)/scale)
    return (x0,y0,ceil((x+w-ox)/scale)-x0,ceil((y+h-oy)/scale)-y0)

def extent(box):
    x,y,w,h=box
    return QRect(x-27,y-20,w+54,h+54)

class ShadowTracker(QObject):
    def __init__(self, desktop):
        super().__init__(desktop)
        self.desk=desktop;self.shadow={};self.native={};self.eligible={};self.conn=None;self.scheduled=False
        self.origin=(0,0);self.scale=1.;self.tracked=set();self.rootid=int(desktop.winId())
        try:
            self.conn=d=xd.Display();self.r=d.screen().root
            self.atoms={name:d.intern_atom(name) for name in ('_NET_CLIENT_LIST','_NET_WM_WINDOW_TYPE','_NET_WM_WINDOW_TYPE_NORMAL','_NET_WM_WINDOW_TYPE_DIALOG','_NET_WM_STATE','_NET_WM_STATE_FULLSCREEN','_NET_WM_STATE_MAXIMIZED_VERT','_NET_WM_STATE_MAXIMIZED_HORZ')}
            self.r.change_attributes(event_mask=X.SubstructureNotifyMask|X.PropertyChangeMask)
            d.sync()
            self.socket=QSocketNotifier(d.fileno(),QSocketNotifier.Type.Read,self)
            self.socket.activated.connect(self.drain)
            self.update_mapping();self.membership()
            desktop.installEventFilter(self);desktop.destroyed.connect(self.close)
        except (OSError,ValueError,error.DisplayError,error.XError):self.close()
    def close(self,*_):
        if getattr(self,'socket',None):self.socket.setEnabled(False)
        d,self.conn=self.conn,None
        if d:
            try:d.close()
            except (OSError,error.ConnectionClosedError):pass
    def prop(self,w,name,kind=X.AnyPropertyType):
        p=w.get_full_property(self.atoms[name],kind)
        return list(p.value) if p is not None else []
    def membership(self):
        members=set(self.prop(self.r,'_NET_CLIENT_LIST',Xatom.WINDOW))
        for xid in self.tracked-members:self.native.pop(xid,None);self.eligible.pop(xid,None)
        self.tracked=members
        for xid in members:self.inspect(xid)
        self.commit()
    def inspect(self,xid):
        if xid not in self.tracked:return
        try:
            w=self.conn.create_resource_object('window',xid)
            w.change_attributes(event_mask=X.PropertyChangeMask,onerror=lambda *_:None)
            a=w.get_attributes()
            types=self.prop(w,'_NET_WM_WINDOW_TYPE',Xatom.ATOM);states=self.prop(w,'_NET_WM_STATE',Xatom.ATOM)
            managed_type=not types or bool(set(types)&{self.atoms['_NET_WM_WINDOW_TYPE_NORMAL'],self.atoms['_NET_WM_WINDOW_TYPE_DIALOG']})
            flat=self.atoms['_NET_WM_STATE_FULLSCREEN'] in states or all(self.atoms[n] in states for n in ('_NET_WM_STATE_MAXIMIZED_VERT','_NET_WM_STATE_MAXIMIZED_HORZ'))
            self.eligible[xid]=bool(managed_type and not flat and not a.override_redirect and a.map_state==X.IsViewable)
            if self.eligible[xid]:
                g=w.get_geometry();self.native[xid]=(g.x,g.y,g.width,g.height)
        except (error.BadWindow,error.BadDrawable):
            self.eligible.pop(xid,None);self.native.pop(xid,None)
    def update_mapping(self):
        if not self.conn:return
        try:
            win=self.conn.create_resource_object('window',self.rootid);o=self.r.translate_coords(win,0,0)
            self.origin=(o.x,o.y);self.scale=max(.5,self.desk.devicePixelRatioF())
        except error.XError:pass
    def eventFilter(self,obj,ev):
        if obj is self.desk and ev.type() in (QEvent.Type.Move,QEvent.Type.Resize,QEvent.Type.DevicePixelRatioChange):
            QTimer.singleShot(0,self.remap)
        return False
    def remap(self):
        if self.conn:self.update_mapping();self.commit()
    def commit(self):
        new={key:bounds(v,self.origin,self.scale) for key,v in self.native.items() if self.eligible.get(key)}
        dirty=QRegion()
        for k in set(new)|set(self.shadow):
            a=self.shadow.get(k);b=new.get(k)
            if a==b:continue
            for box in (a,b):
                if box:dirty|=QRegion(extent(box))
        self.shadow=new;self.desk.shadows=list(new.values())
        if not dirty.isEmpty():self.desk.update(dirty)
    def drain(self,*_):
        d=self.conn
        if not d:return
        try:
            rescan=False;changed=set()
            while d.pending_events():
                e=d.next_event();w=getattr(e,'window',None);xid=getattr(w,'id',0);t=e.type
                if t==X.PropertyNotify and xid==self.r.id:
                    rescan|=e.atom==self.atoms['_NET_CLIENT_LIST']
                elif t==X.ConfigureNotify and xid==self.rootid:self.update_mapping()
                elif xid not in self.tracked:continue
                elif t==X.ConfigureNotify and self.eligible.get(xid):
                    self.native[xid]=(e.x,e.y,e.width,e.height)
                elif t in (X.UnmapNotify,X.DestroyNotify):
                    self.native.pop(xid,None);self.eligible.pop(xid,None)
                elif t==X.MapNotify or (t==X.PropertyNotify and e.atom in (self.atoms['_NET_WM_STATE'],self.atoms['_NET_WM_WINDOW_TYPE'])):
                    changed.add(xid)
            if rescan:self.membership()
            else:
                for xid in changed:self.inspect(xid)
                self.commit()
            # Synchronous queries above can pull a batch into python-xlib's
            # internal buffer after the fd was drained. Do not lose that wakeup.
            if d.pending_events() and not self.scheduled:
                self.scheduled=True;QTimer.singleShot(0,self.flush)
        except (error.ConnectionClosedError,OSError):self.close()
        except error.XError:pass
    def flush(self):
        self.scheduled=False;self.drain()
