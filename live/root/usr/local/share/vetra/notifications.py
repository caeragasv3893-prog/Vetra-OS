"""Native notification centre, compact status bell and non-activating banners."""
from datetime import datetime
import time
from PyQt6.QtCore import Qt, QTimer, QSize, QRectF
from PyQt6.QtGui import QPainter,QColor,QPen,QFont
from PyQt6.QtWidgets import (QApplication,QWidget,QVBoxLayout,QHBoxLayout,QLabel,QFrame,
    QPushButton,QListWidget,QListWidgetItem,QToolButton,QMenu,QPlainTextEdit,QStyledItemDelegate,QStyle)
from art import icon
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

class SignalRail(QWidget):
    """Status, filters and quiet controls belong to one coherent narrow instrument."""
    def __init__(self,parent):
        super().__init__(parent); self.panel=parent; self.count=0; self.unread=0
        self.setObjectName("vetraSignalRail"); self.setFixedWidth(155)
        v=QVBoxLayout(self); v.setContentsMargins(11,14,9,10); v.setSpacing(3)
        self.top=line("Biblioteca"); v.addWidget(self.top); v.addSpacing(10)
        # Accessible count lives in the filter, not in an oversized passive numeral.
        self.number=line("0"); self.number.hide()
        self.filters=[]
        for text,unread in (("Todas",False),("Por ler",True)):
            b=QPushButton(text); b.setCheckable(True); b.setFixedHeight(34); b.setAccessibleName("Mostrar "+text.lower())
            b.clicked.connect(lambda _,f=unread:self.panel.filter(f)); self.filters.append(b); v.addWidget(b)
        v.addStretch(1)
        self.quiet=action("Não incomodar",self.panel.chooseQuiet,"mute")
        self.quiet.setMinimumHeight(32); v.addWidget(self.quiet)
        self.stylekey=None; self.paletteUpdate()
    def paletteUpdate(self):
        dark=self.palette().windowText().color().lightness()>145
        if self.stylekey==dark:return
        self.stylekey=dark
        fg="#f4f3f9" if dark else "#202237"; muted="#b2aec1" if dark else "#55586c"
        self.top.setStyleSheet(f"font-size:10pt;font-weight:500; background:transparent;color:{muted};")
        for b in self.filters:
            b.setStyleSheet(f"QPushButton{{border:0;border-radius:8px;padding:4px 11px;text-align:left;background:transparent;color:{muted};}}QPushButton:checked{{background:{'#30303a' if dark else '#dcdde8'};color:{fg};font-weight:600;}}QPushButton:hover{{background:{'#26262e' if dark else '#e4e5ed'};}}")
        self.quiet.setStyleSheet(f"QPushButton{{padding:4px 7px;text-align:left;font-size:9pt;background:transparent;color:{muted};}}QPushButton:hover{{color:{fg};}}")
    def updateState(self,total,unread,selected):
        self.paletteUpdate(); self.number.setText(str(unread))
        for i,b in enumerate(self.filters):
            b.setText(("Por ler    "+str(unread)) if i else ("Todas    "+str(total))); b.setChecked(bool(i)==selected)
    def paintEvent(self,e):
        from PyQt6.QtGui import QLinearGradient
        p=QPainter(self); r=QRectF(self.rect()); dark=self.palette().windowText().color().lightness()>145
        # The reading area and rail share one surface: only the seam catches light.
        w=QLinearGradient(r.right()-13,0,r.right(),0)
        w.setColorAt(0,col("#978cdb",0)); w.setColorAt(.91,col("#978cdb",12 if dark else 8)); w.setColorAt(1,col("#aaa4c6",42 if dark else 30))
        p.fillRect(r.adjusted(r.width()-14,7,0,-7),w); p.end()


