"""Native notification centre, compact status bell and non-activating banners."""
from datetime import datetime
import time
from PyQt6.QtCore import Qt, QTimer, QSize, QRectF, QDate, QLocale, QEvent
from PyQt6.QtGui import QPainter,QColor,QPen,QFont,QFontMetrics,QKeySequence,QShortcut
from PyQt6.QtWidgets import (QApplication,QWidget,QVBoxLayout,QHBoxLayout,QLabel,QFrame,
    QPushButton,QListWidget,QListWidgetItem,QToolButton,QMenu,QPlainTextEdit,QStyledItemDelegate,QStyle)
from art import icon,cached_icon
from data import prefs,modify
from inbox import local
from window import rounded
from theme import colors
from signal_surface import lens,col,font

PLAIN=Qt.TextFormat.PlainText

def quiet(cfg):
    return cfg.get("quiet",False) or cfg.get("quiet_until",0)>time.time()

def line(value,role=""):
    w=QLabel(); w.setTextFormat(PLAIN); w.setText(value)
    if role: w.setObjectName(role)
    return w

def when(stamp):
    if not stamp: return "Anterior"
    t=datetime.fromtimestamp(stamp)
    return t.strftime("%H:%M" if t.date()==datetime.now().date() else "%d/%m · %H:%M")

def action(title,fn,key=None):
    b=QPushButton(title)
    if key: b.setIcon(icon(key))
    b.clicked.connect(fn)
    return b

class Daymark(QWidget):
    """Small date impression, typeset at device DPI rather than a calendar bitmap."""
    def __init__(self,parent=None):
        super().__init__(parent); self.setFixedSize(72,68)
    def paintEvent(self,event):
        p=QPainter(self); p.setRenderHint(QPainter.RenderHint.Antialiasing); fg=self.palette().windowText().color()
        day=QDate.currentDate(); loc=QLocale(QLocale.Language.Portuguese,QLocale.Country.Portugal)
        muted=QColor(fg); muted.setAlpha(170); p.setPen(muted)
        f=self.font(); f.setPointSizeF(8); f.setWeight(QFont.Weight.DemiBold); p.setFont(f)
        p.drawText(QRectF(1,1,65,16),Qt.AlignmentFlag.AlignCenter,loc.toString(day,"MMM").strip(".").upper()+"  /")
        f.setPointSizeF(31); f.setWeight(QFont.Weight.Light); p.setFont(f); p.setPen(fg)
        p.drawText(QRectF(0,13,65,51),Qt.AlignmentFlag.AlignCenter,str(day.day()))
        p.setPen(QPen(col(fg.name(),46),1)); p.drawLine(71,5,71,62); p.end()

class SignalRail(QWidget):
    """Horizontal filters, not a second navigation sidebar."""
    def __init__(self,parent):
        super().__init__(parent); self.panel=parent; self.number=line("0"); self.number.hide()
        v=QHBoxLayout(self); v.setContentsMargins(0,0,0,0); v.setSpacing(3); self.filters=[]
        for text,unread in (("Tudo",False),("Por ler",True)):
            b=QPushButton(text); b.setCheckable(True); b.setAccessibleName("Mostrar "+text.lower())
            b.clicked.connect(lambda _,f=unread:self.panel.filter(f)); self.filters.append(b); v.addWidget(b)
        v.addStretch(); self.stylekey=None; self.paletteUpdate()
    def paletteUpdate(self):
        dark=self.palette().windowText().color().lightness()>145
        if self.stylekey==dark:return
        self.stylekey=dark
        fg,muted,selected,focus=("#f3f2f7","#b5b4be","#35353e","#c5c0e8") if dark else ("#191b25","#515260","#e3e3ed","#4f437e")
        for b in self.filters:
            b.setStyleSheet(f"QPushButton{{border:1px solid transparent;border-radius:12px;padding:4px 11px;background:transparent;color:{muted};}}QPushButton:checked,QPushButton:hover{{background:{selected};color:{fg};}}QPushButton:focus{{border:1px solid {focus};}}")
    def updateState(self,total,unread,selected):
        self.paletteUpdate(); self.number.setText(str(unread))
        for i,b in enumerate(self.filters):
            b.setText(("Por ler  "+str(unread)) if i else ("Tudo  "+str(total))); b.setChecked(bool(i)==selected)

