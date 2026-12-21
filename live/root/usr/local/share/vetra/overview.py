"""Workspace and app surfaces shared by the Vetra overview."""
from pathlib import Path
from functools import lru_cache
import unicodedata
from PyQt6.QtCore import Qt,QRectF,QSize,QPoint
from PyQt6.QtGui import QPainter,QPainterPath,QFont,QColor,QPen,QLinearGradient,QImageReader,QPixmap
from PyQt6.QtWidgets import QPushButton,QApplication
from art import icon
from motion import tween

TITLES=("Pessoal","Trabalho","Estúdio")
def wallpaper(cfg,index):
    night=cfg.get("theme","Noite") in ("Noite","Ameixa","Contraste")
    default=(("Eclipse","Seda","Íris") if night else ("Luz","Giz","Maré"))[index]
    return cfg.get("wall") or str(Path(__file__).with_name(default+".jpg"))

def normalize(value):
    return "".join(c for c in unicodedata.normalize("NFD",value.casefold()) if not unicodedata.combining(c))

@lru_cache(12)
def preview(path,stamp):
    reader=QImageReader(path)
    reader.setAutoTransform(True)
    if reader.size().isValid():
        reader.setScaledSize(reader.size().scaled(QSize(780,480),Qt.AspectRatioMode.KeepAspectRatio))
    return QPixmap.fromImage(reader.read())

class Scene(QPushButton):
    def __init__(self,index,host):
        super().__init__(host)
        self.index=index
        self.host=host
        self.names=[]
        self.over=0.
        self.target=False
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        self.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        self.clicked.connect(lambda:host.switch(index))
        self.setToolTip(f"{TITLES[index]}   ·   Ctrl + {index+1}")
        self.setAccessibleName(TITLES[index])

    def sync(self,cfg,names,active):
        path=wallpaper(cfg,self.index)
        try: stamp=Path(path).stat().st_mtime_ns
        except OSError: stamp=0
        self.pix=preview(path,stamp)
        self.active=active
        self.names=names
        self.update()

    def enterEvent(self,e): self.zoom(1.)
    def leaveEvent(self,e): self.zoom(0.)

    def zoom(self,to):
        start=self.over
        def step(t):
            self.over=start+(to-start)*t
            self.update()
        tween(self,"_zoom",250,step)

    def paintEvent(self,e):
        if not hasattr(self,"pix"): return
        p=QPainter(self)
        p.setRenderHints(QPainter.RenderHint.Antialiasing|QPainter.RenderHint.SmoothPixmapTransform)
        r=QRectF(self.rect()).adjusted(5,5,-5,-5)
        small=r.height()<145
        rad=18 if small else 24
        clip=QPainterPath()
        clip.addRoundedRect(r,rad,rad)
        p.setClipPath(clip)
        p.fillRect(r,QColor("#191b26"))
        if not self.pix.isNull():
            f=max(r.width()/self.pix.width(),r.height()/self.pix.height())*(1+.05*self.over)
            img=QRectF(0,0,self.pix.width()*f,self.pix.height()*f)
            img.moveCenter(r.center())
            p.drawPixmap(img,self.pix,QRectF(self.pix.rect()))
        shade=QLinearGradient(0,r.top(),0,r.bottom())
        shade.setColorAt(0,QColor(3,5,15,66))
        shade.setColorAt(.38,QColor(3,5,15,8))
        shade.setColorAt(1,QColor(3,5,15,205))
        p.fillRect(r,shade)
        pad=14 if small else 20
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(QColor(3,5,15,104))
        p.drawRoundedRect(pad+4,pad+3,28,23,8,8)
        p.setPen(QColor("white"))
        p.setFont(QFont("Noto Sans",9,QFont.Weight.DemiBold))
        p.drawText(QRectF(pad+4,pad+3,28,23),Qt.AlignmentFlag.AlignCenter,str(self.index+1))
        if self.active:
            p.setBrush(QColor("white"))
            p.setPen(Qt.PenStyle.NoPen)
            p.drawEllipse(self.width()-pad-15,pad+10,8,8)
        p.setPen(QColor("white"))
        p.setFont(QFont("Noto Sans",13 if small else 17,QFont.Weight.DemiBold))
        p.drawText(pad+5,self.height()-pad-6,TITLES[self.index] if not self.target else "Abrir aqui")
        size=19 if small else 25
        for n,key in enumerate(reversed(self.names[:3])):
            p.drawPixmap(self.width()-pad-6-size-n*(size+3),self.height()-pad-size-2,icon(key,True).pixmap(size,size))
        p.setClipping(False)
        outline=QColor(self.palette().windowText())
        outline.setAlpha(255 if self.target else 195 if self.active else int(25+90*self.over))
        p.setPen(QPen(outline,3 if self.target else 1.6))
        p.setBrush(Qt.BrushStyle.NoBrush)
        edge=3 if self.active or self.target else 0
        p.drawRoundedRect(r.adjusted(-edge,-edge,edge,edge),rad+edge,rad+edge)
        p.end()

class LaunchItem(QPushButton):
    def __init__(self,index,host):
        super().__init__(host)
        self.host=host
        self.index=index
        self.start=None
        self.dragging=False
        self.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        self.clicked.connect(lambda:host.select(index))
        self.setContextMenuPolicy(Qt.ContextMenuPolicy.CustomContextMenu)
        self.customContextMenuRequested.connect(lambda pos:host.options(index,pos))

    def mousePressEvent(self,e):
        if e.button()==Qt.MouseButton.LeftButton:
            self.start=e.globalPosition().toPoint()
        super().mousePressEvent(e)

    def mouseMoveEvent(self,e):
        if self.start is None: return
        point=e.globalPosition().toPoint()
        if (point-self.start).manhattanLength()>QApplication.startDragDistance():
            self.dragging=True
        if self.dragging: self.host.drag(self,point)

    def mouseReleaseEvent(self,e):
        self.start=None
        if self.dragging:
            self.dragging=False
            self.setDown(False)
            self.host.drop(self,e.globalPosition().toPoint())
        else: super().mouseReleaseEvent(e)

    def paintEvent(self,e):
        if not self.isEnabled(): return
        p=QPainter(self)
        p.setRenderHints(QPainter.RenderHint.Antialiasing|QPainter.RenderHint.SmoothPixmapTransform)
        if self.underMouse() or self.host.cursorIndex==self.index:
            fill=self.palette().windowText().color()
            fill.setAlpha(38 if self.isDown() else 22)
            p.setBrush(fill)
            p.setPen(Qt.PenStyle.NoPen)
            p.drawRoundedRect(self.rect(),17,17)
        if self.dragging: p.setOpacity(.4)
        sz=min(58,self.height()-37)
        if self.isDown(): sz-=4
        p.drawPixmap((self.width()-sz)//2,(self.height()-sz-24)//2,self.icon().pixmap(sz,sz))
        p.setPen(self.palette().windowText().color())
        text=self.fontMetrics().elidedText(self.text(),Qt.TextElideMode.ElideMiddle,self.width()-7)
        p.drawText(self.rect().adjusted(0,self.height()-29,0,-5),Qt.AlignmentFlag.AlignCenter,text)
        p.end()