class TimelineRow(QStyledItemDelegate):
    def paint(self,p,option,index):
        r=index.data(Qt.ItemDataRole.UserRole+1)
        if not r: return
        p.save(); p.setRenderHint(QPainter.RenderHint.Antialiasing)
        rect=QRectF(option.rect).adjusted(1,2,-1,-2); dark=option.palette.windowText().color().lightness()>145
        fg,hover,tint,muted=("#f0eef7","#15151a","#1b1b23","#a5a3b3") if dark else ("#191a26","#eeeef3","#e4e5ef","#626471")
        selected=bool(option.state & QStyle.StateFlag.State_Selected)
        over=bool(option.state & QStyle.StateFlag.State_MouseOver)
        p.setPen(Qt.PenStyle.NoPen)
        if selected or over:
            p.setBrush(QColor(tint if selected else hover)); p.drawRoundedRect(rect,9,9)
        if r.get("daybreak"):
            p.setPen(QPen(col(muted,48),.8)); p.drawLine(rect.topLeft().toPoint(),rect.topRight().toPoint())
        x,y,w=rect.left(),rect.top(),rect.width()
        key={"Ficheiros":"files","Arquivo":"archive","Vetra":"events","Notas":"notes","Captura":"capture","Correio":"mail"}.get(r["app"],"events")
        icon(key,True).paint(p,QRectF(x+11,y+16,31,31).toRect())
        def text(box,value,pt,color,bold=False,align=Qt.AlignmentFlag.AlignLeft):
            f=option.font; f.setPointSizeF(pt); f.setBold(bold); p.setFont(f); p.setPen(QColor(color))
            text=p.fontMetrics().elidedText(value.replace("\n"," "),Qt.TextElideMode.ElideRight,int(box.width()))
            p.drawText(box,align|Qt.AlignmentFlag.AlignVCenter,text)
        text(QRectF(x+51,y+6,w-141,24),r["summary"] or r["app"],10.5,fg,bool(r["unread"]))
        text(QRectF(x+51,y+32,w-70,16),r["app"]+("  ·  "+r["body"] if r["body"] else ""),8.5,muted)
        text(QRectF(rect.right()-84,y+6,64,20),when(r["stamp"]),8.5,muted,False,Qt.AlignmentFlag.AlignRight)
        if r["unread"]:
            p.setPen(Qt.PenStyle.NoPen); p.setBrush(QColor(fg)); p.drawEllipse(QRectF(rect.right()-13,y+15,4,4))
        p.restore()

class NotificationCenter(QWidget):
    def __init__(self,parent=None,book=None):
        super().__init__(parent)
        self.book=book or local(); self.last=-1
        self.setObjectName("vetraNotificationCenter")
        self.unreadOnly=False
        host=QHBoxLayout(self); host.setContentsMargins(0,0,0,0); host.setSpacing(17)
        self.rail=SignalRail(self); host.addWidget(self.rail)
        self.quiet=self.rail.quiet
        self.reading=QFrame(); self.reading.setObjectName("vetraInboxReading")
        host.addWidget(self.reading,1)
        v=QVBoxLayout(self.reading); v.setContentsMargins(12,13,12,10); v.setSpacing(7)
        head=QHBoxLayout(); v.addLayout(head)
        self.header=line("Caixa de entrada","pageTitle"); head.addWidget(self.header); head.addStretch()
        self.stats=line("","hint"); v.addWidget(self.stats)
        self.list=QListWidget(); self.list.setAccessibleName("Histórico de notificações")
        self.list.setStyleSheet("QListWidget{background:transparent;border:0;padding:0;outline:0;}"); self.list.setItemDelegate(TimelineRow(self.list)); self.list.setMouseTracking(True)
        self.list.setAlternatingRowColors(False); self.list.setUniformItemSizes(True); v.addWidget(self.list,3)
        self.empty=line("Ainda não recebeste notificações."); self.empty.setAlignment(Qt.AlignmentFlag.AlignCenter)
        v.addWidget(self.empty,2)
        self.detail=QPlainTextEdit(); self.detail.setReadOnly(True); self.detail.setAccessibleName("Detalhe da notificação")
        self.detail.setMaximumHeight(100); v.addWidget(self.detail)
        foot=QHBoxLayout(); v.addLayout(foot)
        self.read=action("Marcar como lida",self.mark)
        self.all=action("Ler todas",self.markAll)
        self.remove=action("Dispensar",self.dismiss,"close")
        for b in (self.read,self.all,self.remove): b.setStyleSheet("QPushButton{font-size:9pt;padding:5px 8px;}"); foot.addWidget(b)
        foot.addStretch()
        self.list.currentItemChanged.connect(self.selected); self.list.itemActivated.connect(lambda *_:self.mark(True))
        self.poll=QTimer(self); self.poll.timeout.connect(self.refresh); self.poll.start(1000)
        self.byid={}; self._palettekey=None; self.refresh(True)
    def filter(self,value):
        self.unreadOnly=value
        self.header.setText("Por ler" if value else "Caixa de entrada")
        self.refresh(True)
    def resizeEvent(self,event):
        super().resizeEvent(event)
        self.rail.setFixedWidth(131 if self.width()<590 else 155)
    def paintEvent(self,event):
        super().paintEvent(event)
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
            item.setData(Qt.ItemDataRole.UserRole,r["id"]); item.setSizeHint(QSize(0,64))
            item.setData(Qt.ItemDataRole.AccessibleTextRole,("Por ler: " if r["unread"] else "")+text)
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
        self.detail.setVisible(bool(r and r["body"] and (len(r["body"])>65 or "\n" in r["body"]))); self.read.setEnabled(bool(r)); self.remove.setEnabled(bool(r))
        if r:
            self.detail.setPlainText(r['body'])
            self.read.setText("Marcar como lida" if r['unread'] else "Marcar por ler")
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
        self.setIcon(icon("events")); self.clicked.connect(openCenter)
        self.setFocusPolicy(Qt.FocusPolicy.NoFocus); self.state(0,False)
    def state(self,count,muted):
        self.count,self.muted=count,muted
        tip=f"Notificações · {count} por ler"+(" · em silêncio" if muted else "")
        self.setAccessibleName(tip); self.setToolTip(tip); self.update()
    def paintEvent(self,e):
        super().paintEvent(e)
        if self.count:
            p=QPainter(self); p.setRenderHint(QPainter.RenderHint.Antialiasing)
            p.setPen(QPen(self.palette().window().color(),1)); p.setBrush(self.palette().windowText())
            p.drawEllipse(QRectF(19.2,4.2,5.6,5.6)); p.end()

