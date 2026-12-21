"""Finite, interruptible UI feedback. No compositor or idle frame loop required."""
from PyQt6.QtCore import QObject, QEvent, Qt, QVariantAnimation, QEasingCurve, QRectF, QPoint
from PyQt6.QtGui import QPainter,QPen,QColor,QLinearGradient,QPainterPath
from PyQt6.QtWidgets import QApplication,QWidget,QPushButton,QToolButton
from data import prefs

def tween(target, key, ms, update, curve=QEasingCurve.Type.OutCubic):
    old=getattr(target,key,None)
    if old is not None:
        old.stop()
        old.deleteLater()
        setattr(target,key,None)
    if QApplication.instance().still:
        update(1.)
        return
    anim=QVariantAnimation(target)
    setattr(target,key,anim)
    anim.setStartValue(0.)
    anim.setEndValue(1.)
    anim.setDuration(ms)
    anim.setEasingCurve(curve)
    anim.valueChanged.connect(update)
    update(0.)
    anim.start()

def glide(window, origin, destination, duration=245):
    def place(t):
        window.move(destination+(origin-destination)*(1-t))
    tween(window,"_glide",duration,place,QEasingCurve.Type.OutQuart)

class Shine(QWidget):
    """A clipped glint that passes across the surface and its edge together."""
    def __init__(self,parent):
        super().__init__(parent)
        self.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents)
        self.setAttribute(Qt.WidgetAttribute.WA_NoSystemBackground)
        self.phase=0.
    def paintEvent(self,event):
        p=QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        r=QRectF(self.rect()).adjusted(1,1,-1,-1)
        radius=min(self.radius,r.height()/2)
        mask=QPainterPath()
        mask.addRoundedRect(r,radius,radius)
        p.setClipPath(mask)
        width=max(44,r.width()*.56)
        x=(r.width()+2*width)*self.phase-width
        g=QLinearGradient(x-width,0,x+width,r.height()*.18)
        for t,c in [(0,"#007c87ff"),(.28,"#305699ff"),(.5,"#a4defbff"),(.64,"#879381ff"),(.82,"#42ff91df"),(1,"#00ca9aff")]:
            g.setColorAt(t,QColor(c))
        p.setOpacity(.12 if r.width()>350 else .32)
        p.fillPath(mask,g)
        p.setOpacity(.95)
        p.setPen(QPen(g,3))
        p.drawPath(mask)
        p.end()

def shine(w,ms=465,radius=12):
    if QApplication.instance().still: return
    if not hasattr(w,"_glint"): w._glint=Shine(w)
    layer=w._glint
    layer.radius=radius
    layer.setGeometry(w.rect())
    layer.show()
    layer.raise_()
    def frame(t):
        layer.phase=t
        if t>=1: layer.hide()
        else: layer.update()
    tween(layer,"_sweep",ms,frame,QEasingCurve.Type.InOutSine)

class Feedback(QObject):
    def eventFilter(self,w,event):
        if event.type()==QEvent.Type.MouseButtonPress and isinstance(w,(QPushButton,QToolButton)) and w.isEnabled():
            shine(w,350)
        return False

def install(app):
    app.still=prefs().get("still",False)
    app.feedback=Feedback(app)
    app.installEventFilter(app.feedback)
