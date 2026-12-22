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
    if name=="bluetooth":
        p.save();p.translate(box.x(),box.y());p.scale(box.width()/24,box.height()/24)
        path=QPainterPath();path.moveTo(6,7);path.lineTo(17,17);path.lineTo(11,22);path.lineTo(11,2);path.lineTo(17,7);path.lineTo(6,17)
        p.setPen(pen(ink,1.8));p.setBrush(Qt.BrushStyle.NoBrush);p.drawPath(path);p.restore();return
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
        fg = getattr(self,"stripInk",QColor("#f4f4f5"))
        # No permanent enclosure on the desktop strip; only interaction feedback.
        if self.expanded:
            p.setPen(NOP)
            p.setBrush(tint(fg,22))
            p.drawRoundedRect(r,11,11)
        contour(p,self,r,11)
        if self.width()>46:
            emblem(p,QRectF(9,7,18,18),self.network,fg)
            p.save()
            if self.sound is None: p.setOpacity(.48)
            emblem(p,QRectF(34,7,18,18),self.sound or "audio",fg)
            p.restore()
        else:p.translate(-53,0)
        p.setBrush(Qt.BrushStyle.NoBrush)
        p.setPen(pen(fg,1.45))
        # Twin switches, visible at a glance and painted at the device pixel ratio.
        p.drawRoundedRect(QRectF(58.5,9.5,16,5.4),2.7,2.7)
        p.drawRoundedRect(QRectF(58.5,18.3,16,5.4),2.7,2.7)
        p.setBrush(fg);p.setPen(NOP)
        p.drawEllipse(QRectF(60.3,10.6,3.4,3.4));p.drawEllipse(QRectF(69,19.3,3.4,3.4))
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
        fg=getattr(self,"stripInk",QColor("#f4f4f5"))
        font(p,10.5,QFont.Weight.Medium);p.setPen(fg)
        text=self._value[1] if self.width()<75 else "  ".join(self._value)
        p.drawText(QRectF(self.rect()),A.AlignCenter,text);p.end()


class QuickRow(QPushButton):
    """One native, keyboard-accessible module in the Control Centre."""
    def __init__(self,title,symbol,network=False):
        super().__init__(title);self.symbol=symbol;self.detail="";self.network=network
        self.setCheckable(not network);self.setMinimumWidth(118);self.setFixedHeight(64)
        self.setAccessibleName(title);self.setFocusPolicy(Qt.FocusPolicy.StrongFocus)
        self.setCursor(Qt.CursorShape.PointingHandCursor)
    def paintEvent(self,e):
        p=prepare(self);r=QRectF(self.rect()).adjusted(1,1,-1,-1);fg=QColor(self.property("controlInk") or self.palette().windowText().color())
        dark=fg.lightness()>127
        on=self.isChecked() or self.network and bool(getattr(self,"online",False))
        kind=getattr(self,"shape","capsule");w,h=self.width(),self.height()
        translucent=QColor(255,255,255,35 if dark else 85)
        if self.underMouse():translucent.setAlpha(min(255,translucent.alpha()+26))
        if self.property("baseByParent"):
            if self.isDown() or self.underMouse():
                p.setPen(NOP);p.setBrush(tint(fg,28 if self.isDown() else 13));p.drawRoundedRect(r,r.height()/2,r.height()/2)
        elif kind!="row":
            p.setPen(NOP);p.setBrush(translucent)
            p.drawRoundedRect(r,r.height()/2,r.height()/2)
        elif self.underMouse():
            p.setPen(NOP);p.setBrush(tint(fg,20));p.drawRoundedRect(r,12,12)
        if self.hasFocus():
            p.setBrush(Qt.BrushStyle.NoBrush);p.setPen(pen(fg,1.7));p.drawRoundedRect(r.adjusted(1,1,-1,-1),17,17)
        if kind=="circle":
            # Keep toggled/untoggled distinguishable without a second rim or neon dye.
            if on:
                p.setPen(NOP);p.setBrush(fg);p.drawEllipse(QRectF((w-34)/2,(h-34)/2,34,34))
            emblem(p,QRectF((w-23)/2,(h-23)/2,23,23),self.symbol,(QColor("#131313") if dark else QColor("#fafafa")) if on else fg);p.end();return
        d=27 if kind=="row" else 30;circle=QRectF(6,(h-d)/2,d,d)
        if on:
            p.setPen(NOP);p.setBrush(fg);p.drawEllipse(circle)
        emblem(p,circle.adjusted(5,5,-5,-5),self.symbol,(QColor("#131313") if dark else QColor("#fafafa")) if on else fg)
        x=circle.right()+5;available=max(1,int(w-x-3))
        def put(y,h,msg,size,bold=False):
            font(p,size,QFont.Weight.DemiBold if bold else QFont.Weight.Normal);p.setPen(fg)
            p.drawText(QRectF(x,y,available,h),A.AlignVCenter,p.fontMetrics().elidedText(msg,Qt.TextElideMode.ElideRight,available))
        if self.network:
            put(h/2-16,15,self.text(),8.9,True);put(h/2-1,15,self.detail,8.0)
        else:put(0,h,self.text(),9,True)
        p.end()


