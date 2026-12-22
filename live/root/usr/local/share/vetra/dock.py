"""The shelf: a compact launcher, a quiet running-app rail and transient window folios."""
from functools import partial

from PyQt6.QtCore import QPoint, QRectF, QSize, Qt, QTimer
from PyQt6.QtGui import QColor, QConicalGradient, QCursor, QPainter, QPainterPath, QPen
from PyQt6.QtWidgets import QApplication, QHBoxLayout, QLabel, QPushButton, QToolButton, QVBoxLayout, QWidget

from art import cached_icon,icon
from dock_preview import request_window
from motion import tween
import shell_shape


def tint(color, alpha):
    c = QColor(color)
    c.setAlpha(alpha)
    return c


def pixmap(widget, image, size):
    return image.pixmap(QSize(size, size), widget.devicePixelRatioF())


class DockItem(QToolButton):
    def __init__(self, key, title, action, utility=False):
        super().__init__()
        self.key, self.title, self.groupKey = key, title, None
        self.setObjectName("vetraDock_"+key)
        self.utility = utility
        self.dockInk=None;self._tile=None;self._artKey=None
        self.setAccessibleName(title)
        self.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        self.setFixedSize(50, 52)
        self.clicked.connect(lambda: action())

    def enterEvent(self, e):
        super().enterEvent(e)
        host=self.parentWidget()
        if not hasattr(host,'wave'):host.hover(self)

    def leaveEvent(self, e):
        super().leaveEvent(e)
        host=self.parentWidget()
        if not hasattr(host,'wave'):host.hover(None)

    def refreshArt(self,ink,date):
        # Never reload preferences / SVG files for every timer frame.
        stamp=(ink,(date.day,date.weekday()) if self.key=="agenda" else None)
        if stamp!=self._artKey:
            self._artKey=stamp;self._tile=cached_icon(self.key,True,*stamp);self.update()

    def paintEvent(self, event):
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        p.setRenderHint(QPainter.RenderHint.SmoothPixmapTransform)
        w,h=self.width(),self.height()
        box=QRectF(self.dockInk) if self.dockInk is not None else QRectF((w-w*.77)/2,(h-w*.77)/2-1,w*.77,w*.77)
        if self.isDown():box.adjust(1,2,-1,0)
        side=box.width();cx,cy=box.center().x(),box.center().y()
        ink=self.palette().windowText().color()
        if self.key=="more":
            p.setPen(Qt.PenStyle.NoPen)
            p.setBrush(tint(ink,38))
            p.drawRoundedRect(box,side*.26,side*.26)
            p.setBrush(ink)
            for x in (-7,0,7):p.drawEllipse(QRectF(cx+(x-1.65)*side/34,cy-1.65*side/34,3.3*side/34,3.3*side/34))
        else:
            if self._tile is None:self._tile=icon(self.key,True)
            self._tile.paint(p,QRectF(cx-side*.5,cy-side*.5,side,side).toRect())
        if self.property("opened"):
            p.setPen(Qt.PenStyle.NoPen);p.setBrush(tint(ink,230 if self.property("active") else 169))
            p.drawEllipse(QRectF(cx-1.8,h-4.1,3.6,3.6))
        p.end()


