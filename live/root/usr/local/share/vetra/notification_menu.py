"""Private, transient shell menu. Never a window-manager client or a launcher entry."""
from PyQt6.QtCore import Qt,QPoint,QRect,QTimer
from PyQt6.QtGui import QPainter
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
        self.content=None; self.box=QVBoxLayout(self); self.box.setContentsMargins(12,13,12,10)
    def toggle(self):
        if self.isVisible():self.hide()
        else:self.present()
    def present(self):
        if self.locked():self.dismissPrivate();return
        if self.isVisible():return
        self.content=NotificationCenter(self,menu=True);self.box.addWidget(self.content)
        g=self.bell.screen().geometry(); top=self.bell.window().frameGeometry().bottom()+7
        width=max(1,min(425,g.width()-14))
        height=min(max(223,150+min(4,self.content.list.count())*88),max(1,g.bottom()-top-12))
        self.setFixedSize(width,height)
        x=max(g.left()+6,min(self.bell.window().frameGeometry().right()-width+1,g.right()-width-6))
        target=QPoint(x,max(g.top(),min(top,g.bottom()-height)))
        rounded(self,19); self.move(target);self.show();self.raise_()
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
    def paintEvent(self,e):
        p=QPainter(self); self.material(p,self); p.end()
