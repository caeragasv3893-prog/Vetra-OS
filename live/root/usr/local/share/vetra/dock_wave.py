"""Pointer-centred optical magnification. Native buttons remain real hit targets."""
import math
from time import monotonic
import shell_shape
from PyQt6.QtCore import QEvent,QObject,QPoint,QRect,QRectF,Qt,QTimer
from PyQt6.QtGui import QCursor,QPainterPath,QRegion
from PyQt6.QtWidgets import QApplication


def flow(screen_left,screen_width,rest_left,rest_width,slot,pointer,strength):
    """Integral of a Gaussian: local stretch is smooth, positive, and peaks
    under the pointer. Integrating rather than overlaying tiles pushes
    neighbours aside and keeps their left-to-right order. On narrow screens
    one affine fit of the complete row, not item-by-item clipping, preserves it.
    """
    sigma=.97*slot
    power=.73*strength*sigma*math.sqrt(math.pi/2)
    def warp(x):return x+power*math.erf((x-pointer)/(math.sqrt(2)*sigma))
    a,b=warp(rest_left),warp(rest_left+rest_width)
    lo,hi=screen_left+3,screen_left+screen_width-3
    scale=min(1.,(hi-lo)/max(1.,b-a))
    start=max(lo,min(hi-(b-a)*scale,pointer+(a-pointer)*scale))
    return lambda x:start+(warp(x)-a)*scale


def round_region(rect,r):
    path=QPainterPath();path.addRoundedRect(QRectF(rect),r,r)
    return QRegion(path.toFillPolygon().toPolygon())


