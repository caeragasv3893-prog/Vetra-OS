"""Small native instruments for the Vetra status strip and quick panel."""
from __future__ import annotations

import re
from PyQt6.QtCore import Qt, QRectF, QPointF, QProcess, QProcessEnvironment, QTimer, QObject
from PyQt6.QtGui import QPainter, QColor, QPen, QPainterPath, QFont
from PyQt6.QtWidgets import QPushButton, QSlider
from art import cached_icon

A = Qt.AlignmentFlag
NOP = Qt.PenStyle.NoPen

def pen(ink, width=1.5):
    return QPen(QColor(ink), width, Qt.PenStyle.SolidLine,
                Qt.PenCapStyle.RoundCap, Qt.PenJoinStyle.RoundJoin)

def tint(color, alpha):
    c = QColor(color)
    c.setAlpha(alpha)
    return c

def emblem(p, box, name, ink):
    # QIcon.paint lets its engine choose the correct DPR for this device.
    if name == "ethernet":
        p.save()
        p.translate(box.left(),box.top())
        p.scale(box.width()/24,box.height()/24)
        p.setPen(pen(ink,1.65))
        p.setBrush(Qt.BrushStyle.NoBrush)
        p.drawRoundedRect(QRectF(2.5,4.5,19,12),2.2,2.2)
        for x in (7,10.5,14,17.5):
            p.drawLine(QPointF(x,5),QPointF(x,8.5))
        p.drawLine(QPointF(12,17),QPointF(12,19.5))
        p.drawLine(QPointF(8,19.5),QPointF(16,19.5))
        p.restore()
        return
    cached_icon(name, False, QColor(ink).name()).paint(p, box.toRect())

def prepare(widget):
    p = QPainter(widget)
    p.setRenderHint(QPainter.RenderHint.Antialiasing)
    p.setRenderHint(QPainter.RenderHint.TextAntialiasing)
    return p

def font(p, size, weight=QFont.Weight.Normal):
    f = QFont(p.font())
    f.setPointSizeF(size)
    f.setWeight(weight)
    p.setFont(f)

def contour(p, widget, box, radius=9):
    fg=widget.palette().windowText().color()
    p.setPen(NOP)
    if widget.isDown() or widget.underMouse():
        p.setBrush(tint(fg, 35 if widget.isDown() else 22))
        p.drawRoundedRect(box, radius, radius)
    if widget.hasFocus():
        p.setBrush(Qt.BrushStyle.NoBrush)
        p.setPen(pen(fg,1.3))
        p.drawRoundedRect(box.adjusted(1,1,-1,-1),radius-1,radius-1)

class StatusCluster(QPushButton):
    """Single consistent hit target for network, sound and the quick sheet."""
    def __init__(self):
        super().__init__()
        self.setFixedSize(82,32)
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        self.setAccessibleName("Abrir controlos rápidos")
        self.network = "offline"
        self.sound = None
        self.expanded = False
        self.setToolTip("Controlos rápidos")

    def setExpanded(self,value):
        if self.expanded==value:return
        self.expanded=value
        self.update()

    def paintEvent(self, _):
        p = prepare(self)
        r = QRectF(self.rect()).adjusted(1,1,-1,-1)
        fg = QColor("#f4f4f5")
        # No permanent enclosure on the desktop strip; only interaction feedback.
        if self.expanded:
            p.setPen(NOP)
            p.setBrush(tint(fg,22))
            p.drawRoundedRect(r,11,11)
        contour(p,self,r,11)
        emblem(p,QRectF(9,7,18,18),self.network,fg)
        p.save()
        if self.sound is None: p.setOpacity(.48)
        emblem(p,QRectF(34,7,18,18),self.sound or "audio",fg)
        p.restore()
        p.setBrush(Qt.BrushStyle.NoBrush)
        p.setPen(pen(fg,1.45))
        points=[QPointF(63,15),QPointF(66.5,18.5),QPointF(70,15)]
        if self.expanded:
            points=[QPointF(v.x(),33-v.y()) for v in points]
        p.drawPolyline(points)
        p.end()


