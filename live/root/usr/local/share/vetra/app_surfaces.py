"""Small pieces of Vetra's native document and media desks."""
from PyQt6.QtCore import Qt, QRectF, QPointF, QSize, QEvent
from PyQt6.QtGui import (QColor, QPainter, QPainterPath, QLinearGradient, QRadialGradient,
                         QConicalGradient,QPen,QImage,QPalette,QFont)
from PyQt6.QtWidgets import QWidget,QLabel,QHBoxLayout,QVBoxLayout,QSizePolicy,QFrame


def text(value,role="body"):
    w=QLabel(value)
    w.setTextFormat(Qt.TextFormat.PlainText)
    w.setObjectName("desk"+role.capitalize())
    return w


class Elided(QLabel):
    def __init__(self,value,role="title"):
        super().__init__()
        self.setObjectName("desk"+role.capitalize())
        self.setTextFormat(Qt.TextFormat.PlainText)
        self.setSizePolicy(QSizePolicy.Policy.Ignored,QSizePolicy.Policy.Preferred)
        self.setAlignment(Qt.AlignmentFlag.AlignLeft|Qt.AlignmentFlag.AlignVCenter)
        self._full=""
        self.setText(value)
    def setText(self,value):
        self._full=value;self.setToolTip(value);self.refresh()
    def refresh(self):
        super().setText(self.fontMetrics().elidedText(self._full,Qt.TextElideMode.ElideRight,max(1,self.contentsRect().width())))
    def resizeEvent(self,event):
        super().resizeEvent(event);self.refresh()
    def changeEvent(self,event):
        super().changeEvent(event)
        if event.type()==QEvent.Type.FontChange and hasattr(self,"_full"):self.refresh()


class Heading(QWidget):
    """Document name and one line of details; native actions share the same row."""
    def __init__(self,title,meta):
        super().__init__()
        group=QVBoxLayout(self);group.setContentsMargins(0,0,0,0);group.setSpacing(0)
        self.title=Elided(title)
        self.meta=Elided(meta,"detail")
        group.addWidget(self.title);group.addWidget(self.meta)
        self.setMinimumWidth(84)
        self.setSizePolicy(QSizePolicy.Policy.Expanding,QSizePolicy.Policy.Preferred)
    def set(self,title,meta):
        self.title.setText(title);self.meta.setText(meta)


def apply_desk(window):
    """Palette-bound selectors remain readable if the user switches light/dark live."""
    window.setStyleSheet(window.styleSheet()+"""
      QLabel#deskTitle { font-size:19pt;font-weight:600;background:transparent;padding:0; }
      QLabel#deskDetail { font-size:9pt;color:palette(placeholder-text);background:transparent;padding:0; }
      QLabel#deskSection { font-size:12pt;font-weight:600;background:transparent;padding:0; }
      QLabel#deskMicro { font-size:8pt;font-weight:600;color:palette(placeholder-text);background:transparent;padding:0; }
      QFrame#deskPane { background:palette(base);border:0;border-radius:10px; }
      QListWidget#mediaQueue { background:transparent;border:none;padding:0;outline:none; }
      QListWidget#mediaQueue::item {border:1px solid transparent;border-radius:12px;padding:0;}
      QListWidget#mediaQueue::item:selected {background:palette(alternate-base);color:palette(text);}
      QTreeWidget#archiveContents {border:1px solid transparent;border-radius:8px;background:palette(base);padding:4px;}
      QTreeWidget#archiveContents::item {padding:5px;border-radius:5px;}
      QTreeWidget#archiveContents QHeaderView::section {padding:6px 8px;border:0;border-bottom:1px solid palette(alternate-base);color:palette(placeholder-text);background:palette(base);}
      QPushButton#deskTool {padding:0; border-radius:18px;border:1px solid transparent;background:transparent;}
      QPushButton#deskTool:hover {background:palette(alternate-base);}
      QPushButton#transport {padding:0;border-radius:20px;background:palette(alternate-base);border:1px solid transparent;}
      QTreeWidget#archiveContents:focus,QPushButton#deskTool:focus,QPushButton#transport:focus {border:1px solid palette(highlight);}
      QMainWindow[vetraContrast="true"] QFrame#deskPane,QMainWindow[vetraContrast="true"] QPushButton#transport,QMainWindow[vetraContrast="true"] QTreeWidget#archiveContents {border:1px solid palette(window-text);}
      QSlider#mediaSeek::groove:horizontal {height:4px;border-radius:2px;background:palette(alternate-base);}
      QSlider#mediaSeek::sub-page:horizontal {background:palette(text);border-radius:2px;}
      QSlider#mediaSeek::handle:horizontal {background:palette(text);border:0;width:10px;margin:-4px 0;border-radius:5px;}
    """)