class PreviewCard(QPushButton):
    def __init__(self, meta, active, jump):
        super().__init__()
        self.meta = meta
        self.setObjectName("vetraDockWindow_"+str(meta["wid"]))
        self.activeWindow = active
        self.snapshot = None
        text = meta["title"]
        self.setAccessibleName("Mudar para " + text)
        self.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        self.setFixedSize(176,126)
        self.clicked.connect(lambda: jump(meta["wid"]))
        if meta["viewable"] and meta["pid"]:
            request_window(self, meta["wid"], meta["pid"], self.arrived)

    def arrived(self, image):
        self.snapshot = image
        self.update()

    def paintEvent(self, event):
        p = QPainter(self)
        p.setRenderHints(QPainter.RenderHint.Antialiasing | QPainter.RenderHint.SmoothPixmapTransform)
        colors = self.palette()
        fg = colors.windowText().color()
        body = QRectF(self.rect()).adjusted(.7,.7,-.7,-.7)
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(tint(fg, 20 if self.underMouse() else 9))
        p.drawRoundedRect(body, 10., 10.)
        frame = QRectF(6,6,self.width()-12,self.height()-38)
        clip = QPainterPath(); clip.addRoundedRect(frame,6.,6.)
        p.save(); p.setClipPath(clip)
        p.fillRect(frame,tint(fg,10))
        if self.snapshot:
            target = self.snapshot.size().scaled(frame.size().toSize(),Qt.AspectRatioMode.KeepAspectRatio)
            x = frame.center().x()-target.width()*.5
            y = frame.center().y()-target.height()*.5
            p.drawPixmap(QRectF(x,y,target.width(),target.height()),self.snapshot,QRectF(self.snapshot.rect()))
        else:
            s = 28
            im = pixmap(self,icon(self.meta["key"],True),s)
            logical = im.deviceIndependentSize()
            p.drawPixmap(round(frame.center().x()-logical.width()/2),round(frame.center().y()-logical.height()/2-7),im)
            p.setPen(tint(fg,170))
            f=p.font(); f.setPointSizeF(max(8.,f.pointSizeF()-1.)); p.setFont(f)
            p.drawText(frame.adjusted(0,37,0,0),Qt.AlignmentFlag.AlignCenter,
                       "Sem pré-visualização" if self.meta["viewable"] else "Em segundo plano")
        p.restore()
        title = self.fontMetrics().elidedText(self.meta["title"],Qt.TextElideMode.ElideRight,self.width()-32)
        p.setPen(fg)
        r=self.rect().adjusted(11,self.height()-32,-12,-2)
        p.drawText(r,Qt.AlignmentFlag.AlignVCenter,title)
        if self.activeWindow:
            p.setPen(Qt.PenStyle.NoPen); p.setBrush(fg)
            p.drawEllipse(QRectF(self.width()-14,self.height()-19,4,4))
        p.end()


