"""Public time and calendar surfaces. Only compositor-owned artwork and local date."""
import bisect
from PyQt6.QtCore import Qt,QPointF,QRectF,QDate,QLocale
from PyQt6.QtGui import (QColor,QFont,QFontMetricsF,QLinearGradient,QPainter,QPainterPath,
                         QPen,QTransform,QPalette)
from PyQt6.QtWidgets import QLabel,QWidget

# Normalised ridge of the middle, silver foreground fold in the native 3840x2160
# Seda artwork. These coordinates track the actual large luminance edge of the
# packaged image; they are not a generic mask laid across each glyph.
RIDGE=((0,1.02),(.25,1.002),(.27,.9822),(.289,.9609),(.309,.9361),(.329,.9112),(.349,.8845),(.368,.8579),(.388,.8277),(.408,.7993),(.428,.7709),(.447,.7425),(.467,.7158),(.487,.6892),(.507,.6625),(.526,.6394),(.546,.6163),(.566,.595),(.586,.5755),(.605,.5577),(.625,.540),(.645,.5222),(.664,.508),(.684,.4938),(.704,.4796),(.724,.4654),(.743,.4547),(.763,.4405),(.783,.4281),(.803,.4174),(.822,.405),(.842,.3925),(.862,.3801),(.882,.3677),(.901,.3552),(.921,.3428),(.941,.3286),(.961,.3144),(.98,.302),(1,.2895))
def crop(w,h):
    sw=max(w,h*16/9);sh=sw*9/16
    return (w-sw)*.5,(h-sh)*.5,sw,sh

def fold_at(w,h,x):
    ox,oy,sw,sh=crop(w,h);u=max(0.,min(1.,(x-ox)/sw))
    idx=min(len(RIDGE)-1,max(1,bisect.bisect_right([p[0] for p in RIDGE],u)))
    a,b=RIDGE[idx-1],RIDGE[idx];t=(u-a[0])/(b[0]-a[0])
    return oy+(a[1]+(b[1]-a[1])*t)*sh

def foreground(w,h,x,y):
    ox,oy,sw,sh=crop(w,h)
    path=QPainterPath(QPointF(ox-x,oy+1.02*sh-y))
    for u,v in RIDGE:path.lineTo(ox+u*sw-x,oy+v*sh-y)
    path.lineTo(ox+sw-x,oy+sh+8-y);path.lineTo(ox-x,oy+sh+8-y);path.closeSubpath()
    return path

class DepthClock(QLabel):
    def __init__(self,parent):
        super().__init__(parent);self.setObjectName("clock");self.setAccessibleName("Hora")
        self.setTextFormat(Qt.TextFormat.PlainText);self.key=None;self.raw=None;self.visible_path=None
    def paths(self):
        key=(self.text(),self.width(),self.height(),self.x(),self.y(),self.parent().size().width(),
             self.parent().size().height(),self.font().family())
        if self.key==key:return self.raw,self.visible_path
        f=QFont(self.font());f.setPixelSize(100);f.setWeight(QFont.Weight.Medium)
        fm=QFontMetricsF(f);std=fm.horizontalAdvance("0");colon=round(std*.59)
        glyph=QPainterPath();glyph.setFillRule(Qt.FillRule.WindingFill);advance=0
        # A constant optical grid stops 11:11 growing wider than 08:08.
        for ch in self.text():
            width=colon if ch==":" else std
            unit=QPainterPath();unit.setFillRule(Qt.FillRule.WindingFill);unit.addText(0,0,f,ch)
            bounds=unit.boundingRect()
            unit.translate(advance+width*.5-bounds.center().x(),0)
            glyph.addPath(unit);advance+=width
        ref=QPainterPath();ref.addText(0,0,f,'0');v=ref.boundingRect()
        area=QRectF(1,2,self.width()-2,self.height()-4)
        mx=QTransform();mx.translate(area.left(),area.top());mx.scale(area.width()/max(1,advance),area.height()/max(1,v.height()));mx.translate(0,-v.top())
        self.raw=mx.map(glyph);self.raw.setFillRule(Qt.FillRule.WindingFill)
        layer=foreground(key[5],key[6],key[3],key[4])
        # Clip the painter, not the glyph: boolean subtraction of a font's
        # overlapping contours can punch non-existent square holes in "4".
        paper=QPainterPath();paper.addRect(QRectF(self.rect()).adjusted(-2,-2,2,2))
        self.ink_clip=paper if self.parent().photo.isNull() else paper.subtracted(layer)
        self.visible_path=self.raw.simplified().intersected(self.ink_clip);self.key=key
        return self.raw,self.visible_path
    def paintEvent(self,_):
        raw,visible=self.paths()
        p=QPainter(self);p.setRenderHint(QPainter.RenderHint.Antialiasing)
        opacity=self.palette().color(self.foregroundRole()).alphaF()
        p.setOpacity(opacity)
        # Pigment suspended in the surface: high contrast up top, deeper tint
        # where the silver fold meets the figures. No duplicate outline glyph.
        g=QLinearGradient(0,0,self.width()*.22,self.height())
        for s,col in ((0,QColor(232,241,247,228)),(.46,QColor(207,222,235,221)),(1,QColor(162,185,208,196))):g.setColorAt(s,col)
        p.setClipPath(self.ink_clip);p.fillPath(raw,g)

