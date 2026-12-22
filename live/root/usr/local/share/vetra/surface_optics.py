"""Small raster-free drawing primitives for the native window frame and its controls."""
from PyQt6.QtCore import QPointF,Qt
from PyQt6.QtGui import QPainter,QPainterPath,QPen,QColor,QPalette
from PyQt6.QtWidgets import QApplication

def curve(rect,r):
    """Continuous perimeter. An inset d uses the same center, with radius r-d."""
    x,y,w,h=rect.x(),rect.y(),rect.width(),rect.height()
    p=QPainterPath()
    if r<=0:p.addRect(rect);return p
    r=min(r,h/2,w/2); k=r*.595;right=x+w;bottom=y+h
    p.moveTo(x+r,y);p.lineTo(right-r,y)
    p.cubicTo(right-r+k,y,right,y+r-k,right,y+r);p.lineTo(right,bottom-r)
    p.cubicTo(right,bottom-r+k,right-r+k,bottom,right-r,bottom);p.lineTo(x+r,bottom)
    p.cubicTo(x+r-k,bottom,x,bottom-r+k,x,bottom-r);p.lineTo(x,y+r)
    p.cubicTo(x,y+r-k,x+r-k,y,x+r,y);p.closeSubpath()
    return p

def window_curve(rect,r):
    """Two tangent-matched segments per quadrant. Straight-to-curve curvature
    starts at zero rather than abruptly switching to a circular arc."""
    q=QPainterPath()
    if r<=0:q.addRect(rect);return q
    l,t,w,h=rect.x(),rect.y(),rect.width(),rect.height()
    r=min(r,h/2,w/2);b=t+h;right=l+w
    q.moveTo(l+r,t);q.lineTo(right-r,t)
    # Traverse each normalized quarter, rotating the exact same control
    # points for all four corners, including the concentric inner lip.
    for ox,oy,dx,dy,nx,ny,end in (
        (right-r,t,1,0,0,1,(right,b-r)),
        (right,b-r,0,1,-1,0,(l+r,b)),
        (l+r,b,-1,0,0,-1,(l,t+r)),
        (l,t+r,0,-1,1,0,(l+r,t))):
        point=lambda x,y:QPointF(ox+(x*dx+y*nx)*r,oy+(x*dy+y*ny)*r)
        q.cubicTo(point(.34,0),point(.54,0),point(.77,.23))
        q.cubicTo(point(1,.46),point(1,.66),point(1,1));q.lineTo(*end)
    q.closeSubpath();return q

def light(c,alpha):
    c=QColor(c);c.setAlpha(max(0,min(255,round(alpha))));return c

def draw_lens(p,widget,rect,heat=0.,pressed=False,accent=False):
    """Neutral optical film. Only the compositor receives the real backdrop;
    the application never captures other windows or rasterises a backdrop."""
    if rect.width()<2 or rect.height()<2:return
    app=QApplication.instance();pal=app.palette()
    bg=pal.color(QPalette.ColorRole.Base);ink=pal.color(QPalette.ColorRole.WindowText);dark=bg.lightness()<128
    solid=getattr(app,"solidNativeControls",False); high=bg.name()=="#000000" and ink.name()=="#ffffff"
    live=not solid and bool(getattr(widget.window(), "nativeGlass", lambda:False)())
    px=1/max(1.,p.device().devicePixelRatioF())
    p.save();p.setRenderHint(QPainter.RenderHint.Antialiasing)
    q=rect.adjusted(.8,.7,-.8,-.7);shape=curve(q,q.height()/2)
    if accent:fill=ink
    elif live:
        # Alpha overlays a genuinely translucent *chrome layer*, while
        # controls inside documents mix only with their own opaque document.
        fill=light("#ffffff" if not dark else "#202020",46+round(heat*22))
    else:fill=QColor("#353535" if dark else "#f8f8f8")
    p.fillPath(shape,fill)
    if pressed:p.fillPath(shape,light(ink,23 if dark else 14))
    elif heat and not live:p.fillPath(shape,light(ink,heat*(17 if dark else 8)))
    edge=ink if high else light(ink,49 if dark else 34)
    p.strokePath(shape,QPen(edge,px));p.restore()