class DockWave(QObject):
    def __init__(self,panel):
        super().__init__(panel)
        self.panel=panel;self.items=[];self.strength=self.target=0.;self.enabled=True
        self.x=self.aim=0.;self.base=None;self.shelf=QRect();self.aperture=QRegion()
        self.timer=QTimer(self);self.timer.setTimerType(Qt.TimerType.PreciseTimer)
        self.timer.setInterval(16);self.timer.timeout.connect(self.advance)
        self.pending=False;self.previous=monotonic();self.lastshape=None
        panel.setMouseTracking(True);panel.installEventFilter(self)

    def preferences(self,cfg):
        on=bool(cfg.get("dock_magnify",True) and not cfg.get("still",False))
        if self.enabled==on:return
        self.enabled=on
        if not on:
            self.timer.stop();self.strength=self.target=0.;self.layout()
        else:self.follow()

    def assign(self,items,slot,height,r,align,divider):
        for item in self.items:
            if item not in items:item.removeEventFilter(self)
        self.items=list(items);self.slot=slot;self.baseheight=height;self.screen=QRect(r);self.divider=divider
        for item in self.items:
            item.setMouseTracking(True);item.installEventFilter(self)
            item.setMinimumSize(0,0);item.setMaximumSize(16777215,16777215)
        self.starts=[];x=8;self.divx=0
        for i,_ in enumerate(items):
            if i==len(items)-1:self.divx=x+3;x+=9
            self.starts.append(x);x+=slot+2
        w=x-2+8;left=r.left()+8 if align=="left" else r.left()+(r.width()-w)//2
        self.base=QRect(left,r.bottom()+1-height-4,w,height)
        self.layout()

    def eventFilter(self,obj,ev):
        typ=ev.type()
        if typ==QEvent.Type.MouseMove:
            self.follow(ev.globalPosition().toPoint())
        elif typ in (QEvent.Type.Enter,QEvent.Type.Leave) and not self.pending:
            self.pending=True;QTimer.singleShot(0,self.deferred)
        return False

    def deferred(self):
        self.pending=False;self.follow()

    def anchorAt(self,pos):
        panel=self.panel;local=panel.mapFromGlobal(pos)
        if not (panel.isVisible() and self.aperture.contains(local)) or QApplication.activePopupWidget() or panel.visibility.obscured():return None
        return next((b for b in self.items if b.geometry().contains(local)),None)

    def syncPreview(self,pos):
        if self.panel.peek.isVisible() and self.panel.peek.geometry().contains(pos):return
        item=self.anchorAt(pos)
        if item is not self.panel.peek.pending:self.panel.hover(item)

    def follow(self,point=None):
        if self.base is None:return
        self.syncPreview(point if point is not None else QCursor.pos())
        if not self.enabled:return
        pos=point if point is not None else QCursor.pos()
        here=self.panel.mapFromGlobal(pos)
        over=self.aperture.contains(here) and self.panel.isVisible() and not QApplication.activePopupWidget()
        inspect=self.panel.peek.isVisible() and self.panel.peek.geometry().contains(pos)
        self.target=1. if (over or (inspect and self.strength>.001)) and not self.panel.visibility.obscured() else 0.
        if over:
            self.aim=float(pos.x())
            if self.strength<.001:self.x=self.aim
        if abs(self.target-self.strength)>.001 or (over and abs(self.x-self.aim)>.15):
            if not self.timer.isActive():self.previous=monotonic();self.timer.start()

    def advance(self):
        now=monotonic();dt=min(.05,max(.004,now-self.previous));self.previous=now
        # A monotonic time-based response that reverses without overshoot.
        self.strength+=(self.target-self.strength)*(1-math.exp(-dt/(.043 if self.target else .060)))
        if self.target:self.x+=(self.aim-self.x)*(1-math.exp(-dt/.031))
        if abs(self.target-self.strength)<.006 and (not self.target or abs(self.aim-self.x)<.2):
            self.strength=self.target;self.x=self.aim;self.timer.stop()
        self.layout()

    def layout(self):
        if self.base is None:return
        p=self.panel;old=p.geometry();b=self.base;s=self.slot
        transform=flow(self.screen.x(),self.screen.width(),b.x(),b.width(),s,self.x,self.strength)
        x0=round(transform(b.x()));x1=round(transform(b.x()+b.width()))
        bottom=b.y()+b.height();idle_size=round(s*.77)
        # Shared optical baseline: icons grow upwards, indicators don't jump.
        baseline=round(b.y()+b.height()*.5-1.5+idle_size*.5)
        cells=[];top=b.y()
        for start in self.starts:
            l,r=transform(b.x()+start),transform(b.x()+start+s)
            sz=max(16.,idle_size*(r-l)/s);lift=max(0.,sz-idle_size)*.12
            cx=(l+r)/2;y=round(baseline-sz-lift)
            top=min(top,y-2)
            cells.append((round(l),round(r),cx,sz,y))
        g=QRect(x0,top,max(1,x1-x0),bottom-top)
        self.shelf=QRect(0,b.y()-top,g.width(),b.height())
        # Preserve the existing launch glide when performing the first layout;
        # never let the startup animation fight an actual pointer gesture.
        if self.strength>0 and getattr(p,"_glide",None) and p._glide.state().value:p._glide.stop()
        if g!=old:p.setGeometry(g)
        signature=(shell_shape.active(),self.strength>0,g.size(),self.shelf.y(),tuple((l-x0,r-x0,y-top,round(sz)) for l,r,_,sz,y in cells))
        if signature!=self.lastshape:
            support=round_region(self.shelf,min(30,b.height()*.33))
            shapes=[(QRectF(self.shelf),min(30,b.height()*.33))]
            for btn,(l,r,cx,sz,y) in zip(self.items,cells):
                cell_top=min(b.y()+2,y-2)
                btn.setGeometry(l-x0,cell_top-top,max(1,r-l),bottom-cell_top-2)
                btn.dockInk=QRectF(cx-l-sz*.5,y-cell_top,sz,sz)
                # Clip the invisible headroom to the enlarged icon silhouettes.
                if y<b.y():
                    plate=QRectF(cx-x0-sz*.5-1,y-top-1,sz+2,sz+2);shapes.append((plate,sz*.24));support|=round_region(plate,sz*.24)
                btn.update()
            div=round(transform(b.x()+self.divx))-x0
            self.divider.setGeometry(div,b.y()-top+(b.height()-34)//2,1,34)
            self.aperture=support;self.shapes=shapes;shell_shape.apply(p,shapes);self.lastshape=signature
            p.update()
        self.syncPreview(QCursor.pos())
        if p.peek.isVisible():p.peek.reposition()
