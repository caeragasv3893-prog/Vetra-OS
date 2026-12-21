"""Task view powered by the real EWMH client list and workspace manager."""
from PyQt6.QtCore import Qt,QTimer,QSocketNotifier,QSize,QRectF,QPoint
from PyQt6.QtGui import QPainter,QColor
from PyQt6.QtWidgets import QVBoxLayout,QHBoxLayout,QWidget,QLabel,QPushButton,QFrame,QListWidget,QListWidgetItem,QMenu,QStyledItemDelegate,QStyle
from Xlib import X,Xatom,display,error,protocol
from art import icon,paths
from overview import TITLES,wallpaper,preview
from data import prefs
from pathlib import Path
from signal_surface import lens,col


class SpaceKey(QPushButton):
    """A miniature map of the real workspace geometry, not a screengrab."""
    def __init__(self,n,parent):
        super().__init__(parent); self.n=n; self.count=0; self.maps=[]; self.current=False
        self.setCheckable(True); self.setMinimumHeight(113); self.setMinimumWidth(30)
        self.setCursor(Qt.CursorShape.PointingHandCursor)
    def paintEvent(self,e):
        from PyQt6.QtGui import QPainterPath,QPen,QFont
        p=QPainter(self);p.setRenderHints(QPainter.RenderHint.Antialiasing|QPainter.RenderHint.SmoothPixmapTransform)
        r=QRectF(self.rect()).adjusted(3,3,-3,-3); picture=r.adjusted(0,0,0,-36)
        clip=QPainterPath();clip.addRoundedRect(picture,9,9)
        p.save();p.setClipPath(clip);p.fillRect(picture,col("#191a22")); pix=getattr(self,"image",None)
        if pix and not pix.isNull():
            size=pix.size().scaled(picture.size().toSize(),Qt.AspectRatioMode.KeepAspectRatioByExpanding)
            dest=QRectF(0,0,size.width(),size.height());dest.moveCenter(picture.center());p.drawPixmap(dest,pix,QRectF(pix.rect()))
        # Scale actual X11 geometries by monitor proportions. Hidden clients are not visible in the map.
        safe=picture.adjusted(6,5,-6,-5)
        for rx,ry,rw,rh in self.maps:
            box=QRectF(safe.left()+rx*safe.width(),safe.top()+ry*safe.height(),rw*safe.width(),rh*safe.height()).intersected(safe)
            if box.width()<3 or box.height()<3:continue
            p.setPen(QPen(col("#fff",158),.7));p.setBrush(col("#161622",158));p.drawRoundedRect(box,2,2)
            p.setPen(QPen(col("#fff",110),.7));p.drawLine(box.topLeft().toPoint()+QPoint(2,3),box.topRight().toPoint()+QPoint(-2,3))
        p.restore()
        fg=self.palette().windowText().color(); muted=QColor(fg);muted.setAlpha(174)
        if self.isChecked() or self.hasFocus() or self.underMouse():
            p.setBrush(Qt.BrushStyle.NoBrush);p.setPen(QPen(fg if self.hasFocus() else muted,1.3));p.drawRoundedRect(picture.adjusted(-1,-1,1,1),10,10)
        label=f"{self.n+1:02d}";f=QFont(self.font());f.setPointSizeF(8);p.setFont(f);p.setPen(muted)
        p.drawText(r.adjusted(1,picture.height(),0,0),Qt.AlignmentFlag.AlignLeft|Qt.AlignmentFlag.AlignVCenter,label)
        f.setPointSizeF(10.2);f.setWeight(QFont.Weight.DemiBold);p.setFont(f);p.setPen(fg)
        lane=r.adjusted(25,picture.height(),-18,0); p.drawText(lane,Qt.AlignmentFlag.AlignLeft|Qt.AlignmentFlag.AlignVCenter,p.fontMetrics().elidedText(TITLES[self.n],Qt.TextElideMode.ElideRight,int(lane.width())))
        f.setPointSizeF(8.5);p.setFont(f);p.setPen(muted);p.drawText(r.adjusted(0,picture.height(),-2,0),Qt.AlignmentFlag.AlignRight|Qt.AlignmentFlag.AlignVCenter,str(self.count));p.end()