class Toast(QWidget):
    def __init__(self,openCenter):
        flags=Qt.WindowType
        super().__init__(None,flags.Tool|flags.FramelessWindowHint|flags.BypassWindowManagerHint|flags.WindowDoesNotAcceptFocus)
        self.setAttribute(Qt.WidgetAttribute.WA_ShowWithoutActivating); self.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        self.setObjectName("vetraNotificationBanner"); self.openCenter=openCenter; self.mid=None
        self.layout_=QVBoxLayout(self); self.layout_.setContentsMargins(50,10,15,12); self.layout_.setSpacing(1)
        self.meta=line("","hint"); self.title=line(""); self.body=line("","hint")
        self.title.setStyleSheet("font-weight:600;"); self.layout_.addWidget(self.meta); self.layout_.addWidget(self.title); self.layout_.addWidget(self.body)
    def present(self,r):
        g=QApplication.primaryScreen().availableGeometry()
        self.mid=r["id"]; self.symbol={"Ficheiros":"files","Arquivo":"archive","Correio":"mail"}.get(r["app"],"events"); self.setFixedWidth(min(348,max(120,g.width()-32)))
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
    def mouseReleaseEvent(self,e):
        if e.button()==Qt.MouseButton.LeftButton:
            self.hide(); self.openCenter()
        super().mouseReleaseEvent(e)

class Delivery:
    def __init__(self,bell,openCenter,locked=lambda:False):
        self.book=local(); self.bell=bell; self.toast=Toast(openCenter); self.locked=locked
        self.seen=self.book.sequence(); self.rev=None; self.end=0; self.last=None
        self.timer=QTimer(bell); self.timer.timeout.connect(self.tick); self.timer.start(550)
    def tick(self):
        cfg=prefs(); hush=quiet(cfg); l=self.locked()
        revision=self.book.version(); seq=self.book.sequence()
        if self.rev!=revision or self.last!=hush:
            self.bell.state(self.book.unread(),hush); self.rev,self.last=revision,hush
        if seq>self.seen:
            r=self.book.latest(); self.seen=seq
            if r and r['seq']==seq and (not r['deadline'] or r['deadline']>time.time()) and cfg.get('alerts',True) and not hush and not l:
                self.toast.present(r); self.end=r['deadline']
        if self.toast.isVisible():
            if l or hush or not cfg.get('alerts',True) or (self.end and time.time()>=self.end) or not self.book.db.execute("SELECT id FROM messages WHERE id=? AND unread=1",(self.toast.mid,)).fetchone():
                self.toast.hide()
