"""Portable, native controls for the same persisted choices the Vetra shell uses."""
from PyQt6.QtCore import Qt,QSignalBlocker,QRectF
from PyQt6.QtGui import QPainter,QPainterPath,QPen,QColor,QPalette
from PyQt6.QtWidgets import QWidget,QLabel
from hardware_visual import ValuePicker
import data

OPTIONS=(
    ("notch_style","Formato",(("Notch","notch"),("Ilha","ilha"))),
    ("notch_size","Largura",(("Compacta","compacto"),("Normal","normal"),("Larga","largo"))),
    ("notch_trigger","Abrir painel",(("Ao passar o ponteiro","hover"),("Ao clicar","click"))),
)
DEFAULTS={"notch_style":"notch","notch_size":"normal","notch_trigger":"hover"}

class NotchPreview(QWidget):
    def __init__(self):
        super().__init__();self.cfg={};self.setFixedHeight(64)
        self.setAccessibleName("Pré-visualização do painel superior")
    def setChoices(self,cfg):
        choices={k:cfg.get(k,v) for k,v in DEFAULTS.items()}
        if choices==self.cfg:return
        self.cfg=choices
        self.setAccessibleDescription(("Ilha flutuante" if self.cfg["notch_style"]=="ilha" else "Notch ligado ao topo")+
            " · "+self.cfg["notch_size"]+" · "+("Abrir ao clicar" if self.cfg["notch_trigger"]=="click" else "Abrir ao passar o ponteiro"))
        self.update()
    def paintEvent(self,e):
        p=QPainter(self);p.setRenderHint(QPainter.RenderHint.Antialiasing)
        r=QRectF(self.rect()).adjusted(1.5,1.5,-1.5,-1.5);panel=self.palette().color(QPalette.ColorRole.Base)
        if self.palette().color(QPalette.ColorRole.Base).name()=="#0d0d0d":p.setPen(self.palette().color(QPalette.ColorRole.WindowText))
        else:p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(panel);p.drawRoundedRect(r,11,11)
        width={"compacto":46,"normal":62,"largo":80}.get(self.cfg.get("notch_size"),62)
        island=self.cfg.get("notch_style")=="ilha";h=13.;x=r.center().x()-width/2;y=r.y()+7 if island else r.y()
        ink=QColor("#171719") if panel.lightness()>127 else QColor("#040405")
        p.setPen(Qt.PenStyle.NoPen);p.setBrush(ink)
        if island:p.drawRoundedRect(QRectF(x,y,width,h),h/2,h/2)
        else:
            q=QPainterPath();q.moveTo(x-3,y);q.quadTo(x,y,x+1,y+4);q.quadTo(x+2,y+h,x+10,y+h);q.lineTo(x+width-10,y+h)
            q.quadTo(x+width-2,y+h,x+width-1,y+4);q.quadTo(x+width,y,x+width+3,y);q.closeSubpath();p.drawPath(q)
        p.setBrush(QColor("#bababe"));p.drawRoundedRect(QRectF(r.center().x()-4,y+h/2-1,8,2),1,1)

def add_notch_options(page):
    section=QLabel("Painel superior");section.setObjectName("heading");page.add(section)
    preview=page.add(NotchPreview());controls={}
    for key,label,items in OPTIONS:
        combo=ValuePicker();combo.setObjectName(key);combo.setAccessibleName("Painel superior: "+label)
        for name,value in items:combo.addItem(name,value)
        page.line(label,combo);controls[key]=combo
        def choose(index,k=key,c=combo):
            value=c.itemData(index)
            if value is not None:data.modify(**{k:value});preview.setChoices(data.prefs())
        combo.currentIndexChanged.connect(choose)
    def sync(cfg):
        for k,combo in controls.items():
            idx=combo.findData(cfg.get(k,DEFAULTS[k]))
            if idx<0:idx=combo.findData(DEFAULTS[k])
            if idx!=combo.currentIndex():
                with QSignalBlocker(combo):combo.setCurrentIndex(idx)
        preview.setChoices(cfg)
    sync(data.prefs());return sync