class TaskRow(QStyledItemDelegate):
    def paint(self,p,option,index):
        row=index.data(Qt.ItemDataRole.UserRole+1)
        if not row: return
        _,title,key,space,hidden=row; r=QRectF(option.rect).adjusted(3,2,-3,-2)
        pal=option.palette; fg=pal.windowText().color(); muted=QColor(fg); muted.setAlpha(174)
        p.save(); p.setRenderHint(QPainter.RenderHint.Antialiasing); p.setPen(Qt.PenStyle.NoPen)
        if option.state&(QStyle.StateFlag.State_Selected|QStyle.StateFlag.State_MouseOver):
            p.setBrush(pal.alternateBase()); p.drawRoundedRect(r,9,9)
        icon(key,True).paint(p,QRectF(r.left()+11,r.center().y()-14,28,28).toRect())
        f=option.font; f.setPointSizeF(10); f.setBold(True); p.setFont(f); p.setPen(fg)
        lane=r.adjusted(51,0,-12,0); lane.setHeight(r.height()*.59)
        p.drawText(lane,Qt.AlignmentFlag.AlignBottom|Qt.AlignmentFlag.AlignLeft,p.fontMetrics().elidedText(title,Qt.TextElideMode.ElideRight,int(lane.width())))
        f.setBold(False); f.setPointSizeF(8.5); p.setFont(f); p.setPen(muted)
        lane.moveTop(lane.bottom()+1)
        p.drawText(lane,Qt.AlignmentFlag.AlignTop|Qt.AlignmentFlag.AlignLeft,TITLES[space]+("  ·  minimizada" if hidden else ""))
        p.restore()

