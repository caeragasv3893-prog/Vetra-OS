"""Brisa / Aurora — original folded-light wallpaper fields, rendered at build time."""
from pathlib import Path
from PyQt6.QtCore import QRectF
from PyQt6.QtGui import QImage,QPainter,QPainterPath,QColor,QLinearGradient,QRadialGradient,QPen
from PyQt6.QtCore import Qt

# Colour keys, not a texture atlas. The four shapes, their edge profiles and
# light positions are continuous objects, rasterised directly at 3840 × 2160.
THEMES={
    "Luz":("#9b98ef","#c3d6fd","#f3f5fc","#5f8aca","#143956","#245749","#215257","#8ec4bf","#fff078","#fbd7a3","#a6e5df","#5279dc","#ececfe","#5580ba"),
    "Eclipse":("#554787","#8e95cd","#a8c9da","#405da6","#111d39","#153339","#0d354a","#488a98","#d7da77","#c19b9e","#70a9b5","#334e8f","#b4c6e5","#375280"),
    "Amanhecer":("#e66ce8","#ff9c6c","#ffd4ac","#a93394","#402a7c","#6c3a84","#813e6a","#ff9b67","#fff09c","#efb1c0","#ffce9d","#724297","#f5d6e8","#b34d74"),
}
def edition(name):
    c=THEMES[name];out=QImage(3840,2160,QImage.Format.Format_RGB32);p=QPainter(out)
    p.setRenderHint(QPainter.RenderHint.Antialiasing);p.scale(2.4,2.4);screen=QRectF(0,0,1600,900)
    full=QPainterPath();full.addRect(screen)
    def grad(x,y,u,v,stops):
        g=QLinearGradient(x,y,u,v)
        for t,k in stops:g.setColorAt(t,QColor(c[k]))
        return g
    def glow(shape,x,y,rx,ry,col,opacity):
        p.save();p.setClipPath(shape);p.translate(x,y);p.scale(rx,ry)
        g=QRadialGradient(0,0,1);a=QColor(c[col])
        for pos,level in ((0,1),(.28,.92),(.61,.55),(.83,.19),(1,0)):
            a.setAlpha(round(opacity*level));g.setColorAt(pos,a)
        p.fillRect(QRectF(-1,-1,2,2),g);p.restore()
    def shape(start,segments,floor=True):
        q=QPainterPath();q.moveTo(*start)
        for v in segments:q.cubicTo(*v)
        if floor:q.lineTo(1700,1020);q.lineTo(-100,1020)
        q.closeSubpath();return q
    p.fillPath(full,grad(0,0,1520,290,[(0,0),(.46,1),(.83,2),(1,1)]))
    glow(full,420,135,730,250,3,200);glow(full,1230,100,390,410,2,234)
    # A distant valley, one light-struck ribbon, and its rounded turning edge.
    ridge=shape((-90,149),[(142,169,226,257,413,255),(642,252,754,342,953,315),(1187,282,1336,169,1680,174)])
    p.fillPath(ridge,grad(110,125,920,690,[(0,4),(.28,6),(.48,13),(.65,11),(1,1)]))
    glow(ridge,140,238,440,185,4,247);glow(ridge,960,481,610,320,7,231)
    outer=shape((-100,492),[(90,472,154,547,312,526),(575,489,846,197,1072,253),(1267,290,1376,407,1680,401)])
    p.fillPath(outer,grad(192,407,1040,712,[(0,7),(.26,5),(.51,7),(.70,1),(1,9)]))
    glow(outer,29,530,320,260,5,222);glow(outer,1006,306,354,183,8,255)
    glow(outer,1375,550,526,375,10,242);glow(outer,540,633,423,243,4,208)
    inner=shape((-100,639),[(83,646,167,728,332,703),(564,669,663,544,827,495),(1054,421,1237,448,1359,517),(1467,582,1563,597,1670,577)])
    p.fillPath(inner,grad(172,500,1302,887,[(0,5),(.20,6),(.36,13),(.45,11),(.56,7),(.66,8),(.78,9),(1,12)]))
    glow(inner,126,673,395,280,5,232);glow(inner,489,585,320,245,6,226)
    glow(inner,779,600,354,196,7,181);glow(inner,934,609,178,250,8,253)
    glow(inner,1340,623,300,140,4,187)
    shore=shape((-100,820),[(165,770,248,877,433,810),(582,758,716,614,904,634),(1138,659,1270,725,1394,666),(1490,623,1580,547,1690,531)])
    p.fillPath(shore,grad(270,632,1320,880,[(0,4),(.26,6),(.48,7),(.61,10),(.72,12),(.85,1),(1,3)]))
    glow(shore,336,797,400,129,6,218);glow(shore,684,841,252,180,4,227)
    glow(shore,1040,769,227,280,10,205);glow(shore,1248,766,178,230,12,243)
    # The long descending right edge is the fold's return, not a horizontal hill.
    blade=shape((1710,-90),[(1537,-39,1401,102,1388,275),(1375,495,1508,596,1690,753)],False)
    p.fillPath(blade,grad(1391,557,1638,133,[(0,12),(.32,1),(.63,7),(1,6)]))
    glow(blade,1610,292,247,420,10,183)
    p.end();return out