class TimelineRow(QStyledItemDelegate):
    def paint(self,p,option,index):
        r=index.data(Qt.ItemDataRole.UserRole+1)
        if not r: return
        p.save(); p.setRenderHint(QPainter.RenderHint.Antialiasing)
        rect=QRectF(option.rect).adjusted(1,2,-1,-2); dark=option.palette.windowText().color().lightness()>145
        fg,hover,tint,muted=("#f0eef7","#15151a","#1b1b23","#a5a3b3") if dark else ("#191a26","#eeeef3","#e4e5ef","#626471")
        transient=bool(self.parent().property("compactMenu"))
        glass=bool(self.parent().property("glassRows"))
        selected=bool(option.state & QStyle.StateFlag.State_Selected)
        keyboard=not transient or bool(self.parent().property("explicitSelection"))
        over=bool(option.state & QStyle.StateFlag.State_MouseOver)
        p.setPen(Qt.PenStyle.NoPen)
        x,y,w=rect.left(),rect.top(),rect.width()
        card=rect.adjusted(1,1,-1,-1)
        if glass:
            fg,muted="#fbfbfc","#d9dbdf"
            if over or selected and keyboard:
                p.setBrush(col("#ffffff",17));p.drawRoundedRect(card,18,18)
        else:
            p.setBrush(col("#ffffff",32 if selected else 22 if dark else 210))
            p.setPen(QPen(col(fg,64 if selected else 26),1));p.drawRoundedRect(card,15,15)
        if keyboard and selected and option.state & QStyle.StateFlag.State_HasFocus:
            p.setPen(QPen(col("#78acff" if dark or glass else "#3079d3",214),1.5));p.setBrush(Qt.BrushStyle.NoBrush);p.drawRoundedRect(card,16,16)
        if r["unread"]:
            p.setPen(Qt.PenStyle.NoPen);p.setBrush(QColor("#5d9ffa" if dark else "#006bda"));p.drawEllipse(QRectF(x+5,y+20,4,4))
        key={"Ficheiros":"files","Arquivo":"archive","Vetra":"events","Notas":"notes","Captura":"capture","Correio":"mail","Calendário":"agenda"}.get(r["app"],"events")
        def text(box,value,pt,color,bold=False,align=Qt.AlignmentFlag.AlignLeft):
            f=QFont(option.font); f.setPointSizeF(pt); f.setBold(bold); p.setFont(f); p.setPen(QColor(color))
            text=p.fontMetrics().elidedText(value.replace("\n"," "),Qt.TextElideMode.ElideRight,max(1,int(box.width())))
            p.drawText(box,align|Qt.AlignmentFlag.AlignVCenter,text)
        stamp=datetime.fromtimestamp(r["stamp"]) if r["stamp"] else None
        text(QRectF(x+w-76,y+4,60,21),stamp.strftime("%d/%m" if r.get("daybreak") else "%H:%M") if stamp else "",8.4,muted,False,Qt.AlignmentFlag.AlignRight)
        icon(key,True).paint(p,QRectF(x+11,y+15,34,34).toRect())
        text(QRectF(x+53,y+4,w-130,17),r["app"],8.7,muted)
        text(QRectF(x+53,y+21,w-68,20),r["summary"] or r["app"],10.4,fg,True)
        if r["body"]:text(QRectF(x+53,y+42,w-68,18),r["body"],9.3,muted)
        p.restore()

