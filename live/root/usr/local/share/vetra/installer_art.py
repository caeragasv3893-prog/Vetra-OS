"""Native setup navigation: landscape medallion and steps on a frosted sidebar."""
from PyQt6.QtCore import Qt, QRectF, QPointF
from PyQt6.QtGui import QColor,QFont,QPainter,QPainterPath,QPen,QLinearGradient,QPalette
from PyQt6.QtWidgets import QVBoxLayout,QWidget
from art import icon

class Step(QWidget):
    def __init__(self,index,caption):
        super().__init__();self.index=index;self.caption=caption;self.step=0
        self.setFixedHeight(34);self.setAccessibleName(caption)
    def paintEvent(self,_):
        p=QPainter(self);p.setRenderHint(QPainter.RenderHint.Antialiasing)
        dark=self.palette().color(QPalette.ColorRole.Window).lightness()<128
        current=self.step==self.index;done=self.index<self.step;y=self.height()/2
        text=QColor('#f6f7fa' if dark else '#223044')
        sub=QColor('#bec4ce' if dark else '#576473')
        p.setPen(Qt.PenStyle.NoPen)
        if current:
            p.setBrush(QColor(119,163,208,48 if dark else 34))
            p.drawRoundedRect(QRectF(.75,1,self.width()-1.5,self.height()-2),9,9)
        p.setBrush(QColor('#80a9ce' if dark else '#486e99') if current or done else Qt.BrushStyle.NoBrush)
        p.setPen(QPen(QColor('#9daeba' if dark else '#8594a1') if not (current or done) else Qt.GlobalColor.transparent,1.15))
        p.drawEllipse(QPointF(17.5,y),7,7)
        if done:
            check=QPainterPath(QPointF(14.1,y));check.lineTo(16.6,y+2.3);check.lineTo(21.3,y-2.7)
            p.setPen(QPen(QColor('#172d42' if dark else '#ffffff'),1.4,Qt.PenStyle.SolidLine,Qt.PenCapStyle.RoundCap,Qt.PenJoinStyle.RoundJoin));p.setBrush(Qt.BrushStyle.NoBrush);p.drawPath(check)
        elif current:
            p.setBrush(QColor('#243746' if dark else '#f7fbff'));p.setPen(Qt.PenStyle.NoPen);p.drawEllipse(QPointF(17.5,y),2.3,2.3)
        f=self.font();f.setPixelSize(13);f.setWeight(QFont.Weight.DemiBold if current else QFont.Weight.Normal);p.setFont(f);p.setPen(text if current else sub)
        p.drawText(QRectF(34,0,self.width()-35,self.height()),Qt.AlignmentFlag.AlignLeft|Qt.AlignmentFlag.AlignVCenter,self.caption)

class Atmosphere(QWidget):
    def __init__(self,titles):
        super().__init__();self.titles=titles;self.setMinimumWidth(178);self.setMaximumWidth(228)
        self.setAccessibleName("Progresso da instalação")
        lay=QVBoxLayout(self);lay.setContentsMargins(10,109,10,16);lay.setSpacing(2)
        self.rows=[]
        for i,t in enumerate(titles):
            row=Step(i,t);lay.addWidget(row);self.rows.append(row)
        lay.addStretch(1)
        self._icon=None;self._dark=None
    def resizeEvent(self,event):
        super().resizeEvent(event)
        short=self.height()<410
        if hasattr(self,"rows"):
            self.layout().setContentsMargins(9,83 if short else 109,9,10)
            for row in self.rows:row.setFixedHeight(27 if short else 34)
    def setStep(self,n):
        for row in self.rows:
            row.step=n;row.setAccessibleDescription("Atual" if n==row.index else "Concluído" if row.index<n else "Por fazer")
            row.update()
    def paintEvent(self,event):
        p=QPainter(self);p.setRenderHint(QPainter.RenderHint.Antialiasing)
        dark=self.palette().color(QPalette.ColorRole.Window).lightness()<128
        r=QRectF(self.rect()).adjusted(.75,.75,-.75,-.75)
        g=QLinearGradient(r.topLeft(),r.bottomRight());g.setColorAt(0,QColor('#343e4a' if dark else '#e4ebf3'));g.setColorAt(.65,QColor('#283038' if dark else '#eff1f3'));g.setColorAt(1,QColor('#333c45' if dark else '#e3e8ec'))
        p.setBrush(g);p.setPen(QPen(QColor('#495662' if dark else '#ccd4dc'),1));p.drawRoundedRect(r,12,12)
        top=15 if self.height()<410 else 25
        if self._icon is None or self._dark!=dark:
            self._icon=icon('install',True);self._dark=dark
        from PyQt6.QtCore import QRect
        self._icon.paint(p,QRect(13,top,40,40))
        f=self.font();f.setPixelSize(16);f.setWeight(QFont.Weight.DemiBold);p.setFont(f);p.setPen(QColor('#f6f7f8' if dark else '#223345'))
        p.drawText(QRectF(59,top,self.width()-62,25),Qt.AlignmentFlag.AlignLeft|Qt.AlignmentFlag.AlignBottom,'Vetra OS')
        f.setPixelSize(12);f.setWeight(QFont.Weight.Normal);p.setFont(f);p.setPen(QColor('#bec9d0' if dark else '#4c6071'))
        p.drawText(QRectF(59,top+24,self.width()-62,17),Qt.AlignmentFlag.AlignLeft|Qt.AlignmentFlag.AlignTop,'Instalação')
