"""Original contour wallpapers for Vetra, rendered at image build time."""
from pathlib import Path
from math import sin, cos, floor, exp
from PyQt6.QtCore import Qt, QPointF, QLineF
from PyQt6.QtGui import QImage, QPainter, QColor, QPen, QLinearGradient, QRadialGradient

STYLES={
    "Seda": None, "Giz": None, "Eclipse": None, "Luz": None, "Amanhecer": None, "Brisa": None,
    "Maré": ("#c5ede5","#76c2d0","#fff0d6","#489bbc","#caf2dd","#ededff"),
    "Íris": ("#dbc9fa","#818dcc","#ffe0cb","#714cd1","#f5b5e3","#aecdfa"),
    "Abismo": ("#10304b","#101431","#203880","#133467","#00796d","#7350a8")
}

def render(title, palette):
    w,h=3840,2160
    img=QImage(w,h,QImage.Format.Format_RGB32)
    p=QPainter(img)
    p.setRenderHint(QPainter.RenderHint.Antialiasing)
    bg=QLinearGradient(0,0,w,h)
    bg.setColorAt(0,QColor(palette[0]))
    bg.setColorAt(1,QColor(palette[1]))
    p.fillRect(img.rect(),bg)
    for (x,y,r),color in zip([(.09,1.05,.64),(.76,.81,.56),(.38,.17,.5),(.94,-.07,.51)],palette[2:]):
        g=QRadialGradient(x*w,y*h,r*w)
        tint=QColor(color)
        for t,alpha in ((0,238),(.22,208),(.49,123),(.78,35),(1,0)):
            tint.setAlpha(alpha)
            g.setColorAt(t,tint)
        p.fillRect(img.rect(),g)
    def field(i,j):
        x=i/400
        y=j/225
        u=x+.048*sin(y*5+x*4)+.003*cos(x*28-y*14)
        v=y+.07*sin(x*7-y*4)+.004*sin(x*38+y*21)
        return (8.4*v+3.8*u+2.7*sin(u*6-1.6*v)+1.4*cos(6*v-4*u)
                +2.6*exp(-((x-.28)**2+(y-.53)**2)*34)
                +.022*sin(x*118+y*50)*cos(y*83-x*23)+.005*sin(y*291+x*177))
    step=w/400
    p.setPen(QPen(QColor(255,255,255,32 if title=="Abismo" else 71),2.25,Qt.PenStyle.SolidLine,Qt.PenCapStyle.RoundCap))
    lines=[]
    upper=[field(i,0) for i in range(401)]
    for j in range(225):
        lower=[field(i,j+1) for i in range(401)]
        for i in range(400):
            a,b,c,d=upper[i],upper[i+1],lower[i+1],lower[i]
            k=floor(max(a,b,c,d))
            if min(a,b,c,d)>=k: continue
            hits=[]
            if (a<k)!=(b<k): hits.append(QPointF(i+(k-a)/(b-a),j)*step)
            if (b<k)!=(c<k): hits.append(QPointF(i+1,j+(k-b)/(c-b))*step)
            if (c<k)!=(d<k): hits.append(QPointF(i+(k-d)/(c-d),j+1)*step)
            if (d<k)!=(a<k): hits.append(QPointF(i,j+(k-a)/(d-a))*step)
            for n in range(0,len(hits),2):
                lines.append(QLineF(hits[n],hits[n+1]))
        upper=lower
    p.drawLines(lines)
    p.end()
    target=Path(__file__).parent/(title+".jpg")
    if not img.save(str(target),"JPEG",94): raise OSError(target)

if __name__=="__main__":
    import strata, orbit
    strata.render()
    orbit.render()
    for key,colors in STYLES.items():
        if colors: render(key,colors)
