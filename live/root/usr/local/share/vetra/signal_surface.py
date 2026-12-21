"""Small original vector materials for Vetra's activity rail and switcher.
A grazing light over a dark lens, not a screen capture or imitation thumbnail.
"""
from PyQt6.QtCore import QPointF,QRectF,Qt
from PyQt6.QtGui import QColor,QLinearGradient,QPainterPath,QPen,QRadialGradient
from math import hypot

def col(hex_,alpha=None):
    c=QColor(hex_)
    if alpha is not None:c.setAlpha(alpha)
    return c

def lens(p,r,dark=True,accent="#9383fd",power=1):
    """An off-axis band across a matte surface, confined to its own viewport."""
    p.save(); p.setClipRect(r,Qt.ClipOperation.IntersectClip)
    if dark: top,base,weight="#14131c","#0b0c10",1
    else: top,base,weight="#ececf5","#f6f7fa",.58
    field=QLinearGradient(r.topLeft(),r.bottomRight()); field.setColorAt(0,col(top)); field.setColorAt(1,col(base))
    p.fillRect(r,field)
    # Broad glow with a narrow crest. One smooth path only; no texture bitmap.
    haze=QRadialGradient(QPointF(r.left()+r.width()*.5,r.top()+r.height()*.39),r.width()*.86)
    haze.setColorAt(0,col(accent,int(79*weight*power))); haze.setColorAt(.62,col(accent,int(25*weight*power))); haze.setColorAt(1,col(accent,0))
    p.fillRect(r,haze)
    ridge=QPainterPath(QPointF(r.left()-r.width()*.16,r.top()+r.height()*.68))
    ridge.cubicTo(r.left()+r.width()*.30,r.top()+r.height()*.47,r.left()+r.width()*.64,r.top()+r.height()*.55,r.right()+r.width()*.18,r.top()+r.height()*.13)
    # Soft blurred sweep constructed in native vector space, independent of DPR.
    for width,alpha in ((40,4),(25,7),(15,10),(8,15),(4,18),(1.2,36)):
        p.setPen(QPen(col(accent,int(alpha*weight*power)),width,Qt.PenStyle.SolidLine,Qt.PenCapStyle.RoundCap))
        p.setBrush(Qt.BrushStyle.NoBrush); p.drawPath(ridge)
    p.restore()

def font(p,pt,weight=400):
    from PyQt6.QtGui import QFont
    f=QFont(p.font()); f.setPointSizeF(pt); f.setWeight(QFont.Weight(weight)); p.setFont(f)
