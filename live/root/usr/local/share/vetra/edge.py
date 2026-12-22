"""Volume tab that grows out of the right screen edge when the volume changes."""
import shell_shape
from control_strip import volume_level
from PyQt6.QtCore import QProcess,QProcessEnvironment,pyqtSignal,QRectF,Qt,QTimer,QVariantAnimation,QEasingCurve
from PyQt6.QtGui import QColor,QPainter,QPainterPath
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
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground)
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
        self._surfacePath=self.shape();shell_shape.custom(self,[self._surfacePath],"volume")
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
        shell_shape.custom(self,[self._surfacePath],"volume");shell_shape.clear(p,self,"black")
        p.fillPath(self._surfacePath,Qt.GlobalColor.black)
        track=QRectF(10,52,46,H-104)
        clip=QPainterPath();clip.addRoundedRect(track,16,16)
        p.setClipPath(clip);p.fillRect(track,QColor("#2a2a2e"))
        level=0 if self.muted else min(100,self.value or 0)
        fill=track.height()*level/100
        p.fillRect(QRectF(track.left(),track.bottom()-fill,track.width(),fill),QColor("#f4f4f5"))
        ink="#55555c" if fill>40 else "#f4f4f5"
        cached_icon("mute" if self.muted else "audio",False,ink).paint(p,22,int(track.bottom())-34,22,22)
        p.end()


from PyQt6.QtCore import QPoint
from PyQt6.QtGui import QCursor, QFont
from data import prefs, modify
from notifications import quiet
from motion import tween


class ModeEdge(QWidget):
    """The middle of the right edge is a dwell target, never an input trap."""
    labels=("Não incomodar","Pessoal","Trabalho","Estúdio","Volume")
    icons=("focus-moon","focus-person","focus-work","personal","audio")
    colors=("#ad98ff","#79c5ff","#da91ff","#65e8c1","#f5f5f5")

    def __init__(self,flags,panel,switch):
        super().__init__(None,flags)
        self.panel=panel
        self.switch=switch
        self.setWindowTitle("Vetra · Modos")
        self.setAccessibleName("Modos e volume")
        self.setAttribute(Qt.WidgetAttribute.WA_ShowWithoutActivating)
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground)
        self.setMouseTracking(True)
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        self.setFixedSize(206,306)
        self.hovered=-1
        self.amount=0.
        self.pending=QTimer(self,singleShot=True,interval=180)
        self.pending.timeout.connect(self.check)
        self.hold=QTimer(self,singleShot=True,interval=330)
        self.hold.timeout.connect(self.checkOutside)
        self.latched=False
        self.blocked=False

    def near(self):
        g=QApplication.primaryScreen().geometry()
        point=QCursor.pos()
        return g.contains(point) and point.x()>=g.right()-2 and abs(point.y()-g.center().y())<105

    def allowed(self):
        return (not self.blocked and not self.panel.visibility.obscured()
                and not self.panel.volume_edge.isVisible()
                and not QApplication.activePopupWidget() and not QApplication.mouseButtons())

    def poll(self,fullscreen):
        self.blocked=fullscreen or not self.panel.visibilityForModes()
        if not self.near():self.latched=False
        if self.isVisible():
            if not self.allowed():self.dismiss()
            else:self.update()
        elif self.near() and not self.latched and self.allowed() and not self.pending.isActive():
            self.pending.start()

    def check(self):
        if self.near() and self.allowed():self.present()

    def present(self):
        g=QApplication.primaryScreen().geometry()
        self.move(g.right()+1-self.width(),g.center().y()-self.height()//2)
        self.closing=False
        self.latched=True
        self.hovered=-1
        self.reveal(.02)
        self.show()
        self.raise_()
        tween(self,"_animation",195,self.reveal)
        self.hold.start()

    def dismiss(self):
        self.pending.stop()
        self.hold.stop()
        if self.isVisible():
            if getattr(self,"_animation",None):self._animation.stop()
            self.hide()
        self.hovered=-1

    def reveal(self,t):
        self.amount=t
        w,h=self.width(),self.height()
        x=w-max(1,round(56*t))
        path=QPainterPath()
        path.moveTo(w,0)
        path.cubicTo(w,32,x,17,x,55)
        path.lineTo(x,h-55)
        path.cubicTo(x,h-17,w,h-32,w,h)
        path.closeSubpath()
        self._surfacePaths=[path]
        if self.hovered>=0:
            bubble=QPainterPath();bubble.addRoundedRect(self.labelBox(),16,16)
            self._surfacePaths.append(bubble)
        self._surfaceToken=(x,self.hovered)
        shell_shape.custom(self,self._surfacePaths,self._surfaceToken)
        self.update()

    def labelBox(self):
        return QRectF(2,45+46*self.hovered,138,32)

    def updateHover(self,point):
        self.hold.stop()
        if point.x()<self.width()-56:return
        i=(point.y()-38)//46
        if i not in range(5):i=-1
        if i!=self.hovered:
            self.hovered=i
            self.reveal(self.amount)

    def enterEvent(self,e):
        if getattr(self,"closing",False):
            self.closing=False
            start=self.amount
            tween(self,"_animation",125,lambda t:self.reveal(start+(1-start)*t))
        self.updateHover(e.position().toPoint())
    def mouseMoveEvent(self,e):self.updateHover(e.position().toPoint())
    def leaveEvent(self,e):self.hold.start()
    def checkOutside(self):
        pos=self.mapFromGlobal(QCursor.pos()).toPointF()
        if any(path.contains(pos) for path in self._surfacePaths):return
        self.hovered=-1
        start=self.amount
        self.closing=True
        def close(t):
            if t>=1:self.hide()
            else:self.reveal(start*(1-t))
        tween(self,"_animation",150,close)

    def mousePressEvent(self,e):
        if e.button()!=Qt.MouseButton.LeftButton:return
        self.updateHover(e.position().toPoint())
        i=self.hovered
        if i<0:return
        if i==0:
            modify(quiet=not quiet(prefs()),quiet_until=0)
            self.update()
        elif i==4:
            self.dismiss()
            if self.panel.volume_edge.value is None:self.panel.toggle(self.panel.quick)
            else:self.panel.volume_edge.pop()
        else:
            self.dismiss()
            self.switch(i-1)

    def paintEvent(self,e):
        p=QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        shell_shape.custom(self,self._surfacePaths,self._surfaceToken);shell_shape.clear(p,self,"black")
        for path in self._surfacePaths:p.fillPath(path,Qt.GlobalColor.black)
        muted=quiet(prefs())
        if self.hovered>=0:
            f=p.font()
            f.setPixelSize(13)
            f.setWeight(QFont.Weight.DemiBold)
            p.setFont(f)
            p.setPen(QColor("#ffffff"))
            text="Ativar avisos" if self.hovered==0 and muted else self.labels[self.hovered]
            p.drawText(self.labelBox(),Qt.AlignmentFlag.AlignCenter,text)
        x=self.width()-round(56*self.amount)+28
        for i,k in enumerate(self.icons):
            y=61+i*46
            active=(i==0 and muted) or (1<=i<=3 and self.panel.workspace==i-1)
            if active or i==self.hovered:
                p.setPen(Qt.PenStyle.NoPen)
                p.setBrush(QColor(255,255,255,45 if i==self.hovered else 28))
                p.drawEllipse(QRectF(x-19,y-19,38,38))
            if i==4 and self.panel.volume_edge.muted:k="mute"
            cached_icon(k,False,self.colors[i]).paint(p,x-12,y-12,24,24)
        p.end()
