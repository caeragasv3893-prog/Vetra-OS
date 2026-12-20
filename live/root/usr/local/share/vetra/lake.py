"""Lago, a layered landscape drawn once per session at display resolution."""
from math import sin, pi
from random import Random
from PyQt6.QtCore import QPointF
from PyQt6.QtGui import QImage, QPainter, QPolygonF, QColor, QLinearGradient, QRadialGradient

def render(path, width):
    rng = Random(82)
    w = max(2560, width)
    h = w * 9 // 16
    img = QImage(w, h, QImage.Format.Format_RGB32)
    p = QPainter(img)
    p.setRenderHint(QPainter.RenderHint.Antialiasing)

    def gradient(top, bottom, stops):
        g = QLinearGradient(0, top*h, 0, bottom*h)
        for t, color in stops:
            g.setColorAt(t, QColor(color))
        return g

    sky = gradient(0, .68, [(0, '#657aa4'), (.39, '#d7bbba'), (.65, '#ffd2ae'), (1, '#bbccdb')])
    p.fillRect(img.rect(), sky)
    halo = QRadialGradient(w*.37, h*.46, h*.53)
    halo.setColorAt(0, QColor(255,244,208,225))
    halo.setColorAt(1, QColor(255,210,157,0))
    p.fillRect(img.rect(), halo)
    p.setPen(QColor(0,0,0,0))

    def ridge(points, top, bottom, haze):
        knots = [(i*w/(len(points)-1), v*h) for i,v in enumerate(points)]
        def detail(a,b,n,scale):
            if n==0:
                return [QPointF(*a)]
            mid=((a[0]+b[0])/2,(a[1]+b[1])/2+rng.uniform(-scale,scale))
            return detail(a,mid,n-1,scale*.54)+detail(mid,b,n-1,scale*.54)
        line = []
        for a,b in zip(knots,knots[1:]):
            line.extend(detail(a,b,9,h*.036))
        line.extend([QPointF(*knots[-1]),QPointF(w,.695*h),QPointF(0,.695*h)])
        p.setBrush(gradient(min(points),.695,[(0,top),(.67,bottom),(1,haze)]))
        p.drawPolygon(QPolygonF(line))

    ridge([.39,.33,.41,.38,.43,.33,.29,.39,.34,.26,.23], '#858da8','#b9becb','#dbe1e6')
    ridge([.37,.4,.45,.48,.47,.45,.41,.4,.36,.33,.31], '#526f90','#88a2b7','#cadce2')
    ridge([.36,.45,.47,.54,.56,.58,.54,.48,.47,.44,.37], '#305474','#55819d','#abc5d3')
    ridge([.46,.5,.56,.61,.63,.66,.6,.54,.53,.45,.4], '#203c60','#305d7b','#6893a9')
    ridge([.53,.59,.63,.68,.69,.69,.66,.62,.56,.55,.49], '#0d2f4d','#154867','#235476')
    horizon=int(.695*h)
    p.end()
    reflection=img.copy(0,horizon-(h-horizon),w,h-horizon).mirrored(False,True)
    p=QPainter(img)
    for y in range(h-horizon):
        d=(y/(h-horizon))**1.25
        shift=int((rng.gauss(0,1)*.025+.006*sin(y*.26))*d*w)
        p.drawImage(0,horizon+y,reflection,max(0,shift),y,w-abs(shift),1)
        if shift:
            p.drawImage(w-abs(shift),horizon+y,reflection,w-abs(shift),y,abs(shift),1)
    p.fillRect(0,horizon,w,h-horizon,gradient(.695,1,[(0,'#444a899e'),(1,'#e00a2b4a')]))
    for _ in range(6200):
        x=rng.random()*w
        y=rng.random()
        p.fillRect(int(x),int(horizon+y*(h-horizon)),int(rng.random()*(2+y*45)),1,
                   QColor(203,225,249,rng.randint(3,24)))
    p.end()
    if not img.save(str(path)):
        raise OSError(path)