class NotificationCenter(QWidget):
    def __init__(self,parent=None,book=None,*,menu=False):
        super().__init__(parent); self.menuMode=menu
        self.book=book or local(); self.last=-1
        self.setObjectName("vetraNotificationCenter")
        self.unreadOnly=False
        host=QVBoxLayout(self); host.setContentsMargins(5,2,5,4) if menu else host.setContentsMargins(14,8,14,10); host.setSpacing(0)
        self.reading=QFrame(); self.reading.setObjectName("vetraInboxReading"); host.addWidget(self.reading)
        v=QVBoxLayout(self.reading); v.setContentsMargins(0,0,0,0);v.setSpacing(7)
        head=QHBoxLayout(); head.setSpacing(14); v.addLayout(head)
        if not menu: head.addWidget(Daymark(self))
        titlecol=QVBoxLayout(); titlecol.setSpacing(1); head.addLayout(titlecol,1)
        self.header=line("Notificações" if menu else "Atividade"); self.header.setStyleSheet("font-size:15pt;font-weight:600;" if menu else "font-size:21pt;font-weight:600;");titlecol.addWidget(self.header)
        self.stats=line("","hint");titlecol.addWidget(self.stats)
        self.quiet=action("Não incomodar",self.chooseQuiet,"mute");self.quiet.setAccessibleName("Configurar Não incomodar"); head.addWidget(self.quiet)
        nav=QHBoxLayout(); v.addLayout(nav); self.rail=SignalRail(self);nav.addWidget(self.rail,1)
        self.all=action("Marcar todas como lidas",self.markAll); nav.addWidget(self.all)
        self.list=QListWidget(); self.list.setAccessibleName("Histórico de notificações")
        self.list.setStyleSheet("QListWidget{background:transparent;border:0;padding:0;outline:0;}"); self.list.setItemDelegate(TimelineRow(self.list)); self.list.setMouseTracking(True)
        self.list.setAlternatingRowColors(False); self.list.setUniformItemSizes(False); v.addWidget(self.list,3)
        self.empty=line("Ainda não recebeste notificações."); self.empty.setAlignment(Qt.AlignmentFlag.AlignCenter)
        v.addWidget(self.empty,2)
        self.detail=QPlainTextEdit(); self.detail.setReadOnly(True); self.detail.setAccessibleName("Detalhe da notificação")
        self.detail.setMaximumHeight(100); v.addWidget(self.detail)
        self.tools=QWidget(self.list.viewport()); self.tools.setAccessibleName("Ações da notificação selecionada")
        foot=QHBoxLayout(self.tools); foot.setContentsMargins(0,0,0,0); foot.setSpacing(4)
        self.read=action("Marcar como lida",self.mark); self.remove=action("Dispensar",self.dismiss)
        for q in (self.read,self.remove):
            q.setStyleSheet("QPushButton{font-size:8.5pt; padding:2px 6px; min-height:20px; border:0;}QPushButton:focus{border:1px solid palette(highlight);}")
            foot.addWidget(q)
        self.tools.adjustSize(); self.list.verticalScrollBar().valueChanged.connect(self.placeActions)
        self.list.viewport().installEventFilter(self)
        self.shortDelete=QShortcut(QKeySequence(Qt.Key.Key_Delete),self.list,activated=self.dismiss); self.shortDelete.setContext(Qt.ShortcutContext.WidgetWithChildrenShortcut)
        self.list.currentItemChanged.connect(self.selected); self.list.itemActivated.connect(lambda *_:self.mark(True))
        self.poll=QTimer(self); self.poll.timeout.connect(self.refresh); self.poll.start(1000)
        self.more=None
        if menu:
            self.quiet.hide();self.header.hide();self.stats.hide();self.rail.hide();self.all.hide()
            self.list.setProperty("compactMenu",True);self.list.installEventFilter(self)
            self.list.setProperty("glassRows",not prefs().get("solid_surfaces") and prefs().get("theme")!="Contraste")
            self.list.itemClicked.connect(lambda *_:self.engage())
            self.more=action("Opções…",self.options);self.more.setAccessibleName("Opções de notificações")
            self.more.setFixedHeight(27);v.addWidget(self.more,0,Qt.AlignmentFlag.AlignRight)
            self.more.setStyleSheet("QPushButton{padding:1px 9px;border:0;background:transparent;color:"+("#fafbfc" if self.list.property("glassRows") else "palette(window-text)")+";}QPushButton:focus{border:1px solid palette(highlight);border-radius:11px;}")
        self.byid={}; self._palettekey=None; self.refresh(True)
    def engage(self):
        if self.menuMode and not self.list.property("explicitSelection"):
            self.list.setProperty("explicitSelection",True);self.selected();self.list.viewport().update()
    def options(self):
        menu=QMenu(self)
        menu.addAction("Mostrar todas",lambda:self.filter(False))
        menu.addAction("Só por ler",lambda:self.filter(True))
        menu.addAction("Marcar todas como lidas",self.markAll).setEnabled(bool(self.book.unread()))
        menu.addSeparator();q=menu.addMenu("Não incomodar")
        for text,minutes in (("Receber avisos",0),("Durante 1 hora",60),("Durante 4 horas",240),("Até eu desligar",-1)):
            q.addAction(text,lambda checked=False,m=minutes:self.setQuiet(m))
        menu.exec(self.more.mapToGlobal(self.more.rect().topLeft()));menu.deleteLater()

    def filter(self,value):
        self.unreadOnly=value
        self.header.setText("Notificações" if self.menuMode else "Atividade")
        self.refresh(True)
    def eventFilter(self,obj,event):
        if hasattr(self,"list") and obj is self.list and event.type()==QEvent.Type.KeyPress:
            if event.key() in (Qt.Key.Key_Down,Qt.Key.Key_Up,Qt.Key.Key_Tab,Qt.Key.Key_Return,Qt.Key.Key_Enter):self.engage()
        if hasattr(self,"list") and obj is self.list.viewport() and event.type()==QEvent.Type.Resize:
            QTimer.singleShot(0,self.placeActions)
            if hasattr(self,"detail"):QTimer.singleShot(0,self.updateDetail)
        return super().eventFilter(obj,event)
    def placeActions(self,*_):
        item=self.list.currentItem()
        if item is None or not self.list.isVisible() or self.menuMode and not self.list.property("explicitSelection"): self.tools.hide(); return
        r=self.list.visualItemRect(item); self.tools.adjustSize()
        self.tools.move(r.left()+51,r.top()+(62 if self.menuMode else 82))
        self.tools.setVisible(self.list.viewport().rect().intersects(r)); self.tools.raise_()
    def applyColors(self):
        dark=self.palette().windowText().color().lightness()>145
        if dark==self._palettekey: return
        self._palettekey=dark
        self.reading.setStyleSheet("QFrame#vetraInboxReading{background:transparent;border:0;}")
        self.rail.paletteUpdate(); self.rail.update()
    def refresh(self,force=False):
        self.applyColors(); v=self.book.version(); cfg=prefs()
        hold=quiet(cfg); end=cfg.get("quiet_until",0)
        self.quiet.setText(("Em silêncio até "+when(end) if not cfg.get("quiet") and end>time.time() else "Em silêncio") if hold else "Não incomodar")
        if not force and v==self.last: return
        self.last=v
        wid=self.selectedId(); all_rows=self.book.list(); unread=sum(r["unread"] for r in all_rows)
        self.rail.updateState(len(all_rows),unread,self.unreadOnly)
        rows=[r for r in all_rows if r["unread"]] if self.unreadOnly else all_rows
        self.byid={r['id']:r for r in rows}
        self.list.blockSignals(True); self.list.clear()
        selected=None
        lastday=None
        for r in rows:
            day=datetime.fromtimestamp(r["stamp"]).date() if r["stamp"] else 0
            r["daybreak"]=lastday is not None and lastday!=day; lastday=day
            text=r["summary"].replace("\n"," ") or r["app"]
            item=QListWidgetItem(text); item.setData(Qt.ItemDataRole.UserRole+1,r)
            item.setData(Qt.ItemDataRole.UserRole,r["id"]); item.setSizeHint(QSize(0,83))
            item.setData(Qt.ItemDataRole.AccessibleTextRole,("Por ler: " if r["unread"] else "")+text)
            item.setData(Qt.ItemDataRole.AccessibleDescriptionRole,r["body"])
            self.list.addItem(item)
            if r["id"]==wid: selected=item
        if selected: self.list.setCurrentItem(selected)
        elif rows: self.list.setCurrentRow(0)
        self.list.blockSignals(False)
        self.empty.setText("Tudo lido." if self.unreadOnly else "Ainda não recebeste notificações.")
        n=len(rows); self.stats.setText(("Hoje  ·  " if n and rows[0]["stamp"] and datetime.fromtimestamp(rows[0]["stamp"]).date()==datetime.now().date() and all(r["stamp"] and datetime.fromtimestamp(r["stamp"]).date()==datetime.now().date() for r in rows) else "")+str(n)+(" notificação" if n==1 else " notificações"))

        self.list.setVisible(bool(rows)); self.empty.setVisible(not rows)
        self.all.setEnabled(bool(self.book.unread())); self.selected()
    def selectedId(self):
        item=self.list.currentItem()
        return item.data(Qt.ItemDataRole.UserRole) if item else None
    def selected(self,*_):
        r=self.byid.get(self.selectedId())
        item=self.list.currentItem()
        for i in range(self.list.count()):
            row=self.list.item(i); size=QSize(0,(94 if row==item and self.list.property("explicitSelection") else 70) if self.menuMode else (115 if row==item else 83))
            if row.sizeHint()!=size: row.setSizeHint(size)
        self.updateDetail(); self.read.setEnabled(bool(r)); self.remove.setEnabled(bool(r))
        if r:
            self.read.setText("Marcar como lida" if r['unread'] else "Marcar por ler")
        self.placeActions(); QTimer.singleShot(0,self.placeActions)
    def updateDetail(self):
        # Compare actual glyph advances in the two row fonts. A short string can
        # still elide on a narrow panel; never hide the end of the selected notice.
        row=getattr(self,"byid",{}).get(self.selectedId())
        if not row or self.menuMode and not self.list.property("explicitSelection"):self.detail.clear();self.detail.hide();return
        width=self.list.viewport().width(); title=row["summary"] or row["app"];body=row["body"]
        def clipped(value,pt,bold,gutter):
            f=QFont(self.list.font());f.setPointSizeF(pt);f.setBold(bold)
            return "\n" in value or QFontMetrics(f).horizontalAdvance(value)>max(1,width-gutter-4)
        head=clipped(title,11,True,67);tail=clipped(body,9.3,False,67)
        text=("\n".join(filter(None,(title,body))) if head else body) if head or tail else ""
        if self.detail.toPlainText()!=text:self.detail.setPlainText(text)
        if text:
            self.detail.setMaximumHeight(min(122,max(64,self.height()//4)))
            self.detail.setAccessibleName("Texto integral da notificação")
        self.detail.setVisible(bool(text))
    def mark(self,only_read=False):
        r=self.byid.get(self.selectedId())
        if r: self.book.mark(r['id'],True if only_read else bool(r['unread']))
        self.refresh(True)
    def markAll(self):
        self.book.mark(); self.refresh(True)
    def dismiss(self):
        mid=self.selectedId()
        if mid: self.book.dismiss(mid); self.refresh(True)
    def chooseQuiet(self):
        menu=QMenu(self)
        for text,minutes in (("Receber avisos",0),("Durante 1 hora",60),("Durante 4 horas",240),("Até eu desligar",-1)):
            menu.addAction(text,lambda checked=False,m=minutes:self.setQuiet(m))
        menu.exec(self.quiet.mapToGlobal(self.quiet.rect().bottomLeft()))
        menu.deleteLater()
    def setQuiet(self,minutes):
        modify(quiet=minutes<0,quiet_until=time.time()+minutes*60 if minutes>0 else 0); self.refresh(True)


class Bell(QToolButton):
    def __init__(self,openCenter):
        super().__init__()
        self.setObjectName("vetraNotificationBell"); self.count=0; self.muted=False
        self.setFixedSize(30,30); self.setIconSize(QSize(17,17))
        self.setStyleSheet("QToolButton{padding:0;background:transparent;color:#f4f4f5} QToolButton:hover{background:#252528}")
        self.setIcon(cached_icon("events",False,"#f4f4f5")); self.clicked.connect(openCenter)
        self.setFocusPolicy(Qt.FocusPolicy.NoFocus); self.state(0,False)
    def state(self,count,muted):
        self.count,self.muted=count,muted
        tip=f"Notificações · {count} por ler"+(" · em silêncio" if muted else "")
        self.setAccessibleName(tip); self.setToolTip(tip); self.update()
    def paintEvent(self,e):
        super().paintEvent(e)
        if self.count:
            p=QPainter(self); p.setRenderHint(QPainter.RenderHint.Antialiasing)
            p.setPen(QPen(QColor("#000000"),1)); p.setBrush(QColor("#f4f4f5"))
            p.drawEllipse(QRectF(19.2,4.2,5.6,5.6)); p.end()

class Toast(QWidget):
    def __init__(self,openCenter):
        flags=Qt.WindowType
        super().__init__(None,flags.Tool|flags.FramelessWindowHint|flags.BypassWindowManagerHint|flags.WindowDoesNotAcceptFocus)
        self.setAttribute(Qt.WidgetAttribute.WA_ShowWithoutActivating); self.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        self.setWindowTitle("Aviso do painel"); self.setObjectName("vetraNotificationBanner"); self.openCenter=openCenter; self.mid=None
        self.layout_=QVBoxLayout(self); self.layout_.setContentsMargins(50,10,15,12); self.layout_.setSpacing(1)
        self.meta=line("","hint"); self.title=line(""); self.body=line("","hint")
        self.title.setStyleSheet("font-weight:600;"); self.layout_.addWidget(self.meta); self.layout_.addWidget(self.title); self.layout_.addWidget(self.body)
    def present(self,r):
        g=QApplication.primaryScreen().availableGeometry()
        self.mid=r["id"]; self.symbol={"Ficheiros":"files","Arquivo":"archive","Correio":"mail","Calendário":"agenda"}.get(r["app"],"events"); self.setFixedWidth(min(348,max(120,g.width()-32)))
        self.meta.setText(self.meta.fontMetrics().elidedText(r['app']+"    ·    "+when(r['stamp']),Qt.TextElideMode.ElideRight,self.width()-70))
        for w,k in ((self.title,'summary'),(self.body,'body')):
            w.setText(w.fontMetrics().elidedText(r[k].replace("\n"," "),Qt.TextElideMode.ElideRight,self.width()-70))
        self.body.setVisible(bool(r['body'])); self.adjustSize()
        self.setAccessibleName(r["app"]+": "+r["summary"]); rounded(self,16)
        # primaryScreen.geometry is the screen; the shell has already reserved its own top inset.
        screen=QApplication.primaryScreen().geometry()
        self.move(screen.right()-self.width()-12,screen.top()+52); self.show(); self.raise_()
    def paintEvent(self,e):
        p=QPainter(self); p.setRenderHint(QPainter.RenderHint.Antialiasing)
        dark=self.palette().windowText().color().lightness()>145; r=QRectF(self.rect()).adjusted(.5,.5,-.5,-.5)
        from PyQt6.QtGui import QPainterPath
        clip=QPainterPath(); clip.addRoundedRect(r,16,16); p.setClipPath(clip)
        p.fillRect(r,col("#0f1015" if dark else "#fbfbfe")); lens(p,QRectF(0,0,45,self.height()),dark,"#9c91d8",.54)
        icon(getattr(self,"symbol","events"),True).paint(p,QRectF(9,r.center().y()-13,26,26).toRect())
        p.setClipping(False); p.setPen(QPen(col("#a59db9",62),1)); p.setBrush(Qt.BrushStyle.NoBrush); p.drawPath(clip); p.end()
    def scrub(self):
        self.hide(); self.mid=None; self.setAccessibleName("")
        for label in (self.meta,self.title,self.body): label.clear()
    def mouseReleaseEvent(self,e):
        if e.button()==Qt.MouseButton.LeftButton:
            self.hide(); self.openCenter()
        super().mouseReleaseEvent(e)

class Delivery:
    def __init__(self,bell,openCenter,locked=lambda:False,panelVisible=lambda:False):
        self.book=local(); self.bell=bell; self.toast=Toast(openCenter); self.locked=locked;self.panelVisible=panelVisible;self.wasLocked=bool(locked())
        self.seen=self.book.sequence(); self.rev=None; self.end=0; self.last=None
        self.timer=QTimer(bell); self.timer.timeout.connect(self.tick); self.timer.start(550)
    def privacy(self):
        # Consume this whole interval without reading text (even when lock and unlock
        # both arrive before the polling timer). Nothing replays onto the unlock screen.
        locked=bool(self.locked())
        if self.wasLocked!=locked:
            self.wasLocked=locked;self.seen=self.book.sequence();self.rev=None
        if locked:
            if self.toast.mid is not None or self.toast.isVisible():self.toast.scrub()
            if self.bell.count or self.bell.muted:self.bell.state(0,False)
        return locked
    def tick(self):
        if self.privacy():return
        cfg=prefs(); hush=quiet(cfg); l=False
        revision=self.book.version(); seq=self.book.sequence()
        if self.rev!=revision or self.last!=hush:
            self.bell.state(self.book.unread(),hush); self.rev,self.last=revision,hush
        if seq>self.seen:
            r=self.book.latest(); self.seen=seq
            if r and r['seq']==seq and (not r['deadline'] or r['deadline']>time.time()) and cfg.get('alerts',True) and not hush and not l and not self.panelVisible():
                self.toast.present(r); self.end=r['deadline']
        if self.toast.isVisible():
            if l or self.panelVisible() or hush or not cfg.get('alerts',True) or (self.end and time.time()>=self.end) or not self.book.db.execute("SELECT id FROM messages WHERE id=? AND unread=1",(self.toast.mid,)).fetchone():
                self.toast.hide()
