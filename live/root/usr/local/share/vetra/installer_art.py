"""Original native vector engraving and stage rail for Vetra's setup assistant."""
from PyQt6.QtCore import Qt, QRectF, QPointF
from PyQt6.QtGui import QColor, QFont, QLinearGradient, QPainter, QPainterPath, QPen, QRadialGradient
from PyQt6.QtWidgets import QLabel, QVBoxLayout, QWidget

def brush_gradient(g, stops):
    for pos, color in stops: g.setColorAt(pos,QColor(color))
    return g

class Step(QWidget):
    """Fixed type metrics; no Wingdings or emoji. Native readers get a plain label."""
    def __init__(self,index,caption):
        super().__init__();self.index=index;self.caption=caption;self.step=0
        self.setFixedHeight(29);self.setAccessibleName(caption)
    def paintEvent(self,_):
        p=QPainter(self);p.setRenderHint(QPainter.RenderHint.Antialiasing);p.setPen(Qt.PenStyle.NoPen)
        # Rule intentionally connects the five unboxed controls (none are clickable).
        y=self.height()/2; here=self.step==self.index; done=self.index<self.step
        p.setPen(QPen(QColor("#51475e"),.8))
        if self.index>0:p.drawLine(QPointF(6,0),QPointF(6,y-5))
        if self.index<4:p.drawLine(QPointF(6,y+5),QPointF(6,self.height()))
        p.setPen(QPen(QColor("#d9c6fd" if here or done else "#83788e"),1.1))
        p.setBrush(QColor("#eadbfe" if here else "#171420"))
        p.drawEllipse(QPointF(6,y),3.7 if here else 2.8,3.7 if here else 2.8)
        f=self.font();f.setPixelSize(13);f.setWeight(QFont.Weight.DemiBold if here else QFont.Weight.Normal);p.setFont(f)
        p.setPen(QColor("#fff" if here else "#b9b1c8" if done else "#a29bad"))
        p.drawText(QRectF(21,0,self.width()-23,self.height()),Qt.AlignmentFlag.AlignLeft|Qt.AlignmentFlag.AlignVCenter,self.caption)

