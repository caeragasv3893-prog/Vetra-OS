"""One focus-neutral switcher, drawn by the shell; the WM alone owns Alt and actual focus."""
from PyQt6.QtCore import Qt,QRectF,QSize,QPoint
from PyQt6.QtGui import QPainter,QPainterPath,QPen,QColor
from PyQt6.QtWidgets import QApplication,QWidget
from Xlib import X,Xatom,error,protocol
from art import icon,paths
from overview import TITLES
from dock_preview import request_window
import shell_shape
from motion import tween
from signal_surface import col

class Switcher(QWidget):
    def __init__(self,display,root,atom,locked=lambda:False):
        f=Qt.WindowType
        super().__init__(None,f.BypassWindowManagerHint|f.Tool|f.FramelessWindowHint|f.WindowDoesNotAcceptFocus)
        self.setAttribute(Qt.WidgetAttribute.WA_ShowWithoutActivating); self.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground)
        self.setObjectName("vetraWindowSwitcher"); self.display,self.root,self.atom,self.locked=display,root,atom,locked
        self.members=[]; self.images={}; self.meta={}; self.cards=[]; self.pageids=(); self.generation=0; self.marker=0.; self.markerTarget=None
    def sync(self):
        w=self.root.get_property(self.atom("_VETRA_SWITCHER"),Xatom.CARDINAL,0,257)
        v=list(w.value) if w is not None else []
        if len(v)<2 or self.locked():
            self.hide(); self.markerTarget=None; self.members=[]; self.meta={}; self.images={}; self.pageids=(); self.generation+=1
            return
        selected,*members=map(int,v)
        if selected not in members: return
        g=QApplication.primaryScreen().availableGeometry()
        cols=1;rows=max(1,min(6,(g.height()-95)//51));span=rows
        start=members.index(selected)//span*span; page=tuple(members[start:start+span])
        self.columns=cols; self.selected=selected; self.members=members; self.start=start
        page_changed=page!=self.pageids
        if page_changed:
            self.generation+=1; tag=self.generation; self.pageids=page; self.images={}; self.meta={}
            for wid in page:
                try:
                    win=self.display.create_resource_object("window",wid)
                    def value(name,typ,n):
                        raw=win.get_property(self.atom(name),typ,0,n)
                        return raw.value if raw else []
                    title=bytes(value("_NET_WM_NAME",X.AnyPropertyType,64)).decode("utf8","replace")
                    key=(win.get_wm_class() or ("",))[-1].lower().split(".")[-1].removeprefix("vetra-")
                    if key!="files" and key not in paths: key="tasks"
                    space=int(next(iter(value("_NET_WM_DESKTOP",Xatom.CARDINAL,1)),0)); space=space if 0<=space<len(TITLES) else 0
                    hidden=self.atom("_NET_WM_STATE_HIDDEN") in value("_NET_WM_STATE",Xatom.ATOM,16)
                    self.meta[wid]=(title or key,key,TITLES[space],hidden)
                    pid=int(next(iter(value("_NET_WM_PID",Xatom.CARDINAL,1)),0))
                    if pid and not hidden and win.get_attributes().map_state==X.IsViewable:
                        def arrived(pix,i=wid,generation=tag):
                            if self.generation==generation and self.isVisible() and pix and not pix.isNull():
                                self.images[i]=pix; self.fit(); self.update()
                        request_window(self,wid,pid,arrived)
                except (error.XError,UnicodeError,TypeError,IndexError): pass
        self.fit()
        self.setAccessibleName("Alternar janelas: "+self.meta.get(selected,("Janela",))[0])
        self.root.change_property(self.atom("_VETRA_SWITCHER_COLUMNS"),Xatom.CARDINAL,32,[cols,rows])
        self.display.flush()
        idx=page.index(selected); position=float(idx)
        if self.markerTarget!=idx or page_changed:
            start=self.marker if self.isVisible() and not page_changed else position
            self.markerTarget=idx
            def move(t):
                self.marker=start+(position-start)*t; self.update()
            tween(self,"_markerMotion",145,move)
        self.show(); self.raise_(); self.update()
    def fit(self):
        g=QApplication.primaryScreen().availableGeometry()
        self.hasPreview=self.selected in self.images and g.width()>=580
        self.columnW=min(366,max(120,g.width()-32))
        self.gh=min(51,max(28,(g.height()-95)//max(1,len(self.pageids))))
        width=min(g.width()-8,self.columnW+(min(280,g.width()-self.columnW-24) if self.hasPreview else 0))
        height=56+self.gh*len(self.pageids)
        if self.hasPreview:
            height=max(height,min(205,g.height()-12))
        self.setFixedSize(width,height); self.move(g.center()-QPoint(width//2,height//2));shell_shape.single(self,18)
    def paintEvent(self,e):
        from PyQt6.QtGui import QFont
        p=QPainter(self);p.setRenderHints(QPainter.RenderHint.Antialiasing|QPainter.RenderHint.SmoothPixmapTransform)
        dark=self.palette().windowText().color().lightness()>145
        bg,fg,muted,active=("#101014","#f5f4fa","#adaeba","#2a2932") if dark else ("#f8f8fb","#23212a","#606272","#e4e3eb")
        rect=QRectF(self.rect()).adjusted(.6,.6,-.6,-.6);frame=QPainterPath();frame.addRoundedRect(rect,18,18)
        shell_shape.single(self,18);shell_shape.clear(p,self,bg)
        p.setPen(Qt.PenStyle.NoPen);p.setBrush(QColor(bg));p.drawPath(frame);self.cards=[]
        if not self.members:p.end();return
        def txt(rect,s,pt,color,weight=QFont.Weight.Normal,align=Qt.AlignmentFlag.AlignLeft):
            f=QFont(self.font());f.setPointSizeF(pt);f.setWeight(weight);p.setFont(f);p.setPen(QColor(color))
            text=p.fontMetrics().elidedText(s,Qt.TextElideMode.ElideRight,max(1,int(rect.width())))
            p.drawText(rect,align|Qt.AlignmentFlag.AlignVCenter,text)
        if self.hasPreview:
            # Only real, opt-in window surface pixels appear here; never draw a stand-in.
            bounds=QRectF(self.columnW+7,10,self.width()-self.columnW-18,self.height()-20)
            raw=self.images[self.selected]; size=raw.size().scaled(bounds.size().toSize(),Qt.AspectRatioMode.KeepAspectRatio)
            # Do not enlarge source pixels above their logical dimensions.
            if size.width()>raw.width():size=raw.size()
            dest=QRectF(0,0,size.width(),size.height());dest.moveCenter(bounds.center());clip=QPainterPath();clip.addRoundedRect(dest,7,7)
            p.save();p.setClipPath(clip);p.drawPixmap(dest,raw,QRectF(raw.rect()));p.restore()
            p.setPen(QPen(col(muted,62),1));p.drawLine(self.columnW,16,self.columnW,self.height()-16)
        # One continuous reading order, whether or not a content preview exists.
        txt(QRectF(16,6,self.columnW-60,22),"ALTERNAR",8.1,muted,QFont.Weight.DemiBold)
        txt(QRectF(self.columnW-52,6,36,22),f"{self.members.index(self.selected)+1}/{len(self.members)}",8.5,muted,align=Qt.AlignmentFlag.AlignRight)
        for n,i in enumerate(self.pageids):
            r=QRectF(8,31+n*self.gh,self.columnW-16,self.gh-2);self.cards.append((r,i))
            if i==self.selected:
                p.setPen(Qt.PenStyle.NoPen);p.setBrush(QColor(active));p.drawRoundedRect(r,9,9)
            # Marker moves with keyboard without ever changing the real focus.
            title,key,space,hidden=self.meta.get(i,("Janela","tasks","",False))
            icon(key,True).paint(p,QRectF(r.left()+11,r.center().y()-14,28,28).toRect())
            parts=title.split(" · ",1); context=(parts[0]+"   ·   " if len(parts)>1 else "")+space
            if hidden:context+="   ·   minimizada"
            txt(QRectF(r.left()+49,r.top()+2,r.width()-60,r.height()*.51),parts[-1],11,fg,QFont.Weight.DemiBold)
            txt(QRectF(r.left()+49,r.top()+r.height()*.51,r.width()-60,r.height()*.45),context,8.5,muted)
        if self.pageids and self.markerTarget is not None:
            marker=min(len(self.pageids)-1,max(0.,self.marker));y=31+(marker+.5)*self.gh
            p.setPen(Qt.PenStyle.NoPen);p.setBrush(QColor(fg));p.drawRoundedRect(QRectF(4,y-6,2,12),1,1)
        txt(QRectF(16,self.height()-22,self.columnW-32,15),"Solta Alt para mudar",8,muted)
        p.end()
    def mouseReleaseEvent(self,e):
        if e.button()==Qt.MouseButton.LeftButton:
            for rect,wid in self.cards:
                if rect.contains(e.position()):
                    msg=protocol.event.ClientMessage(window=self.root,client_type=self.atom("_VETRA_SWITCH_PICK"),data=(32,[wid,0,0,0,0]))
                    self.root.send_event(msg,event_mask=X.SubstructureRedirectMask); self.display.flush(); break