class StripClock(QPushButton):
    """Two type sizes, one calendar target. The time never jumps sideways."""
    def __init__(self):
        super().__init__()
        self.setFixedSize(102,32)
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        self._value=("", "")
        self.setAccessibleName("Calendário")
        self.setToolTip("Abrir calendário")

    def setTime(self,date,time):
        if self._value != (date,time):
            self._value=(date,time)
            self.setAccessibleName(f"Calendário, {date}, {time}")
            self.update()

    def paintEvent(self,_):
        p=prepare(self)
        contour(p,self,QRectF(self.rect()).adjusted(1,1,-1,-1))
        fg=QColor("#f4f4f5")
        p.setPen(tint(fg,185))
        font(p,8.5)
        p.drawText(QRectF(0,0,47,self.height()), A.AlignCenter,self._value[0])
        x=48
        p.setPen(pen(tint(fg,66),1.0))
        p.drawLine(QPointF(x+.5,11),QPointF(x+.5,21))
        p.setPen(fg)
        font(p,10,QFont.Weight.DemiBold)
        p.drawText(QRectF(x+3,0,self.width()-x-3,self.height()),A.AlignCenter,self._value[1])
        p.end()


class QuickRow(QPushButton):
    def __init__(self,title,symbol,network=False):
        super().__init__(title)
        self.symbol=symbol
        self.detail=""
        self.network=network
        self.setCheckable(not network)
        self.setMinimumWidth(150)
        self.setFixedHeight(49 if network else 38)
        self.setAccessibleName(title)
        self.setCursor(Qt.CursorShape.PointingHandCursor)

    def paintEvent(self,_):
        p=prepare(self)
        r=QRectF(self.rect()).adjusted(1,1,-1,-1)
        fg=self.palette().windowText().color()
        bg=QColor("#181a1d" if fg.lightness()>127 else "#f8f8fa")
        contour(p,self,r)
        cy=self.height()/2
        emblem(p,QRectF(7,cy-9,18,18),self.symbol,fg)
        p.setPen(fg)
        if self.network:
            font(p,8.5)
            p.setPen(tint(fg,185))
            p.drawText(QRectF(31,2,self.width()-58,20),A.AlignVCenter,"Ligação de rede")
            font(p,10,QFont.Weight.DemiBold)
            p.setPen(fg)
            area=QRectF(31,20,self.width()-60,24)
            p.drawText(area,A.AlignVCenter,p.fontMetrics().elidedText(self.detail,Qt.TextElideMode.ElideRight,int(area.width())))
            p.setPen(pen(tint(fg,165),1.5))
            p.drawPolyline([QPointF(self.width()-16,cy-3),QPointF(self.width()-13,cy),QPointF(self.width()-16,cy+3)])
        else:
            font(p,self.font().pointSizeF() if self.font().pointSizeF()>0 else 10)
            area=QRectF(31,0,self.width()-71,self.height())
            p.drawText(area,A.AlignVCenter,p.fontMetrics().elidedText(self.text(),Qt.TextElideMode.ElideRight,int(area.width())))
            track=QRectF(self.width()-34,cy-7,25,14)
            p.setPen(pen(fg if self.isChecked() else tint(fg,130),1))
            p.setBrush(fg if self.isChecked() else tint(fg,12))
            p.drawRoundedRect(track,7,7)
            p.setPen(NOP)
            p.setBrush(bg if self.isChecked() else tint(fg,180))
            p.drawEllipse(QPointF(track.left()+(18 if self.isChecked() else 7),cy),4,4)
        p.end()