class Sleeve(QWidget):
    """An original record sleeve for untagged files. Embedded art takes precedence."""
    def __init__(self):
        super().__init__()
        self.cover=QImage();self.phase=0
        self.setMinimumHeight(155)
        self.setSizePolicy(QSizePolicy.Policy.Expanding,QSizePolicy.Policy.Expanding)
    def setTrack(self,name):
        self.phase=sum(map(ord,name))%37;self.cover=QImage();self.update()
    def setCover(self,image):
        if isinstance(image,QImage) and not image.isNull():
            self.cover=image;self.update()
    def paintEvent(self,event):
        p=QPainter(self);p.setRenderHint(QPainter.RenderHint.Antialiasing);p.setRenderHint(QPainter.RenderHint.SmoothPixmapTransform)
        r=QRectF(self.rect()).adjusted(.5,.5,-.5,-.5);shape=QPainterPath();shape.addRoundedRect(r,16,16);p.setClipPath(shape)
        w,h=r.width(),r.height()
        if not self.cover.isNull():
            image=self.cover;cw,ch=image.width(),image.height()
            ratio=max(w/cw,h/ch);sw,sh=w/ratio,h/ratio
            p.drawImage(r,image,QRectF((cw-sw)/2,(ch-sh)/2,sw,sh))
        else:
            p.fillRect(r,QColor("#131222"))
            fog=QRadialGradient(QPointF(w*.79,h*.12),max(w*.76,h*.80))
            for stop,color in [(0,"#beb6ee"),(.23,"#7973b6"),(.56,"#43426d"),(1,"#171528")]:fog.setColorAt(stop,QColor(color))
            p.fillRect(r,fog)
            # One large tilted groove system, not a row of decorative cards.
            p.save();p.translate(w*.89,h*.21);p.rotate(-27+self.phase*.25)
            unit=max(w,h)*.69
            p.scale(1,.70)
            disc=QRadialGradient(QPointF(),unit)
            for stop,color in [(0,"#1b1a2e"),(.28,"#2c2846"),(.6,"#393652"),(.8,"#464160"),(.94,"#5d547c"),(.985,"#8b7eaf"),(1,"#bab5df")]:disc.setColorAt(stop,QColor(color))
            p.setPen(Qt.PenStyle.NoPen);p.setBrush(disc);p.drawEllipse(QPointF(),unit,unit)
            sweep=QConicalGradient(QPointF(),60.0)
            for stop,c in [(0,(197,203,255,25)),(.12,(159,167,241,26)),(.27,(165,166,235,5)),(.53,(225,213,255,5)),(.70,(201,197,245,67)),(.84,(154,142,213,10)),(1,(197,203,255,25))]:sweep.setColorAt(stop,QColor(*c))
            p.setBrush(Qt.BrushStyle.NoBrush);pen=QPen();pen.setBrush(sweep);pen.setWidthF(.85);p.setPen(pen)
            for n in range(6,99,2):
                rad=unit*n*.01;p.drawEllipse(QPointF(),rad,rad)
            p.restore()
        shade=QLinearGradient(0,0,0,h)
        shade.setColorAt(0,QColor(7,8,15,45));shade.setColorAt(.27,QColor(8,9,16,12));shade.setColorAt(.59,QColor(8,9,16,88));shade.setColorAt(1,QColor(8,9,15,236));p.fillRect(r,shade)
        p.end()
