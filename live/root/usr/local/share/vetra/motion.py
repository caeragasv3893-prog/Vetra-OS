"""Interruptible transitions for the desktop, dock and windows."""
from PyQt6.QtCore import QVariantAnimation,QEasingCurve
from PyQt6.QtWidgets import QApplication
from data import prefs

def tween(target, key, ms, update, curve=QEasingCurve.Type.OutCubic):
    old=getattr(target,key,None)
    if old is not None:
        old.stop()
        old.deleteLater()
        setattr(target,key,None)
    if getattr(QApplication.instance(),"still",False):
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

def install(app):
    app.still=prefs().get("still",False)