class Fader(QSlider):
    """Native slider events and range with a precise, full-width horizontal track."""
    def __init__(self,kind):
        super().__init__(Qt.Orientation.Horizontal);self.kind=kind;self.title="Brilho" if kind=="sun" else "Volume"
        self.setMinimumWidth(144);self.setFixedHeight(57);self.setFocusPolicy(Qt.FocusPolicy.StrongFocus)
        self.setCursor(Qt.CursorShape.PointingHandCursor);self.setAccessibleName(self.title)
    def rail(self):return QRectF(39,self.height()-(13 if self.height()<50 else 22),self.width()-78,4)
    def moveTo(self,x):
        r=self.rail();v=max(0.,min(1.,(x-r.left())/max(1,r.width())))
        self.setValue(round(self.minimum()+(self.maximum()-self.minimum())*v))
    def mousePressEvent(self,e):
        if e.button()==Qt.MouseButton.LeftButton:
            self.setFocus(Qt.FocusReason.MouseFocusReason);self.setSliderDown(True);self.moveTo(e.position().x());e.accept()
        else:super().mousePressEvent(e)
    def mouseMoveEvent(self,e):
        if self.isSliderDown():self.moveTo(e.position().x());e.accept()
        else:super().mouseMoveEvent(e)
    def mouseReleaseEvent(self,e):
        if e.button()==Qt.MouseButton.LeftButton and self.isSliderDown():
            self.moveTo(e.position().x());self.setSliderDown(False);e.accept()
        else:super().mouseReleaseEvent(e)
    def paintEvent(self,e):
        p=prepare(self);fg=QColor(self.property("controlInk") or self.palette().windowText().color());dark=fg.lightness()>127
        if not self.property("baseByParent"):
            p.setBrush(QColor(255,255,255,32 if dark else 76));p.setPen(NOP);p.drawRoundedRect(QRectF(self.rect()).adjusted(1,1,-1,-1),27,27)
        small=self.height()<50;caption=QRectF(15,2 if small else 6,self.width()-30,16 if small else 21)
        font(p,8.7 if small else 9.5,QFont.Weight.DemiBold);p.setPen(fg);p.drawText(caption,A.AlignVCenter,self.title)
        font(p,8.5);p.setPen(fg);p.drawText(caption,A.AlignRight|A.AlignVCenter,f"{self.value()}%" if self.isEnabled() else "Indisponível")
        if not self.isEnabled():p.setOpacity(.62)  # Keep the actual status legible.
        r=self.rail();path=QPainterPath();path.addRoundedRect(r,2,2);p.fillPath(path,tint(fg,39))
        if self.isEnabled():
            v=(self.value()-self.minimum())/max(1,self.maximum()-self.minimum())
            fill=QRectF(r.left(),r.top(),r.width()*v,r.height())
            p.save();p.setClipPath(path);p.fillRect(fill,fg);p.restore()
        emblem(p,QRectF(13,r.y()-(5 if small else 6),13 if small else 15,13 if small else 15),self.kind,fg)
        emblem(p,QRectF(self.width()-30,r.y()-(5 if small else 8),13 if small else 19,13 if small else 19),self.kind,fg)
        if self.hasFocus():p.setBrush(Qt.BrushStyle.NoBrush);p.setPen(pen(fg,1.3));p.drawRoundedRect(QRectF(self.rect()).adjusted(2,2,-2,-2),25,25)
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
