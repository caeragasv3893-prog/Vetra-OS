"""Volume tab that grows out of the right screen edge when the volume changes."""
from control_strip import volume_level
from PyQt6.QtCore import QProcess,QProcessEnvironment,pyqtSignal,QRectF,Qt,QTimer,QVariantAnimation,QEasingCurve
from PyQt6.QtGui import QColor,QPainter,QPainterPath,QRegion
from PyQt6.QtWidgets import QApplication,QWidget
from art import cached_icon

W,H=66,280

class VolumeEdge(QWidget):
    levelChanged=pyqtSignal(int,bool)
    def __init__(self,flags,obscured,io):
        super().__init__(None,flags)
        self.obscured=obscured;self.value=None;self.muted=False;self.shown=0.
        self.setAccessibleName("Volume")
        self.setAttribute(Qt.WidgetAttribute.WA_ShowWithoutActivating)
        self.setAttribute(Qt.WidgetAttribute.WA_OpaquePaintEvent)
        self.setFixedSize(W,H)
        self.anim=QVariantAnimation(self,duration=220)
        self.anim.setEasingCurve(QEasingCurve.Type.OutCubic)
        self.anim.valueChanged.connect(self.slide)
        self.anim.finished.connect(lambda:self.hide() if not self.shown else None)
        self.away=QTimer(self,singleShot=True,interval=1600)
        self.away.timeout.connect(lambda:self.to(0.))
        self.io=io
        self.reading=False
        self.debounce=QTimer(self,singleShot=True,interval=55)
        self.debounce.timeout.connect(self.query)
        self.setMask(QRegion(self.shape().toFillPolygon().toPolygon()))
        self.events=QProcess(self)
        env=QProcessEnvironment.systemEnvironment()
        env.insert("LC_ALL","C")
        self.events.setProcessEnvironment(env)
        self.events.readyReadStandardOutput.connect(self.changed)
        self.events.start("pactl",["subscribe"])
        self.query()

    def changed(self):
        while self.events.canReadLine():
            line=bytes(self.events.readLine())
            if b"on sink #" in line or b"on server #" in line:
                self.debounce.start()

    def query(self):
        # Wait for the final drag write before accepting readings from pactl.
        if self.reading or "volume" in self.io.active:
            self.debounce.start()
            return
        self.reading=True
        def volume(text):
            level=volume_level(text)
            if level is None:
                self.reading=False
                return
            def mute(answer):
                self.reading=False
                if not answer or "volume" in self.io.active:return
                state=(level,answer.strip().endswith("yes"))
                first=self.value is None
                if state==(self.value,self.muted):return
                self.value,self.muted=state
                self.levelChanged.emit(*state)
                self.update()
                if not first and not QApplication.activePopupWidget():self.pop()
            self.io.query(("pactl","get-sink-mute","@DEFAULT_SINK@"),mute)
        self.io.query(("pactl","get-sink-volume","@DEFAULT_SINK@"),volume)

    def dismiss(self):
        self.anim.stop()
        self.away.stop()
        self.shown=0.
        if self.isVisible(): self.hide()

    def pop(self):
        if self.obscured(): return
        if not self.isVisible():
            self.slide(0.)
            self.show()
            self.raise_()
        self.to(1.)
        if not self.underMouse():self.away.start()

    def to(self,end):
        if self.anim.state().value and self.anim.endValue()==end:return
        self.anim.stop()
        if self.shown==end or getattr(QApplication.instance(),"still",False):
            self.slide(end)
            if not end:self.hide()
            return
        self.anim.blockSignals(True)
        self.anim.setStartValue(self.shown)
        self.anim.setEndValue(end)
        self.anim.blockSignals(False)
        self.anim.start()

    def slide(self,t):
        self.shown=float(t)
        g=QApplication.primaryScreen().geometry()
        self.move(g.right()+1-round(W*self.shown),g.center().y()-H//2)

    def shape(self):
        p=QPainterPath();p.moveTo(W,0)
        p.cubicTo(W,30,0,18,0,54);p.lineTo(0,H-54)
        p.cubicTo(0,H-18,W,H-30,W,H);p.closeSubpath();return p

    def set_from(self,y):
        value=max(0,min(100,round((H-52-y)/(H-104)*100)))
        if value==self.value:return
        self.value=value
        self.update()
        self.io.write("volume",("pactl","set-sink-volume","@DEFAULT_SINK@",f"{value}%"))
        self.debounce.start()

    def mousePressEvent(self,e):
        if e.button()==Qt.MouseButton.LeftButton:self.set_from(e.position().y())
    def mouseMoveEvent(self,e):
        if e.buttons() & Qt.MouseButton.LeftButton:self.set_from(e.position().y())
    def enterEvent(self,e): self.away.stop()
    def leaveEvent(self,e): self.away.start()

    def paintEvent(self,e):
        p=QPainter(self);p.setRenderHint(QPainter.RenderHint.Antialiasing)
        p.fillRect(e.rect(),Qt.GlobalColor.black)
        track=QRectF(10,52,46,H-104)
        clip=QPainterPath();clip.addRoundedRect(track,16,16)
        p.setClipPath(clip);p.fillRect(track,QColor("#2a2a2e"))
        level=0 if self.muted else min(100,self.value or 0)
        fill=track.height()*level/100
        p.fillRect(QRectF(track.left(),track.bottom()-fill,track.width(),fill),QColor("#f4f4f5"))
        ink="#55555c" if fill>40 else "#f4f4f5"
        cached_icon("mute" if self.muted else "audio",False,ink).paint(p,22,int(track.bottom())-34,22,22)
        p.end()
