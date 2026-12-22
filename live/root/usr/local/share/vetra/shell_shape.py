"""One physical X11 hit mask, one antialiased visual silhouette.
Raster and input are separate: never clip fractional painter coverage with a
logical-pixel polygon, and never bridge disjoint buttons/cards into one path.
"""
from functools import lru_cache
from math import ceil,floor,sqrt
from PyQt6.QtCore import QRectF,Qt
from PyQt6.QtGui import QRegion,QPainterPath,QPainter,QColor

_display=None;_live=lambda:False

def install(display,live):
    global _display,_live
    _display,_live=display,live

def active():
    return _display is not None and _live()

@lru_cache(maxsize=256)
def rounded_spans(x,y,w,h,r,dpr):
    x,y,w,h=(n*dpr for n in (x,y,w,h));r=max(0.,min(r*dpr,w/2,h/2))
    out=[]
    for j in range(ceil(y-.5),ceil(y+h-.5)):
        dy=max(0.,y+r-j-.5,j+.5-(y+h-r))
        inset=r-sqrt(max(0.,r*r-dy*dy)) if dy>0 else 0.
        l=ceil(x+inset-.5);ww=ceil(x+w-inset-.5)-l
        if ww<=0:continue
        if out and out[-1][0]==l and out[-1][2]==ww and out[-1][1]+out[-1][3]==j:out[-1][3]+=1
        else:out.append([l,j,ww,1])
    return tuple(tuple(b) for b in out)

@lru_cache(maxsize=256)
def coverage_spans(x,y,w,h,r,dpr):
    """Union of physical pixel squares actually touched by the circular contour.

    Unlike a dilated bounding mask, this cannot blur transparent inter-module
    gaps. Unlike center-sampled input, it does not chop fractional alpha.
    """
    x,y,w,h=(n*dpr for n in (x,y,w,h));r=max(0.,min(r*dpr,w/2,h/2))
    out=[]
    for row in range(floor(y),ceil(y+h)):
        dy=max(0.,y+r-(row+1),row-(y+h-r))
        edge=r-sqrt(max(0.,r*r-dy*dy)) if dy>0 else 0
        left=floor(x+edge+1e-8);ww=ceil(x+w-edge-1e-8)-left
        if ww<1:continue
        if out and out[-1][0]==left and out[-1][2]==ww and out[-1][1]+out[-1][3]==row:out[-1][3]+=1
        else:out.append([left,row,ww,1])
    return tuple(tuple(b) for b in out)


def apply(widget,boxes):
    """Boxes are absolute local QRectF + logical radius, not re-scaled images."""
    shapes=tuple((b.x(),b.y(),b.width(),b.height(),r) for b,r in boxes if b.width()>0 and b.height()>0)
    if not shapes:return
    g=widget.devicePixelRatioF();live=active()
    uid=int(widget.winId()) if _display is not None else 0
    key=(g,uid,shapes,live)
    if getattr(widget,"_shellAperture",None)==key:return
    widget._shellAperture=key
    if _display is None:
        mask=QRegion()
        for x,y,w,h,r in shapes:
            p=QPainterPath();p.addRoundedRect(QRectF(x,y,w,h),r,r)
            mask=mask.united(QRegion(p.toFillPolygon().toPolygon()))
        widget.setMask(mask);return
    from Xlib import X
    from Xlib.ext import shape
    win=_display.create_resource_object("window",uid)
    hit=[row for bbox in shapes for row in rounded_spans(*bbox,g)]
    visual=hit
    if live:
        visual=[row for bbox in shapes for row in coverage_spans(*bbox,g)]
    win.shape_rectangles(shape.SO.Set,shape.SK.Bounding,X.Unsorted,0,0,visual)
    win.shape_rectangles(shape.SO.Set,shape.SK.Input,X.Unsorted,0,0,hit);_display.flush()

def custom(widget,paths,token):
    """Opaque side HUDs have non-circular contours and no backdrop-blur tag."""
    g=widget.devicePixelRatioF();live=active()
    uid=int(widget.winId()) if _display is not None else 0
    key=(g,uid,token,live)
    if getattr(widget,"_shellCurves",None)==key:return
    widget._shellCurves=key
    if _display is None:
        mask=QRegion()
        for p in paths:mask=mask.united(QRegion(p.toFillPolygon().toPolygon()))
        widget.setMask(mask);return
    from notch import input_spans
    from Xlib import X
    from Xlib.ext import shape
    win=_display.create_resource_object("window",uid)
    hit=[row for p in paths for row in input_spans(p,g)]
    visual=[(x-1,y-1,w+2,h+2) for x,y,w,h in hit] if live else hit
    win.shape_rectangles(shape.SO.Set,shape.SK.Bounding,X.Unsorted,0,0,visual)
    win.shape_rectangles(shape.SO.Set,shape.SK.Input,X.Unsorted,0,0,hit);_display.flush()


def single(widget,r):
    apply(widget,[(QRectF(widget.rect()),r)])

def clear(p,widget,fallback):
    p.save();p.setCompositionMode(QPainter.CompositionMode.CompositionMode_Source)
    p.fillRect(widget.rect(),Qt.GlobalColor.transparent if active() else QColor(fallback))
    p.restore()