def alloy(dark):
    """Three independent folded pieces of satin metal. Original 4K scenery."""
    out=QImage(3840,2160,QImage.Format.Format_RGB32);p=QPainter(out)
    p.setRenderHint(QPainter.RenderHint.Antialiasing);p.scale(2.4,2.4)
    rect=QRectF(-2,-2,1604,904)
    def color(h):
        c=QColor(h)
        if dark:c=QColor.fromRgb(round(c.red()*.48+4),round(c.green()*.49+5),round(c.blue()*.58+9))
        return c
    def linear(x,y,u,v,stops):
        g=QLinearGradient(x,y,u,v)
        for t,h in stops:g.setColorAt(t,color(h))
        return g
    def soft(x,y,rx,ry,h,alpha):
        p.save();p.translate(x,y);p.scale(rx,ry);g=QRadialGradient(0,0,1)
        for t,k in ((0,1),(.29,.93),(.62,.54),(.84,.15),(1,0)):
            c=color(h);c.setAlpha(round(alpha*k));g.setColorAt(t,c)
        p.fillRect(QRectF(-1,-1,2,2),g);p.restore()
    def skin(start,curves,close):
        edge=QPainterPath();edge.moveTo(*start)
        for curve in curves:edge.cubicTo(*curve)
        panel=QPainterPath(edge)
        for point in close:panel.lineTo(*point)
        panel.closeSubpath();return edge,panel
    def glaze(edge):
        p.setBrush(Qt.BrushStyle.NoBrush)
        for width,rgba in ((8,QColor(255,235,219,28)),(3.1,QColor(255,251,238,115)),(.7,QColor(255,255,255,205))):
            if dark:rgba.setAlpha(rgba.alpha()//2)
            p.setPen(QPen(rgba,width));p.drawPath(edge)
    p.fillRect(rect,linear(570,710,1540,400,[(0,'#262437'),(.27,'#494659'),(.56,'#686979'),(.80,'#8a949b'),(1,'#66757c')]))
    soft(1480,661,550,408,'#a8b1ae',222);soft(966,91,666,500,'#241e27',238)
    edge,c=skin((1690,-80),[(1718,173,1550,311,1488,430),(1378,644,1435,714,1320,1000)],[(1680,1010),(1700,-95)])
    p.save();p.setClipPath(c);p.fillRect(rect,linear(1160,660,1648,410,[(0,'#5d6772'),(.42,'#9b9f9e'),(.66,'#b3b4ae'),(1,'#777c7d')]))
    soft(1660,217,300,390,'#372e32',235);p.restore();glaze(edge)
    # Centre: broad gauzy reflection with a cool graphite underside below it.
    edge,c=skin((993,-48),[(1238,37,1290,129,1220,214),(1160,295,916,352,766,418),(534,515,443,661,425,945)],[(-140,965),(-140,-85)])
    p.save();p.setClipPath(c);p.fillRect(rect,linear(338,130,800,724,[(0,'#765c47'),(.25,'#4e3e38'),(.47,'#67564d'),(.64,'#9f8c79'),(.72,'#bbae9c'),(.79,'#dcd0bf'),(.86,'#e6ded2'),(.95,'#938378'),(1,'#665b5d')]))
    soft(1207,200,300,315,'#e7e0d5',224);soft(961,-75,360,318,'#453a35',206)
    soft(266,906,382,157,'#9a8f89',183);p.restore();glaze(edge)
    # Near left-hand fold turns back towards the lower corner; its curvature,
    # rim and light field are independently defined in desktop coordinates.
    edge,c=skin((312,-76),[(531,-14,628,81,565,226),(495,388,266,466,152,595),(53,705,15,811,-14,955)],[(-138,952),(-138,-79)])
    p.save();p.setClipPath(c);p.fillRect(rect,linear(442,38,53,737,[(0,'#57473b'),(.24,'#7f5f46'),(.43,'#927151'),(.61,'#b28e65'),(.73,'#ccb388'),(.83,'#d6c3a0'),(.91,'#bda17a'),(1,'#685344')]))
    soft(522,121,160,287,'#f0e2c6',224);soft(278,533,241,140,'#d3bf91',158);soft(5,94,312,217,'#7f563e',173);p.restore();glaze(edge)
    p.end();return out

def render(width=3840):
    for name in (*THEMES,"Brisa"):
        f=Path(__file__).with_name(name+".jpg")
        image=alloy(name=="Eclipse") if name in ("Luz","Eclipse") else edition("Luz" if name=="Brisa" else name)
        if not image.save(str(f),"JPEG",96):raise OSError(f)
if __name__=="__main__":render()