class Atmosphere(QWidget):
    """Two overlapping polished edges. Painted in logical space at native output DPI."""
    def __init__(self,titles):
        super().__init__();self.setAttribute(Qt.WidgetAttribute.WA_OpaquePaintEvent,False)
        self.titles=titles;self.setMinimumWidth(187);self.setMaximumWidth(375)
        self.setAccessibleName("Progresso da instalação")
        lay=QVBoxLayout(self);lay.setContentsMargins(25,20,19,26);lay.setSpacing(0)
        lay.addStretch(1)
        self.stepnumber=QLabel();self.stepnumber.setStyleSheet("color:#c6bed7;background:transparent;font-size:12px;letter-spacing:1.6px;font-weight:550;")
        self.stepname=QLabel();self.stepname.setStyleSheet("color:#f9f7fe;background:transparent;font-size:29px;font-weight:450;")
        lay.addWidget(self.stepnumber);lay.addSpacing(2);lay.addWidget(self.stepname);lay.addSpacing(12)
        self.rows=[]
        for i,s in enumerate(titles):
            w=Step(i,s);self.rows.append(w);lay.addWidget(w)
        lay.addSpacing(13)
    def resizeEvent(self,e):
        super().resizeEvent(e)
        if hasattr(self,"rows"):
            short=self.height()<440
            self.layout().setContentsMargins(20 if short else 25,15,16,12 if short else 26)
            for row in self.rows:row.setFixedHeight(23 if short else 29)
    def setStep(self,n):
        self.stepnumber.setText(f"PASSO {n+1:02d}")
        self.stepname.setText(self.titles[n])
        for row in self.rows:
            row.step=n;row.setAccessibleDescription("Atual" if n==row.index else "Concluído" if row.index<n else "Por fazer")
            row.update()
    def paintEvent(self,_):
        p=QPainter(self);p.setRenderHint(QPainter.RenderHint.Antialiasing)
        r=QRectF(self.rect());clip=QPainterPath();clip.addRoundedRect(r,17,17);p.setClipPath(clip)
        p.scale(r.width()/300,r.height()/510)
        # Optical volume: shaped light from a single polished edge. Soft gradients
        # and a fading highlight, without tiled bitmap assets or animated repaint.
        p.setPen(Qt.PenStyle.NoPen)
        R=QRectF(0,0,300,510)
        p.fillRect(R,brush_gradient(QLinearGradient(0,0,20,510),[(0,"#262337"),(.23,"#312545"),(.49,"#1b142b"),(.71,"#131019"),(1,"#100e16")]))
        def glow(x,y,rx,ry,colors):
            p.save();p.translate(x,y);p.scale(rx,ry)
            p.fillRect(QRectF(-1,-1,2,2),brush_gradient(QRadialGradient(QPointF(0,0),1),colors));p.restore()
        glow(38,-24,277,244,[(0,"#dfd2ed"),(.31,"#ae8bc9"),(.56,"#8d62b0"),(.80,"#774696"),(1,"#00672f83")])
        glow(268,30,220,236,[(0,"#bfbdde"),(.26,"#9597cc"),(.54,"#626598"),(.76,"#3e3a65"),(1,"#00342c58")])
        glow(96,88,231,141,[(0,"#aa6ad1"),(.31,"#b882baec"),(.65,"#603d1979"),(1,"#00291446")])
        # Intrados: localised reflected violet rather than flat stripes.
        rim=QPainterPath();rim.moveTo(-44,179);rim.cubicTo(32,152,91,67,180,48);rim.cubicTo(228,37,266,47,313,78)
        body=QPainterPath(rim);body.lineTo(339,385);body.lineTo(-45,385);body.closeSubpath()
        p.fillPath(body,brush_gradient(QLinearGradient(113,28,144,238),[(0,"#aa95bd"),(.14,"#997fba"),(.30,"#6b508f"),(.57,"#392745"),(.80,"#211a2c"),(1,"#17121f")]))
        lighting=brush_gradient(QLinearGradient(-24,135,308,87),[(0,"#007c5a9a"),(.26,"#879c73c9"),(.47,"#dfd7b6f1"),(.63,"#b2d8caec"),(.78,"#609694cc"),(1,"#00665885")])
        for width,opacity in ((34,.085),(25,.095),(18,.12),(12,.14),(8,.16),(4.5,.20),(2,.26),(.8,.22)):
            p.setOpacity(opacity);p.setPen(QPen(lighting,width,Qt.PenStyle.SolidLine,Qt.PenCapStyle.RoundCap));p.setBrush(Qt.BrushStyle.NoBrush);p.drawPath(rim)
        p.setOpacity(1);p.setPen(Qt.PenStyle.NoPen)
        glow(143,77,88,30,[(0,"#73967ca9"),(.48,"#493c214d"),(1,"#0027183b")])
        # A soft, diagonal exit only; no hard boundary where artwork meets type.
        p.fillRect(R,brush_gradient(QLinearGradient(28,114,85,292),[(0,"#00120f18"),(.26,"#20120f18"),(.63,"#bb120f18"),(1,"#120f18")]))
        # Original V monogram, a cut sheet rather than a stock decorative symbol.
        p.save();p.translate(24,22);p.scale(.80,.80)
        for pts in [[(0,0),(6,0),(15,17),(12,23)],[(11,0),(17,0),(20,5.4),(17,11.4)],[(23,0),(29,0),(16,25),(13.2,19.5)]]:
            q=QPainterPath();q.moveTo(*pts[0])
            for pt in pts[1:]:q.lineTo(*pt)
            q.closeSubpath();p.fillPath(q,QColor("#fff"))
        p.restore()
        f=self.font();f.setPixelSize(10);f.setWeight(QFont.Weight.DemiBold);f.setLetterSpacing(QFont.SpacingType.AbsoluteSpacing,1.3);p.setFont(f);p.setPen(QColor("#fff"))
        p.drawText(QPointF(56,36),"VETRA");p.end()