class TaskLibrary(QWidget):
    def __init__(self,parent):
        super().__init__(parent)
        self.d=display.Display(); self.root=self.d.screen().root; self.atoms={}; self.ids={}; self.last=None
        self.scope=None; self.activeSpace=0
        outer=QVBoxLayout(self);outer.setContentsMargins(15,9,15,12);outer.setSpacing(6)
        top=QHBoxLayout();outer.addLayout(top)
        title=QLabel("Ambientes");title.setStyleSheet("font-size:21pt;font-weight:600;");top.addWidget(title);top.addStretch()
        self.jump=QPushButton("Abrir ambiente"); self.jump.clicked.connect(self.openSpace);top.addWidget(self.jump)
        self.places=[]; self.navPane=QWidget();nav=QHBoxLayout(self.navPane);nav.setContentsMargins(0,1,0,0);nav.setSpacing(8)
        outer.addWidget(self.navPane)
        for i,name in enumerate(TITLES):
            b=SpaceKey(i,self.navPane); b.setAccessibleName("Filtrar janelas: "+name)
            b.setToolTip(f"Mostrar as janelas de {name}");b.clicked.connect(lambda _,n=i:self.setScope(n))
            self.places.append(b);nav.addWidget(b,1)
        self.reading=QFrame();self.reading.setObjectName("vetraTaskReading");outer.addWidget(self.reading,1)
        v=QVBoxLayout(self.reading);v.setContentsMargins(0,7,0,0);v.setSpacing(5)
        head=QHBoxLayout();v.addLayout(head);self.heading=QLabel("Janelas");self.heading.setStyleSheet("font-size:13pt;font-weight:600;");head.addWidget(self.heading)
        self.clear=QPushButton("Ver todas");self.clear.setAccessibleName("Mostrar janelas em todos os ambientes");self.clear.clicked.connect(lambda:self.setScope(None));head.addWidget(self.clear)
        head.addStretch();self.showWin=QPushButton("Ativar");self.showWin.setAccessibleName("Ativar a janela selecionada");self.showWin.clicked.connect(self.activate)
        self.move=QPushButton("Mover…");self.move.setAccessibleName("Mover janela para outro ambiente");self.move.clicked.connect(self.choose)
        head.addWidget(self.showWin);head.addWidget(self.move)
        self.items=QListWidget();self.items.setStyleSheet("QListWidget{background:transparent;border:0;padding:0;outline:0;}")
        self.items.setItemDelegate(TaskRow(self.items));self.items.setMouseTracking(True);self.items.setAccessibleName("Janelas");v.addWidget(self.items,1)
        self.status=QLabel();self.status.setObjectName("hint");v.addWidget(self.status)
        self.items.currentItemChanged.connect(self.selected); self.items.itemActivated.connect(lambda *_:self.activate())
        self.root.change_attributes(event_mask=X.PropertyChangeMask)
        self.wakeup=QTimer(self); self.wakeup.setSingleShot(True); self.wakeup.timeout.connect(self.refresh)
        self.watch=QSocketNotifier(self.d.fileno(),QSocketNotifier.Type.Read,self); self.watch.activated.connect(self.events)
        self.surfaceTimer=QTimer(self); self.surfaceTimer.timeout.connect(self.styleSurface); self.surfaceTimer.start(1000); self.lastDark=None; self.styleSurface(); self.refresh()
        self.destroyed.connect(lambda *_,watch=self.watch,d=self.d:(watch.setEnabled(False),d.close()))
    def setScope(self,space):
        self.scope=space if self.scope!=space else None; self.last=None; self.refresh()
    def openSpace(self):
        if self.scope is not None:self.send(self.root,"_NET_CURRENT_DESKTOP",self.scope)
    def styleSurface(self):
        dark=self.palette().windowText().color().lightness()>145
        cfg=prefs(); key=(dark,cfg.get("theme"),cfg.get("wall"))
        if key==self.lastDark: return
        self.lastDark=key; self.reading.setStyleSheet("QFrame#vetraTaskReading{background:transparent;border:0;}")
        for i,b in enumerate(self.places):
            path=wallpaper(cfg,i)
            try: stamp=Path(path).stat().st_mtime_ns
            except OSError: stamp=0
            b.image=preview(path,stamp); b.update()
    def atom(self,k):
        if k not in self.atoms: self.atoms[k]=self.d.intern_atom(k)
        return self.atoms[k]
    def get(self,w,k,typ,count):
        p=w.get_property(self.atom(k),typ,0,count)
        return list(p.value) if p is not None else []
    def send(self,w,k,value):
        e=protocol.event.ClientMessage(window=w,client_type=self.atom(k),data=(32,[value,0,0,0,0]))
        self.root.send_event(e,event_mask=X.SubstructureRedirectMask|X.SubstructureNotifyMask); self.d.flush()
    def refresh(self):
        own=int(self.window().winId()); active=next(iter(self.get(self.root,"_NET_CURRENT_DESKTOP",Xatom.CARDINAL,1)),0)
        self.activeSpace=active; self.jump.setVisible(self.scope is not None and self.scope!=active)
        self.clear.setVisible(self.scope is not None); self.heading.setText("Janelas" if self.scope is None else TITLES[self.scope]+"  /  Janelas")
        for i,b in enumerate(self.places): b.setChecked(self.scope==i); b.current=active==i
        screen=self.d.screen(); sw,sh=max(1,screen.width_in_pixels),max(1,screen.height_in_pixels); regions=[[] for _ in TITLES]
        rows=[]
        for wid in reversed(self.get(self.root,"_NET_CLIENT_LIST_STACKING",Xatom.WINDOW,256)):
            if wid==own: continue
            w=self.d.create_resource_object("window",wid)
            try:
                typ=self.get(w,"_NET_WM_WINDOW_TYPE",Xatom.ATOM,12)
                if typ and not any(self.atom(i) in typ for i in ("_NET_WM_WINDOW_TYPE_NORMAL","_NET_WM_WINDOW_TYPE_DIALOG")): continue
                states=self.get(w,"_NET_WM_STATE",Xatom.ATOM,16)
                if self.atom("_NET_WM_STATE_SKIP_TASKBAR") in states: continue
                cls=(w.get_wm_class() or ("",))[-1].lower().split(".")[-1].removeprefix("vetra-")
                if not cls or cls in ("shell","tasks"): continue
                key=cls if cls=="files" or cls in paths else "tasks"
                location=next(iter(self.get(w,"_NET_WM_DESKTOP",Xatom.CARDINAL,1)),0)
                if location not in range(len(TITLES)): continue
                title=bytes(self.get(w,"_NET_WM_NAME",X.AnyPropertyType,96)).decode("utf8","replace") or cls
                w.change_attributes(event_mask=X.PropertyChangeMask|X.StructureNotifyMask,onerror=lambda *_:True)
                hidden=self.atom("_NET_WM_STATE_HIDDEN") in states
                rows.append((wid,title,key,location,hidden))
                if not hidden:
                    g=w.get_geometry(); xy=self.root.translate_coords(w,0,0); regions[location].append((xy.x/sw,xy.y/sh,g.width/sw,g.height/sh))
            except (error.XError,IndexError,TypeError): continue
        self.d.flush()
        for n,b in enumerate(self.places):
            c=sum(r[3]==n for r in rows)
            maps=list(reversed(regions[n]))
            if b.count!=c or b.maps!=maps:b.count=c;b.maps=maps;b.update()
            b.setAccessibleDescription(f"{c} janelas"+("; ambiente atual" if n==active else ""))
        if self.scope is not None: rows=[r for r in rows if r[3]==self.scope]
        self.status.setText((f"{len(rows)} "+("janela" if len(rows)==1 else "janelas")+"   ·   Ambiente atual: "+TITLES[active]) if rows else "Não há janelas neste ambiente.")
        if rows==self.last: return
        selected=self.selection(); self.last=rows; self.ids={r[0]:r for r in rows}
        self.items.blockSignals(True); self.items.clear(); cur=None
        for wid,title,key,location,hidden in rows:
            item=QListWidgetItem(title+"  ·  "+TITLES[location]); item.setData(Qt.ItemDataRole.UserRole+1,(wid,title,key,location,hidden))
            item.setSizeHint(QSize(0,51)); item.setData(Qt.ItemDataRole.UserRole,wid); self.items.addItem(item)
            if selected==wid: cur=item
        if cur: self.items.setCurrentItem(cur)
        elif rows: self.items.setCurrentRow(0)
        self.items.blockSignals(False); self.selected()
    def events(self,*_):
        fields={self.atom(k) for k in ("_NET_WM_NAME","_NET_WM_STATE","_NET_CLIENT_LIST_STACKING","_NET_CURRENT_DESKTOP","_NET_WM_DESKTOP")}
        changed=False
        while self.d.pending_events():
            e=self.d.next_event()
            changed |= (e.type==X.PropertyNotify and e.atom in fields) or e.type==X.ConfigureNotify
        if changed and not self.wakeup.isActive(): self.wakeup.start(80)
    def selection(self):
        item=self.items.currentItem()
        return item.data(Qt.ItemDataRole.UserRole) if item else None
    def selected(self,*_):
        ok=self.selection() in self.ids; self.showWin.setEnabled(ok); self.move.setEnabled(ok)
    def activate(self):
        wid=self.selection()
        if wid in self.ids:
            self.send(self.d.create_resource_object("window",wid),"_NET_ACTIVE_WINDOW",2)
    def choose(self):
        wid=self.selection()
        if wid not in self.ids: return
        menu=QMenu(self)
        for n,title in enumerate(TITLES):
            a=menu.addAction(title,lambda checked=False,n=n:self.send(self.d.create_resource_object("window",wid),"_NET_WM_DESKTOP",n))
            a.setEnabled(n!=self.ids[wid][3])
        menu.exec(self.move.mapToGlobal(self.move.rect().bottomLeft())); menu.deleteLater()
