"""Client-side Vetra window border, controls and resizing."""
import subprocess
from motion import shine,glide
from PyQt6.QtCore import Qt, QPoint, QRect, QSize
from PyQt6.QtGui import QRegion, QPainterPath
from PyQt6.QtWidgets import QApplication,QMainWindow,QWidget,QHBoxLayout,QVBoxLayout,QLabel,QPushButton,QFrame
from art import icon

STYLE="""
QWidget { color:#202631; font:10pt 'Noto Sans'; }
QMainWindow { background:#f7f8fb; }
QFrame#outer { background:#f7f8fb; border:1px solid #aeb8c9; border-radius:14px; }
QWidget#caption { background:transparent; }
QPushButton { background:transparent; border:none; border-radius:7px; padding:8px 11px; }
QPushButton:hover { background:#e4e9f2; }
QPushButton:pressed { background:#d3dcef; }
QPushButton#primary { background:#3562d3; color:white; }
QPushButton#primary:hover { background:#234cae; }
QPushButton#close:hover { background:#ffc7c6; }
QLabel#title { font-size:15pt; font-weight:600; }
QLabel#muted { color:#58677c; }
QLineEdit,QComboBox,QTextEdit,QPlainTextEdit,QListWidget,QTableWidget {
    background:white; padding:7px; border:1px solid #d6dbe4; border-radius:8px;
    selection-background-color:#3765d6; selection-color:white; }
QLineEdit:focus,QPlainTextEdit:focus { border-color:#4b78e1; }
QHeaderView::section { border:none; padding:6px; background:#e8ecf3; }
QSlider::groove:horizontal { height:5px; background:#d6dce6; }
QSlider::sub-page:horizontal { background:#3466dd; }
QSlider::handle:horizontal { background:white; border:1px solid #aab4c4; width:17px; margin:-7px 0; border-radius:9px; }
"""

def rounded(w,r=19):
    path=QPainterPath()
    path.addRoundedRect(0.,0.,float(w.width()),float(w.height()),r,r)
    w.setMask(QRegion(path.toFillPolygon().toPolygon()))

class Caption(QWidget):
    def __init__(self,owner,title,name):
        super().__init__()
        self.owner=owner
        self.drag=None
        self.setObjectName("caption")
        self.setFixedHeight(46)
        row=QHBoxLayout(self)
        row.setContentsMargins(10,0,2,0)
        row.setSpacing(2)
        logo=QLabel()
        logo.setPixmap(icon(name,True).pixmap(20,20))
        row.addWidget(logo)
        row.addSpacing(7)
        self.title=QLabel(title)
        row.addWidget(self.title)
        row.addStretch()
        for glyph,tip,fn in [("min","Minimizar",owner.showMinimized),("max","Maximizar ou restaurar",self.toggle),("close","Fechar",owner.close)]:
            b=QPushButton(icon(glyph),"")
            b.setIconSize(QSize(16,16))
            b.setObjectName(glyph)
            b.setFixedSize(34,32)
            b.setStyleSheet("padding:0;border-radius:15px;")
            b.setToolTip(tip)
            b.setFocusPolicy(Qt.FocusPolicy.NoFocus)
            b.clicked.connect(fn)
            row.addWidget(b)

    def toggle(self):
        subprocess.Popen(["wmctrl","-ir",hex(int(self.owner.winId())),"-b","toggle,maximized_vert,maximized_horz"])

    def mousePressEvent(self,e):
        if e.button()==Qt.MouseButton.LeftButton:
            self.drag=e.globalPosition().toPoint()-self.owner.pos()

    def mouseMoveEvent(self,e):
        if self.drag is None: return
        pos=e.globalPosition().toPoint()-self.drag
        geom=QApplication.primaryScreen().geometry()
        self.owner.move(max(70-self.owner.width(),min(geom.width()-70,pos.x())),
                        max(0,min(geom.height()-96,pos.y())))

    def mouseDoubleClickEvent(self,e):
        if e.button()==Qt.MouseButton.LeftButton:
            self.drag=None
            self.toggle()

    def mouseReleaseEvent(self,e):
        if self.drag is not None:
            pos=e.globalPosition().toPoint()
            width=QApplication.primaryScreen().geometry().width()
            key="Left" if pos.x()<6 else "Right" if pos.x()>=width-6 else "Up" if pos.y()<5 else None
            if key: subprocess.Popen(["xdotool","key","super+"+key])
        self.drag=None

class Window(QMainWindow):
    def __init__(self,title,name,width=820,height=545):
        super().__init__(None,Qt.WindowType.FramelessWindowHint|Qt.WindowType.Window)
        self.setWindowTitle(title)
        self.setWindowIcon(icon(name,True))
        self.on_close=None
        self.setMouseTracking(True)
        self.sizing=None
        self.container=QWidget()
        self.container.setObjectName("container")
        self.column=QVBoxLayout(self.container)
        self.column.setSpacing(0)
        self.column.setContentsMargins(0,0,0,0)
        self.caption=Caption(self,title,name)
        self.column.addWidget(self.caption)
        self.setCentralWidget(self.container)
        self.container.setAttribute(Qt.WidgetAttribute.WA_StyledBackground,False)
        self.setContentsMargins(7,5,7,7)
        screen=QApplication.primaryScreen().geometry()
        self.resize(min(width,screen.width()-48),min(height,screen.height()-154))
        self.setMinimumSize(min(380,width),min(260,height))

    def showEvent(self,event):
        super().showEvent(event)
        if not event.spontaneous():
            target=self.container.pos()
            glide(self.container,target+QPoint(0,12),target)
            shine(self,540,19)

    def content(self,widget):
        self.column.addWidget(widget,1)

    def resizeEvent(self,e):
        super().resizeEvent(e)
        if self.width()>=QApplication.primaryScreen().geometry().width(): self.clearMask()
        else: rounded(self)

    def closeEvent(self,e):
        if self.on_close and not self.on_close():
            e.ignore()
        else:
            super().closeEvent(e)

    def edges(self,p):
        x=-1 if p.x()<6 else (1 if p.x()>=self.width()-6 else 0)
        y=-1 if p.y()<6 else (1 if p.y()>=self.height()-6 else 0)
        return x,y

    def mousePressEvent(self,e):
        x,y=self.edges(e.position())
        if (x or y) and e.button()==Qt.MouseButton.LeftButton:
            self.sizing=(x,y,e.globalPosition().toPoint(),self.geometry())

    def mouseMoveEvent(self,e):
        if not self.sizing:
            x,y=self.edges(e.position())
            shape=Qt.CursorShape
            self.setCursor(shape.SizeFDiagCursor if x*y>0 else shape.SizeBDiagCursor if x*y<0 else
                           shape.SizeHorCursor if x else shape.SizeVerCursor if y else shape.ArrowCursor)
            return
        x,y,origin,geo=self.sizing
        delta=e.globalPosition().toPoint()-origin
        rect=QRect(geo)
        if x<0: rect.setLeft(min(geo.right()-self.minimumWidth()+1,geo.left()+delta.x()))
        if x>0: rect.setWidth(max(self.minimumWidth(),geo.width()+delta.x()))
        if y<0: rect.setTop(max(0,min(geo.bottom()-self.minimumHeight()+1,geo.top()+delta.y())))
        if y>0: rect.setHeight(max(self.minimumHeight(),geo.height()+delta.y()))
        self.setGeometry(rect)

    def mouseReleaseEvent(self,e):
        self.sizing=None