class DockPeek(QWidget):
    """Hover shelf. Never acquires keyboard focus, polls previews or stores images."""
    def __init__(self, panel, jump):
        flags = (Qt.WindowType.Tool | Qt.WindowType.FramelessWindowHint |
                 Qt.WindowType.BypassWindowManagerHint | Qt.WindowType.WindowStaysOnTopHint |
                 Qt.WindowType.WindowDoesNotAcceptFocus)
        super().__init__(panel, flags)
        self.setObjectName("vetraDockPeek")
        self.setWindowTitle("Vetra · Pré-visualização")
        self.setAttribute(Qt.WidgetAttribute.WA_ShowWithoutActivating)
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground)
        self.panel, self.jump = panel, jump
        self.anchor = self.pending = None
        self.page = 0
        self.signature = None
        self.outer = QVBoxLayout(self)
        self.outer.setContentsMargins(11,7,11,7); self.outer.setSpacing(6)
        self.header = QHBoxLayout()
        self.title = QLabel()
        self.title.setTextFormat(Qt.TextFormat.PlainText)
        f=self.title.font(); f.setPointSizeF(max(9.,f.pointSizeF())); f.setWeight(f.Weight.DemiBold)
        self.title.setFont(f)
        self.header.addWidget(self.title); self.header.addStretch()
        self.pageLabel = QLabel()
        self.header.addWidget(self.pageLabel)
        self.pager = []
        for way,glyph,name in ((-1,"back","Anterior"),(1,"next","Seguinte")):
            b=QToolButton(); b.setFixedSize(25,24); b.setIcon(icon(glyph)); b.setIconSize(QSize(14,14))
            b.setAccessibleName(name); b.setFocusPolicy(Qt.FocusPolicy.NoFocus)
            b.clicked.connect(partial(self.turn,way)); self.header.addWidget(b); self.pager.append(b)
        self.outer.addLayout(self.header)
        self.cards = QHBoxLayout(); self.cards.setSpacing(6); self.outer.addLayout(self.cards)
        self.openTimer=QTimer(self); self.openTimer.setSingleShot(True)
        self.openTimer.timeout.connect(self.present)
        self.closeTimer=QTimer(self); self.closeTimer.setSingleShot(True)
        self.closeTimer.timeout.connect(self.maybeClose)

    def schedule(self, item):
        self.openTimer.stop()
        self.closeTimer.stop()
        self.pending = item
        if item is None:
            if self.isVisible(): self.closeTimer.start(190)
        elif item is not self.anchor or not self.isVisible():
            # Keep the existing preview until the pointer settles on the next
            # icon. Fast travel down the rail should not flash empty windows.
            self.openTimer.start(105 if self.isVisible() else 270)

    def maybeClose(self):
        pt=QCursor.pos()
        if self.isVisible() and self.rect().contains(self.mapFromGlobal(pt)): return
        if self.anchor and self.anchor.isVisible() and self.anchor.rect().contains(self.anchor.mapFromGlobal(pt)): return
        self.dismiss()

    def enterEvent(self, e):
        self.closeTimer.stop()
        super().enterEvent(e)

    def leaveEvent(self,e):
        self.closeTimer.start(180)
        if hasattr(self.panel,"wave"):QTimer.singleShot(0,self.panel.wave.deferred)
        super().leaveEvent(e)

    def clearCards(self):
        while self.cards.count():
            w=self.cards.takeAt(0).widget()
            if w: w.hide(); w.deleteLater()

    def dismiss(self, keep_pending=False):
        self.openTimer.stop(); self.closeTimer.stop()
        self.hide(); self.clearCards()
        self.anchor=None; self.signature=None; self.page=0
        if not keep_pending: self.pending=None

    def forget(self, item):
        if item in (self.anchor,self.pending): self.dismiss()

    def present(self):
        if not self.pending or not self.pending.isVisible():
            self.dismiss()
            return
        self.anchor=self.pending
        self.page=0
        self.refresh(True)

    def turn(self, offset, *_):
        self.page+=offset
        self.refresh(True)

    def activate(self, wid):
        self.dismiss()
        self.jump(wid)

    def refresh(self, force=False):
        if not self.anchor: return
        if not self.anchor.isVisible():
            self.dismiss()
            return
        records = self.panel.peekRecords(self.anchor)
        ids = tuple((r["wid"],r["title"],r["viewable"],r["wid"]==self.panel.active) for r in records)
        screen = self.anchor.screen().geometry()
        cap = min(3,max(1,(screen.width()-34)//182))
        pages = max(1,(len(records)+cap-1)//cap)
        self.page=max(0,min(self.page,pages-1))
        sig=(self.anchor.key,ids,self.page,cap)
        if not force and sig==self.signature: return
        self.signature=sig
        self.title.setText(self.anchor.title)
        self.pageLabel.setVisible(pages>1)
        self.pageLabel.setText(f"{self.page+1}/{pages}")
        for i,b in enumerate(self.pager):
            b.setVisible(pages>1); b.setEnabled(self.page>0 if i==0 else self.page+1<pages)
        self.clearCards()
        for r in records[self.page*cap:(self.page+1)*cap]:
            self.cards.addWidget(PreviewCard(r,r["wid"]==self.panel.active,self.activate))
        self.outer.setContentsMargins(9 if records else 12,7,9 if records else 12,8)
        self.outer.setSpacing(6 if records else 0)
        self.outer.activate()
        self.adjustSize()
        self.resize(self.sizeHint())
        self.reposition()
        shell_shape.single(self,13 if records else 9)
        if not self.isVisible():self.show()
        self.raise_()

    def reposition(self):
        if not self.anchor:return
        screen=self.anchor.screen().geometry()
        a=self.anchor.mapToGlobal(QPoint(self.anchor.width()//2,0))
        left=max(screen.x()+4,min(a.x()-self.width()//2,screen.right()-self.width()-3))
        self.move(left,max(screen.y()+4,a.y()-self.height()-7))

    def paintEvent(self,event):
        radius=13 if self.cards.count() else 9;shell_shape.single(self,radius)
        p=QPainter(self);p.setRenderHint(QPainter.RenderHint.Antialiasing)
        base=self.palette().base().color();shell_shape.clear(p,self,base)
        desk=getattr(self.panel,"desktopSurface",None)
        if desk is not None:
            from material import paint_material
            paint_material(p,self,desk,base,"sheet",radius,QRectF(self.rect()),clear=False)
        else:
            p.setPen(Qt.PenStyle.NoPen);p.setBrush(base);p.drawRoundedRect(QRectF(self.rect()),radius,radius)
        p.end()