class Month(QWidget):
    """Civil calendar only; no accounts, appointments, files or notifications."""
    def __init__(self,parent):
        super().__init__(parent);self.day=QDate.currentDate();self.locale=QLocale('pt_PT')
        self.setAccessibleName("Calendário público")
        self.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents)
    def set_day(self,day):
        if self.day!=day:self.day=day;self.update()
        self.setAccessibleDescription(self.locale.toString(day,"dddd, d 'de' MMMM 'de' yyyy"))
    def paintEvent(self,_):
        p=QPainter(self);p.setRenderHint(QPainter.RenderHint.Antialiasing)
        w,h=self.width(),self.height();first=QDate(self.day.year(),self.day.month(),1);offset=first.dayOfWeek()-1
        g=QLinearGradient(0,0,w,h);g.setColorAt(0,QColor(30,40,52,170));g.setColorAt(1,QColor(14,20,28,108))
        p.setPen(QPen(QColor(218,231,242,48),.8));p.setBrush(g);p.drawRoundedRect(QRectF(.75,.75,w-1.5,h-1.5),16,16)
        f=QFont(self.font());f.setPixelSize(13);f.setWeight(QFont.Weight.DemiBold)
        p.setFont(f);p.setPen(QColor("#eef3f6"));m=self.locale.toString(first,"MMMM");p.drawText(QRectF(13,9,w-24,20),Qt.AlignmentFlag.AlignLeft|Qt.AlignmentFlag.AlignVCenter,m.capitalize())
        f.setWeight(QFont.Weight.Normal);f.setPixelSize(10);p.setFont(f);p.setPen(QColor("#cad5de"))
        cell=(w-20)/7;left=10;top=31;row=(h-57)/6
        for c,ch in enumerate(("S","T","Q","Q","S","S","D")):p.drawText(QRectF(left+c*cell,top,cell,15),Qt.AlignmentFlag.AlignCenter,ch)
        for day in range(1,first.daysInMonth()+1):
            idx=offset+day-1;r,c=divmod(idx,7);box=QRectF(left+c*cell,top+17+r*row,cell,row)
            if day==self.day.day():
                p.setPen(Qt.PenStyle.NoPen);p.setBrush(QColor("#dae6ed"));d=min(row-2,cell-3);ct=box.center()
                p.drawEllipse(QRectF(ct.x()-d/2,ct.y()-d/2,d,d));p.setPen(QColor("#1c2832"))
            else:p.setPen(QColor("#dce7ed"))
            p.drawText(box,Qt.AlignmentFlag.AlignCenter,str(day))