class Fader(QSlider):
    """Physical rail and value marks hit-tested in logical pixels, also keyboard operable."""
    def __init__(self,kind):
        super().__init__(Qt.Orientation.Vertical)
        self.kind=kind
        self.title="Brilho" if kind=="sun" else "Volume"
        self.setFixedSize(66,173)
        self.setFocusPolicy(Qt.FocusPolicy.StrongFocus)
        self.setCursor(Qt.CursorShape.SizeVerCursor)
        self.setAccessibleName(self.title)

    def rail(self):
        return QRectF(8,41,self.width()-16,self.height()-74)

    def moveTo(self,y):
        r=self.rail()
        amount=max(0.,min(1.,(r.bottom()-y)/r.height()))
        self.setValue(round(self.minimum()+(self.maximum()-self.minimum())*amount))

    def mousePressEvent(self,e):
        if e.button()==Qt.MouseButton.LeftButton:
            self.setFocus(Qt.FocusReason.MouseFocusReason)
            self.setSliderDown(True)
            self.moveTo(e.position().y())
            e.accept()
        else: super().mousePressEvent(e)

    def mouseMoveEvent(self,e):
        if self.isSliderDown(): self.moveTo(e.position().y())
        else: super().mouseMoveEvent(e)

    def mouseReleaseEvent(self,e):
        if e.button()==Qt.MouseButton.LeftButton and self.isSliderDown():
            self.moveTo(e.position().y())
            self.setSliderDown(False)
            e.accept()
        else: super().mouseReleaseEvent(e)

    def paintEvent(self,e):
        p=prepare(self)
        fg=self.palette().windowText().color()
        bg=QColor("#181a1d" if fg.lightness()>127 else "#f8f8fa")
        if not self.isEnabled(): p.setOpacity(.55)
        font(p,8.5)
        p.setPen(tint(fg,190))
        p.drawText(QRectF(0,0,self.width(),16),A.AlignCenter,self.title)
        font(p,11,QFont.Weight.DemiBold)
        p.setPen(fg)
        p.drawText(QRectF(0,15,self.width(),23),A.AlignCenter,
                   f"{self.value()}%" if self.isEnabled() else "—")
        r=self.rail()
        path=QPainterPath()
        path.addRoundedRect(r,12,12)
        p.fillPath(path,tint(fg,27 if self.underMouse() else 18))
        p.save()
        p.setClipPath(path)
        v=(self.value()-self.minimum())/max(1,self.maximum()-self.minimum())
        edge=r.bottom()-r.height()*v
        ink=fg
        if self.isEnabled():
            p.fillRect(QRectF(r.left(),edge,r.width(),r.bottom()-edge),ink)
        for i in range(1,10):
            y=r.top()+i*r.height()/10
            c=bg if self.isEnabled() and y>=edge else fg
            p.setPen(pen(tint(c,145),1))
            p.drawLine(QPointF(r.left()+6,y),QPointF(r.left()+(13 if i==5 else 9),y))
        p.restore()
        p.setBrush(Qt.BrushStyle.NoBrush)
        p.setPen(pen(tint(fg,165 if self.hasFocus() else 46),1.25 if self.hasFocus() else 1))
        p.drawPath(path)
        emblem(p,QRectF((self.width()-20)/2,self.height()-25,20,20),self.kind,fg)
        p.end()


def output_level(text):
    """Prefer the primary active output; ignore disconnected or inactive heads."""
    outputs=[]
    current=None
    for line in text.splitlines():
        if line and not line[0].isspace():
            match=re.match(r"^(\S+) connected (primary )?\d+x\d+[+-]\d+[+-]\d+",line)
            current=[match[1],bool(match[2]),None,True] if match else None
            if current: outputs.append(current)
        elif current is not None and line.strip().startswith("Gamma:"):
            try: current[3]=any(float(x)>0 for x in line.split(":",1)[1].strip().split(":"))
            except ValueError: pass
        elif current is not None and line.strip().startswith("Brightness:"):
            try: current[2]=round(float(line.split(":",1)[1])*100)
            except (ValueError, OverflowError): pass
    valid=[row for row in outputs if row[2] is not None and (row[3] or row[2]>0)]
    if not valid: return "",None
    chosen=next((x for x in valid if x[1]),valid[0])
    return chosen[0],chosen[2]

def volume_level(text):
    m=re.search(r"(?:^|\s)(\d{1,3})%",text)
    return int(m[1]) if m else None


class DeviceIO(QObject):
    """Read without blocking Qt and coalesce drags. At most one write per device at once."""
    def __init__(self,parent):
        super().__init__(parent)
        self.live=set()
        self.pending={}
        self.active=set()

    def query(self,args,done):
        p=QProcess(self)
        self.live.add(p)
        env=QProcessEnvironment.systemEnvironment()
        env.insert("LC_ALL","C")
        p.setProcessEnvironment(env)
        timer=QTimer(p)
        timer.setSingleShot(True)
        def finish(ok):
            if p not in self.live: return
            self.live.remove(p)
            timer.stop()
            output=bytes(p.readAllStandardOutput()).decode("utf-8","replace")
            p.deleteLater()
            done(output if ok else "")
        def timeout():
            if p in self.live: p.kill()
        p.finished.connect(lambda rc,status:finish(rc==0 and status==QProcess.ExitStatus.NormalExit))
        p.errorOccurred.connect(lambda err:finish(False) if err==QProcess.ProcessError.FailedToStart else None)
        timer.timeout.connect(timeout)
        timer.start(1400)
        p.start(args[0],list(args[1:]))

    def write(self,key,args):
        self.pending[key]=args
        if key in self.active: return
        self.active.add(key)
        def pump():
            if key not in self.pending:
                self.active.discard(key)
                return
            args=self.pending.pop(key)
            self.query(args,lambda _:QTimer.singleShot(70,pump))
        pump()
