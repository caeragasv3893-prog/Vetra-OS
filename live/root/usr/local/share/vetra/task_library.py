"""Task view powered by the real EWMH client list and workspace manager."""
from PyQt6.QtCore import Qt,QTimer,QSocketNotifier,QSize,QRectF
from PyQt6.QtGui import QPainter,QColor
from PyQt6.QtWidgets import QVBoxLayout,QHBoxLayout,QWidget,QLabel,QPushButton,QFrame,QListWidget,QListWidgetItem,QMenu,QStyledItemDelegate,QStyle
from Xlib import X,Xatom,display,error,protocol
from art import icon,paths
from overview import TITLES,wallpaper,preview
from data import prefs
from pathlib import Path
from signal_surface import lens,col


class SpaceKey(QPushButton):
    def __init__(self,n,parent):
        super().__init__(parent); self.n=n; self.count=0; self.setCheckable(True); self.setMinimumHeight(57)
        self.setCursor(Qt.CursorShape.PointingHandCursor)
    def paintEvent(self,e):
        p=QPainter(self); p.setRenderHint(QPainter.RenderHint.Antialiasing); r=QRectF(self.rect()).adjusted(.7,.7,-.7,-.7)
        from PyQt6.QtGui import QPainterPath
        dark=self.palette().windowText().color().lightness()>145; selected=self.isChecked()
        fg=self.palette().windowText().color(); muted=QColor(fg); muted.setAlpha(173)
        p.setPen(Qt.PenStyle.NoPen)
        if selected or self.underMouse():
            p.setBrush(col("#ffffff" if dark else "#151322",17 if selected else 9));p.drawRoundedRect(r,8,8)
        chamber=QRectF(7,r.center().y()-14,42,28); clip=QPainterPath(); clip.addRoundedRect(chamber,4,4)
        p.save(); p.setClipPath(clip); p.fillRect(chamber,col("#1d1d24"))
        pix=getattr(self,"image",None)
        if pix and not pix.isNull():
            size=pix.size().scaled(chamber.size().toSize(),Qt.AspectRatioMode.KeepAspectRatioByExpanding)
            dest=QRectF(0,0,size.width(),size.height());dest.moveCenter(chamber.center());p.setRenderHint(QPainter.RenderHint.SmoothPixmapTransform)
            p.drawPixmap(dest,pix,QRectF(pix.rect()))
        p.restore()
        f=self.font(); f.setPointSizeF(10.5); f.setBold(selected); p.setFont(f); p.setPen(fg)
        p.drawText(r.adjusted(57,3,-4,-18),Qt.AlignmentFlag.AlignLeft|Qt.AlignmentFlag.AlignVCenter,TITLES[self.n])
        f.setPointSizeF(8.5);f.setBold(False);p.setFont(f);p.setPen(muted)
        p.drawText(r.adjusted(57,23,-4,-3),Qt.AlignmentFlag.AlignLeft|Qt.AlignmentFlag.AlignVCenter,str(self.count)+(" janela" if self.count==1 else " janelas"));p.end()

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
        outer=QHBoxLayout(self); outer.setContentsMargins(0,0,0,0); outer.setSpacing(14)
        self.navPane=QFrame(); self.navPane.setFixedWidth(161)
        nav=QVBoxLayout(self.navPane); nav.setContentsMargins(2,12,2,6); nav.setSpacing(7)
        section=QLabel("AMBIENTES"); section.setStyleSheet("font-size:8pt;letter-spacing:1px;font-weight:600;"); nav.addWidget(section); nav.addSpacing(9)
        self.places=[]
        for i,name in enumerate(TITLES):
            b=SpaceKey(i,self.navPane); b.setAccessibleName("Mudar para "+name); b.setToolTip(f"Abrir {name}  ·  Super+{i+1}")
            b.clicked.connect(lambda _,n=i:self.send(self.root,"_NET_CURRENT_DESKTOP",n))
            self.places.append(b); nav.addWidget(b)
        nav.addStretch(); outer.addWidget(self.navPane)
        self.reading=QFrame(); self.reading.setObjectName("vetraTaskReading"); outer.addWidget(self.reading,1)
        v=QVBoxLayout(self.reading); v.setContentsMargins(14,14,14,10); v.setSpacing(8)
        title=QLabel("Janelas"); title.setObjectName("pageTitle"); v.addWidget(title)
        self.status=QLabel(); self.status.setObjectName("hint"); v.addWidget(self.status)
        self.items=QListWidget(); self.items.setStyleSheet("QListWidget{background:transparent;border:0;padding:0;outline:0;}"); self.items.setItemDelegate(TaskRow(self.items)); self.items.setMouseTracking(True); self.items.setAccessibleName("Janelas em todos os ambientes"); self.items.setIconSize(QSize(26,26)); v.addWidget(self.items,1)
        footer=QHBoxLayout(); v.addLayout(footer)
        self.showWin=QPushButton("Mudar para janela"); self.showWin.setObjectName("primary"); self.showWin.clicked.connect(self.activate)
        self.move=QPushButton("Mover para…"); self.move.clicked.connect(self.choose); footer.addWidget(self.showWin); footer.addWidget(self.move); footer.addStretch()
        self.items.currentItemChanged.connect(self.selected); self.items.itemActivated.connect(lambda *_:self.activate())
        self.root.change_attributes(event_mask=X.PropertyChangeMask)
        self.wakeup=QTimer(self); self.wakeup.setSingleShot(True); self.wakeup.timeout.connect(self.refresh)
        self.watch=QSocketNotifier(self.d.fileno(),QSocketNotifier.Type.Read,self); self.watch.activated.connect(self.events)
        self.surfaceTimer=QTimer(self); self.surfaceTimer.timeout.connect(self.styleSurface); self.surfaceTimer.start(1000); self.lastDark=None; self.styleSurface(); self.refresh()
        self.destroyed.connect(lambda *_,watch=self.watch,d=self.d:(watch.setEnabled(False),d.close()))
    def resizeEvent(self,e):
        super().resizeEvent(e); self.navPane.setFixedWidth(134 if self.width()<590 else 161)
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
        for i,b in enumerate(self.places): b.setChecked(i==active)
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
                w.change_attributes(event_mask=X.PropertyChangeMask,onerror=lambda *_:True)
                rows.append((wid,title,key,location,self.atom("_NET_WM_STATE_HIDDEN") in states))
            except (error.XError,IndexError,TypeError): continue
        self.d.flush()
        for n,b in enumerate(self.places):
            c=sum(r[3]==n for r in rows)
            if b.count!=c: b.count=c; b.update()
        self.status.setText(f"{len(rows)} "+("janela" if len(rows)==1 else "janelas")+"  ·  Alt+Tab para alternar")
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
            changed |= e.type==X.PropertyNotify and e.atom in fields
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
