"""Original editorial artwork for the native Software window; no brand imagery.

A single continuous folded ribbon is shaded in app coordinates, not loaded from a
bitmap. Geometry and device-size rendering are bounded; repaint costs one blit.
"""
from functools import lru_cache
from math import cos,sin,pi,exp,sqrt
from PyQt6.QtCore import QPointF,QRectF,Qt,QTimer
from PyQt6.QtGui import QPainter,QPainterPath,QPolygonF,QColor,QImage,QPen,QLinearGradient,QRadialGradient
from PyQt6.QtWidgets import QFrame

PALETTES={
    "ink":((14,11,26),(103,66,169),(221,182,251),(113,137,231)),
    "blue":((10,16,30),(51,80,155),(174,209,255),(114,139,220)),
    "rose":((24,12,24),(130,68,124),(243,183,219),(148,122,211)),
}
def blend(a,b,t):return tuple(round(x+(y-x)*min(1,max(0,t))) for x,y in zip(a,b))
def point(u,v,mode):
    # A softly squared orbit and half twist: each face passes through the light once.
    bend=.46 if mode=="ink" else .32 if mode=="blue" else .51
    sn,cs=sin(u),cos(u); twist=u*.5+.66
    r=1+v*bend*cos(twist)
    x=r*cs;z=r*sn; y=v*.65*sin(twist)+.18*sin(2*u+.4)
    rx= x*.87-z*.49;rz=x*.49+z*.87
    b=.63 if mode=="ink" else .42 if mode=="blue" else .78
    ry=y*cos(b)-rz*sin(b);rz=y*sin(b)+rz*cos(b)
    rot=-.56 if mode=="ink" else -.36 if mode=="blue" else -.76
    return (rx*cos(rot)-ry*sin(rot),rx*sin(rot)+ry*cos(rot),rz)
@lru_cache(maxsize=3)
def mesh(mode):
    base,body,lite,rim=PALETTES[mode];cells=[]
    nu,nv=156,32
    table=[[point(i*2*pi/nu,-1+2*j/nv,mode) for j in range(nv+1)] for i in range(nu+1)]
    for i in range(nu):
        for j in range(nv):
            a,b,c,d=table[i][j],table[i+1][j],table[i+1][j+1],table[i][j+1]
            e=[b[k]-a[k] for k in range(3)];f=[d[k]-a[k] for k in range(3)]
            nx=e[1]*f[2]-e[2]*f[1];ny=e[2]*f[0]-e[0]*f[2];nz=e[0]*f[1]-e[1]*f[0];norm=sqrt(nx*nx+ny*ny+nz*nz) or 1
            nx,ny,nz=nx/norm,ny/norm,nz/norm
            if nz<0:nx,ny,nz=-nx,-ny,-nz
            illum=max(0.,-.56*nx-.73*ny+.38*nz); highlight=max(0.,-.3*nx-.48*ny+.82*nz)**13
            col=blend((19,15,37),body,.19+.76*illum)
            col=blend(col,lite,.42*illum**2+.73*highlight)
            vl=abs((j+.5)/nv*2-1)
            col=blend(col,rim,vl**9*(.38+.48*illum))
            cells.append(((a[2]+b[2]+c[2]+d[2])/4,[a,b,c,d],col))
    return sorted(cells,key=lambda x:x[0])
def glow(p,x,y,r,c,a):
    gr=QRadialGradient(x,y,r);gr.setColorAt(0,QColor(*c,a));gr.setColorAt(.42,QColor(*c,int(a*.52)));gr.setColorAt(1,QColor(*c,0));p.fillRect(p.viewport(),gr)

@lru_cache(maxsize=2)
def picture(width,height,ratio100,mode,contrast):
    ratio=min(max(2.,ratio100/100),max(1.,sqrt(3000000/(width*height))))
    im=QImage(round(width*ratio),round(height*ratio),QImage.Format.Format_ARGB32_Premultiplied);im.fill(Qt.GlobalColor.transparent)
    im.setDevicePixelRatio(ratio)
    p=QPainter(im);p.setRenderHint(QPainter.RenderHint.Antialiasing,True)
    rr=QRectF(0,0,width,height);path=QPainterPath();path.addRoundedRect(rr,17,17);p.setClipPath(path)
    base,body,lite,rim=PALETTES[mode]
    bg=QLinearGradient(0,0,width,height);bg.setColorAt(0,QColor(*blend(base,body,.24)));bg.setColorAt(.61,QColor(*base));bg.setColorAt(1,QColor(11,12,18))
    p.fillRect(rr,QColor("black") if contrast else bg)
    if not contrast:
        glow(p,width*.67,height*.1,max(width,height)*.67,body,162)
        glow(p,width*.2,-height*.17,width*.7,lite,69)
        glow(p,width*.07,height*.8,width*.48,rim,35)
        # 3-D surface lives in the upper half, copy remains on a clean lower plane.
        cx,cy=width*.56,height*.245
        scale=min(width*.32,height*.245);vert=scale*.88
        if width/height>1.9:cx,cy=width*.68,height*.46;scale=min(width*.24,height*.61);vert=scale*.83
        p.setRenderHint(QPainter.RenderHint.Antialiasing,False);p.setPen(Qt.PenStyle.NoPen)
        for z,quad,col in mesh(mode):
            polygon=QPolygonF([QPointF(cx+x*scale,cy+y*vert) for x,y,_ in quad])
            p.setBrush(QColor(*col));p.drawPolygon(polygon)
    p.setRenderHint(QPainter.RenderHint.Antialiasing,True);p.setBrush(Qt.BrushStyle.NoBrush);p.setPen(QPen(QColor(220,210,255,42),1));p.drawRoundedRect(rr.adjusted(.5,.5,-.5,-.5),17,17);p.end()
    return im

class FocusPlate(QFrame):
    def __init__(self,mode="ink"):
        super().__init__();self.mode=mode;self.setObjectName("featurePaint");self._image=None;self._look=None
        self.settle=QTimer(self);self.settle.setSingleShot(True);self.settle.timeout.connect(self.update)
    def resizeEvent(self,e):
        super().resizeEvent(e);self.settle.start(80)
    def paintEvent(self,e):
        if self.width()<1 or self.height()<1:return
        from theme import colors
        look=(self.mode,colors()[0]=="#000000")
        if self._image is None or self._look!=look or not self.settle.isActive():
            self._look=look; self._image=picture(self.width(),self.height(),round(self.devicePixelRatioF()*100),*look)
        p=QPainter(self);p.setRenderHint(QPainter.RenderHint.SmoothPixmapTransform,True)
        p.drawImage(QRectF(self.rect()),self._image)

