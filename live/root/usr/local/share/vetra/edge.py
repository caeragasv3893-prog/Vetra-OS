"""Volume tab that grows out of the right screen edge when the volume changes."""
import re
from PyQt6.QtCore import QProcess,QRectF,Qt,QTimer,QVariantAnimation,QEasingCurve
from PyQt6.QtGui import QColor,QPainter,QPainterPath,QRegion
from PyQt6.QtWidgets import QApplication,QWidget
from art import cached_icon

W,H=66,280

class VolumeEdge(QWidget):
    def __init__(self,flags,obscured):
        super().__init__(None,flags)
        self.obscured=obscured;self.value=None;self.muted=False;self.shown=0.
        self.setAccessibleName("Volume")
        self.setAttribute(Qt.WidgetAttribute.WA_ShowWithoutActivating)
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground)
        self.setFixedSize(W,H)
        self.anim=QVariantAnimation(self,duration=220)
        self.anim.setEasingCurve(QEasingCurve.Type.OutCubic)
        self.anim.valueChanged.connect(self.slide)
        self.anim.finished.connect(lambda:self.hide() if not self.shown else None)
        self.away=QTimer(self,singleShot=True,interval=1600)
        self.away.timeout.connect(lambda:self.to(0.))
        self.events=QProcess(self)
        self.events.readyReadStandardOutput.connect(self.changed)
        self.events.start("pactl",["subscribe"])
        self.query()

    def changed(self):
        if b"on sink #" in bytes(self.events.readAllStandardOutput()): self.query()

    def query(self):
        p=QProcess(self)
        def done(*_):
            out=bytes(p.readAllStandardOutput()).decode("utf8","replace");p.deleteLater()
            level=re.search(r"(\d+)%",out)
            if not level: return
            state=(int(level[1]),"yes" in out)
            first=self.value is None
            if state==(self.value,self.muted): return
            self.value,self.muted=state;self.update()
            if not first: self.pop()
        p.finished.connect(done)
        p.start("sh",["-c","pactl get-sink-volume @DEFAULT_SINK@; pactl get-sink-mute @DEFAULT_SINK@"])

    def pop(self):
        if self.obscured(): return
        self.show();self.raise_();self.to(1.);self.away.start()

    def to(self,end):
        self.anim.stop()
        if getattr(QApplication.instance(),"still",False):
            self.slide(end)
            if not end: self.hide()
            return
        self.anim.setStartValue(self.shown);self.anim.setEndValue(end);self.anim.start()

    def slide(self,t):
        self.shown=float(t)
        g=QApplication.primaryScreen().geometry()
        self.move(g.right()+1-round(W*self.shown),g.center().y()-H//2)
        self.setMask(QRegion(self.shape().toFillPolygon().toPolygon()))

    def shape(self):
        p=QPainterPath();p.moveTo(W,0)
        p.cubicTo(W,30,0,18,0,54);p.lineTo(0,H-54)
        p.cubicTo(0,H-18,W,H-30,W,H);p.closeSubpath();return p

    def set_from(self,y):
        value=max(0,min(100,round((H-52-y)/(H-104)*100)))
        self.value=value;self.update();self.away.start()
        QProcess.startDetached("pactl",["set-sink-volume","@DEFAULT_SINK@",f"{value}%"])

    def mousePressEvent(self,e): self.set_from(e.position().y())
    def mouseMoveEvent(self,e): self.set_from(e.position().y())
    def enterEvent(self,e): self.away.stop()
    def leaveEvent(self,e): self.away.start()

    def paintEvent(self,e):
        p=QPainter(self);p.setRenderHint(QPainter.RenderHint.Antialiasing)
        p.fillPath(self.shape(),QColor("#000000"))
        track=QRectF(10,52,46,H-104)
        clip=QPainterPath();clip.addRoundedRect(track,16,16)
        p.setClipPath(clip);p.fillRect(track,QColor("#2a2a2e"))
        level=0 if self.muted else min(100,self.value or 0)
        fill=track.height()*level/100
        p.fillRect(QRectF(track.left(),track.bottom()-fill,track.width(),fill),QColor("#f4f4f5"))
        ink="#55555c" if fill>40 else "#f4f4f5"
        cached_icon("mute" if self.muted else "audio",False,ink).paint(p,22,int(track.bottom())-34,22,22)
        p.end()
