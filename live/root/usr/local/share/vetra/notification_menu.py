"""Private, transient shell menu. Never a window-manager client or a launcher entry."""
from PyQt6.QtCore import Qt,QPoint,QRect,QRectF,QTimer
from PyQt6.QtGui import QPainter,QPainterPath,QRegion,QColor
from PyQt6.QtWidgets import QApplication,QVBoxLayout,QWidget,QMenu
from notifications import NotificationCenter
from window import rounded
from motion import glide

class NotificationMenu(QWidget):
    def __init__(self,bell,locked,painter):
        super().__init__(None,Qt.WindowType.Popup|Qt.WindowType.FramelessWindowHint)
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground)
        self.setWindowTitle("Notificações do painel"); self.setAccessibleName("Menu de notificações")
        self.setObjectName("vetraNotificationMenu");self.bell,self.locked,self.material=bell,locked,painter
        self.content=None; self.box=QVBoxLayout(self); self.box.setContentsMargins(0,0,0,0)
    def toggle(self):
        if self.isVisible():self.hide()
        else:self.present()
    def present(self):
        if self.locked():self.dismissPrivate();return
        if self.isVisible():return
        self.content=NotificationCenter(self,menu=True);self.box.addWidget(self.content)
        g=self.bell.screen().geometry(); top=self.bell.window().frameGeometry().bottom()+7
        width=max(1,min(365,g.width()-14))
        height=min(max(100,41+min(4,self.content.list.count())*70),max(1,g.bottom()-top-12))
        self.setFixedSize(width,height)
        x=max(g.left()+6,min(self.bell.window().frameGeometry().right()-width+1,g.right()-width-6))
        target=QPoint(x,max(g.top(),min(top,g.bottom()-height)))
        rounded(self,19); self.move(target);self.show();self.raise_()
        c=self.content
        for signal in (c.list.model().rowsInserted,c.list.model().rowsRemoved,c.list.model().dataChanged,c.list.currentRowChanged,c.list.verticalScrollBar().valueChanged):
            signal.connect(self.laterShape)
        self.laterShape()

        self.content.list.setFocus(Qt.FocusReason.PopupFocusReason)
        if not getattr(QApplication.instance(),"still",False):glide(self,target-QPoint(0,5),target,115)
    def dismissPrivate(self):
        for m in self.findChildren(QMenu): m.close()
        if self.isVisible():self.hide()
    def hideEvent(self,e):
        super().hideEvent(e)
        if self.content:
            c=self.content;self.content=None;c.poll.stop();self.box.removeWidget(c);c.hide()
            c.list.blockSignals(True);c.list.clear();c.byid.clear();c.detail.clear();c.deleteLater()
    def keyPressEvent(self,e):
        if e.key()==Qt.Key.Key_Escape:
            self.hide();e.accept();return
        super().keyPressEvent(e)
    def mousePressEvent(self,e):
        if not self.rect().contains(e.position().toPoint()):
            bell=QRect(self.bell.mapToGlobal(QPoint()),self.bell.size())
            if bell.contains(e.globalPosition().toPoint()):
                self.setAttribute(Qt.WidgetAttribute.WA_NoMouseReplay)
        super().mousePressEvent(e)
    def laterShape(self,*_): QTimer.singleShot(0,self.reshape)
    def visibleIslands(self):
        c=self.content
        if not c:return []
        out=[];v=c.list.viewport()
        if c.list.isVisible() and c.list.count():
            area=v.rect();origin=v.mapTo(self,QPoint())
            for i in range(c.list.count()):
                row=c.list.visualItemRect(c.list.item(i))
                if row.top()>area.bottom():break
                if row.bottom()<area.top():continue
                q=row.intersected(area).translated(origin)
                if q.height()>6:out.append((QRectF(q).adjusted(2,2,-2,-2),18))
        for widget,r in ((c.more,14),(c.detail,12),(c.empty,18)):
            if widget is not None and widget.isVisible():
                pos=widget.mapTo(self,QPoint());box=QRectF(pos.x(),pos.y(),widget.width(),widget.height());out.append((box.adjusted(0,0,-.5,-.5),r))
        return out
    def reshape(self):
        if not self.isVisible():return
        c=self.content
        if c and c.list.count():
            rows=sum(c.list.item(i).sizeHint().height() for i in range(min(c.list.count(),4)))
            extra=(min(122,c.detail.sizeHint().height())+6) if c.detail.isVisible() else 0
            limit=self.bell.screen().geometry().bottom()-self.y()-4
            height=min(limit,rows+41+extra)
            if abs(self.height()-height)>1:self.setFixedHeight(height)
        path=QPainterPath()
        for box,r in self.visibleIslands():path.addRoundedRect(box,r,r)
        if not path.isEmpty():self.setMask(QRegion(path.toFillPolygon().toPolygon()))
        self.update()
    def moveEvent(self,e):
        super().moveEvent(e);QTimer.singleShot(0,self.update)
    def paintEvent(self,e):
        p=QPainter(self);self.material(p,self)
        if getattr(self,"lens",None):
            for box,r in self.visibleIslands():self.lens(p,self,box.adjusted(.8,.8,-.8,-.8),r-.8)
        p.end()
