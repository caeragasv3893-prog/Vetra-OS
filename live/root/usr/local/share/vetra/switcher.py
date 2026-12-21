"""One focus-neutral switcher, drawn by the shell; the WM alone owns Alt and actual focus."""
from PyQt6.QtCore import Qt,QRectF,QSize,QPoint
from PyQt6.QtGui import QPainter,QPainterPath,QPen,QColor
from PyQt6.QtWidgets import QApplication,QWidget
from Xlib import X,Xatom,error,protocol
from art import icon,paths
from overview import TITLES
from dock_preview import request_window
from window import rounded
from motion import tween
from signal_surface import col,lens
from PyQt6.QtGui import QLinearGradient,QRadialGradient
from PyQt6.QtCore import QPointF

class Switcher(QWidget):
    def __init__(self,display,root,atom,locked=lambda:False):
        f=Qt.WindowType
        super().__init__(None,f.BypassWindowManagerHint|f.Tool|f.FramelessWindowHint|f.WindowDoesNotAcceptFocus)
        self.setAttribute(Qt.WidgetAttribute.WA_ShowWithoutActivating); self.setFocusPolicy(Qt.FocusPolicy.NoFocus)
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
        cols=max(1,min(3,(g.width()-22)//167,len(members)))
        rows=2 if g.height()>=395 else 1
        span=cols*rows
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
                                self.images[i]=pix; self.update()
                        request_window(self,wid,pid,arrived)
                except (error.XError,UnicodeError,TypeError,IndexError): pass
        width=min(g.width()-8,cols*190+28); ch=min(140,max(80,(g.height()-100)//rows))
        self.gh=ch
        self.setFixedSize(width,15+ch*((len(page)+cols-1)//cols)+32)
        self.move(g.center()-QPoint(self.width()//2,self.height()//2)); rounded(self,21)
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
    def paintEvent(self,e):
        p=QPainter(self); p.setRenderHints(QPainter.RenderHint.Antialiasing|QPainter.RenderHint.SmoothPixmapTransform)
        dark=self.palette().windowText().color().lightness()>145
        if dark: bg,base,fg,hover,tint,muted="#0b0b0f","#111119","#f2f1f7","#19191f","#25242f","#acabb7"
        else: bg,base,fg,hover,tint,muted="#fafafd","#f1f1f7","#1c1c25","#e5e5ee","#dedeea","#5b5c6e"
        shell=QRectF(self.rect()).adjusted(.55,.55,-.55,-.55)
        path=QPainterPath(); path.addRoundedRect(shell,21,21)
        p.setClipPath(path); p.fillRect(shell,QColor(bg))
        halo=QRadialGradient(QPointF(shell.left()+22,shell.top()-30),shell.width()*.56)
        halo.setColorAt(0,col("#8c86db",34 if dark else 24)); halo.setColorAt(1,col("#8c86db",0))
        p.fillRect(shell,halo); p.setClipping(False); p.setBrush(Qt.BrushStyle.NoBrush); p.setPen(QPen(col(muted,72),1)); p.drawPath(path)
        def txt(rect,s,size,color,bold=False):
            f=self.font(); f.setPointSizeF(size); f.setBold(bold); p.setFont(f); p.setPen(QColor(color))
            text=p.fontMetrics().elidedText(s,Qt.TextElideMode.ElideRight,int(rect.width()))
            p.drawText(rect,Qt.AlignmentFlag.AlignLeft|Qt.AlignmentFlag.AlignVCenter,text)
        self.cards=[]
        if not self.members: p.end(); return
        width=(self.width()-24)/self.columns
        for n,i in enumerate(self.pageids):
            r=QRectF(12+n%self.columns*width,12+n//self.columns*self.gh,width-6,self.gh-5); self.cards.append((r,i))
            active=i==self.selected
            border=col("#ecebf7" if dark else "#393546",153 if active else 0)
            p.setBrush(QColor(tint) if active else Qt.BrushStyle.NoBrush); p.setPen(QPen(border,1.1))
            p.drawRoundedRect(r,12,12)
            title,key,space,hidden=self.meta.get(i,("Janela","tasks","",False))
            slot=r.adjusted(4,4,-4,-43); clip=QPainterPath(); clip.addRoundedRect(slot,9,9)
            p.save(); p.setClipPath(clip)
            if i in self.images: p.fillRect(slot,QColor(base))
            if i in self.images:
                image=self.images[i]; sz=image.size().scaled(slot.size().toSize(),Qt.AspectRatioMode.KeepAspectRatio)
                dest=QRectF(0,0,sz.width(),sz.height()); dest.moveCenter(slot.center())
                p.drawPixmap(dest,image,QRectF(image.rect()))
            else:
                # If unavailable or minimized, show its actual identity, not a fake thumbnail.
                size=min(42,max(12,int(slot.height()-8))); target=QRectF(0,0,size,size)
                target.moveCenter(slot.center()); icon(key,True).paint(p,target.toRect())
            p.restore()
            split=title.split(" · ",1); caption=split[-1]
            context=(" · ".join((split[0],space)) if len(split)==2 else space)+(" · minimizada" if hidden else "")
            txt(QRectF(r.left()+11,r.bottom()-41,r.width()-20,21),caption,10.5,fg,True)
            txt(QRectF(r.left()+11,r.bottom()-22,r.width()-20,17),context,8.5,muted)
        # A soft optical index glides along the shelf independently of keyboard focus.
        if self.pageids and self.markerTarget is not None:
            marker=min(len(self.pageids)-1,max(0.,self.marker)); row=self.markerTarget//self.columns
            x=12+(marker%self.columns+.5)*width
            y=12+row*self.gh+self.gh-4
            p.setPen(Qt.PenStyle.NoPen)
            p.setBrush(col("#b4adff" if dark else "#655a91",188)); p.drawRoundedRect(QRectF(x-13,y-1.6,26,2),1,1)
        txt(QRectF(18,self.height()-29,self.width()-100,20),"Solta Alt para mudar.",8.5,muted)
        txt(QRectF(self.width()-54,self.height()-29,46,20),f"{self.members.index(self.selected)+1} / {len(self.members)}",8.5,muted)
        p.end()
    def mouseReleaseEvent(self,e):
        if e.button()==Qt.MouseButton.LeftButton:
            for rect,wid in self.cards:
                if rect.contains(e.position()):
                    msg=protocol.event.ClientMessage(window=self.root,client_type=self.atom("_VETRA_SWITCH_PICK"),data=(32,[wid,0,0,0,0]))
                    self.root.send_event(msg,event_mask=X.SubstructureRedirectMask); self.display.flush(); break
