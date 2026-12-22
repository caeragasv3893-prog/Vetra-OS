"""Small native vector surfaces for Settings. Never sample other windows or scene captures."""
from pathlib import Path
from art import cached_icon
from PyQt6.QtCore import Qt,QRectF,QPointF,QSize
from PyQt6.QtGui import (QColor,QPen,QPainter,QPainterPath,QFont,QLinearGradient,QPalette,
    QRadialGradient,QImageReader,QBrush)
from PyQt6.QtWidgets import QWidget,QStyledItemDelegate,QStyle,QSizePolicy,QComboBox,QApplication
import data,theme

NO=Qt.PenStyle.NoPen
CENTER=Qt.AlignmentFlag.AlignCenter
LEFT=Qt.AlignmentFlag.AlignLeft|Qt.AlignmentFlag.AlignVCenter

def rgba(c,a=255):q=QColor(c);q.setAlpha(a);return q

def line(c,a=255,w=1):
    return QPen(rgba(c,a),w,Qt.PenStyle.SolidLine,Qt.PenCapStyle.RoundCap,Qt.PenJoinStyle.RoundJoin)

def colors():
    pal=QApplication.palette()
    dark=pal.color(QPalette.ColorRole.Base).lightness()<128
    fg=pal.color(QPalette.ColorRole.WindowText).name()
    muted=pal.color(QPalette.ColorRole.PlaceholderText).name()
    return (dark,fg,muted,("#1c1c20" if dark else "#ffffff"),("#29292d" if dark else "#dddde3"))

def letters(p,px,weight=QFont.Weight.Normal):
    f=QFont(p.font());f.setPixelSize(px);f.setWeight(weight);p.setFont(f)

class ValuePicker(QComboBox):
    """Retain the native popup/keyboard model; add an explicit, correctly scaled disclosure."""
    def paintEvent(self,event):
        if self.isEditable():return super().paintEvent(event)
        from surface_optics import curve
        app=QApplication.instance();pal=app.palette()
        dark,fg,muted,_,_=colors();high=pal.color(QPalette.ColorRole.Window).name()=="#000000"
        focused=self.hasFocus() and self.window().testAttribute(Qt.WidgetAttribute.WA_KeyboardFocusChange)
        p=QPainter(self);p.setRenderHints(QPainter.RenderHint.Antialiasing|QPainter.RenderHint.TextAntialiasing)
        r=QRectF(self.rect()).adjusted(1.1,1.1,-1.1,-1.1);path=curve(r,min(9,r.height()/2))
        fill=QColor(("#36363a" if dark else "#ffffff") if self.isEnabled() else ("#2b2b30" if dark else "#ededf0"))
        if self.underMouse() and self.isEnabled():fill=fill.lighter(109) if dark else fill.darker(102)
        p.fillPath(path,fill)
        if focused or high:p.strokePath(path,QPen(QColor(fg) if high else pal.color(QPalette.ColorRole.Highlight),1.6))
        label=self.currentText() or self.placeholderText();f=self.font();p.setFont(f)
        textRect=r.adjusted(10,0,-29,0);current=self.itemIcon(self.currentIndex())
        if not current.isNull():
            size=min(self.iconSize().height(),16)
            current.paint(p,QRectF(textRect.x(),r.center().y()-size/2,size,size).toRect())
            textRect.adjust(size+6,0,0,0)
        ink=QColor(fg if self.isEnabled() and self.currentText() else muted);p.setPen(ink)
        p.drawText(textRect,LEFT,p.fontMetrics().elidedText(label,Qt.TextElideMode.ElideRight,int(textRect.width())))
        p.setPen(line(fg if self.isEnabled() else muted,190,1.35));x=self.width()-15;y=self.height()/2
        p.drawPolyline([QPointF(x-3.5,y-1.6),QPointF(x,y+1.6),QPointF(x+3.5,y-1.6)])
        p.end()


class NavItem(QStyledItemDelegate):
    def sizeHint(self,option,index):return QSize(145,29)
    def paint(self,p,option,index):
        p.save();p.setRenderHint(QPainter.RenderHint.Antialiasing);r=QRectF(option.rect).adjusted(2,1,-2,-1)
        dark,fg,muted,surface,stroke=colors()
        selected=bool(option.state&QStyle.StateFlag.State_Selected)
        hover=bool(option.state&QStyle.StateFlag.State_MouseOver)
        p.setPen(NO)
        if selected or hover:
            p.setBrush(QColor(option.palette.color(QPalette.ColorRole.Highlight) if selected else ("#29292d" if dark else "#f2f2f6")))
            p.drawRoundedRect(r,7,7)
        if selected and option.state&QStyle.StateFlag.State_HasFocus and option.widget and option.widget.window().testAttribute(Qt.WidgetAttribute.WA_KeyboardFocusChange):
            p.setBrush(Qt.BrushStyle.NoBrush);p.setPen(line("#ffffff",225,1.5));p.drawRoundedRect(r.adjusted(2,2,-2,-2),5,5)
        key=index.data(Qt.ItemDataRole.UserRole)
        if key:
            swatch={"display":"#247adf","photos":"#a160c5","audio":"#d84b60","net":"#1380d3",
                    "devices":"#5363d4","power":"#209955","user":"#227cdf","settings":"#747985"}
            box=QRectF(r.x()+8,r.center().y()-9,18,18)
            p.setPen(NO)
            p.setBrush(QColor(swatch.get(key,"#54799e")))
            p.drawRoundedRect(box,4.9,4.9)
            cached_icon(key,False,"#ffffff").paint(p,box.adjusted(2,2,-2,-2).toRect())
        p.setPen(QColor("#ffffff" if selected else fg))
        letters(p,13,QFont.Weight.Medium if selected else QFont.Weight.Normal)
        p.drawText(r.adjusted(32,0,-3,0),LEFT,p.fontMetrics().elidedText(index.data().strip(),Qt.TextElideMode.ElideRight,int(r.width()-42)))
        p.restore()

class Preview(QWidget):
    """Shows an actual active resolution, or the user's current text/contrast preferences."""
    def __init__(self,mode):
        super().__init__();self.mode=mode;self.source="";self.screen={};self.image=None;self.image_key=None
        self.setMinimumHeight(130);self.setSizePolicy(QSizePolicy.Policy.Expanding,QSizePolicy.Policy.Fixed)
        self.setAccessibleName("Pré-visualização do ecrã" if mode=="display" else "Amostra de leitura")
    def setDisplay(self,name,screen):
        self.source=name or "";self.screen=screen or {};self.update()
    def thumb(self,cfg,dark):
        path=cfg.get("wall") or str(Path(__file__).with_name("Eclipse.jpg" if dark else "Luz.jpg"))
        if path!=self.image_key:
            self.image_key=path;r=QImageReader(path);r.setAutoTransform(True)
            if r.size().isValid():
                r.setScaledSize(r.size().scaled(QSize(360,220),Qt.AspectRatioMode.KeepAspectRatio));self.image=r.read()
            else:self.image=None
        return self.image
    def paintEvent(self,e):
        dark,fg,muted,surface,stroke=colors();cfg=data.prefs();contrast=cfg.get("theme")=="Contraste"
        p=QPainter(self);p.setRenderHints(QPainter.RenderHint.Antialiasing|QPainter.RenderHint.SmoothPixmapTransform)
        r=QRectF(self.rect()).adjusted(.7,.7,-.7,-.7);w=r.width();h=r.height()
        clip=QPainterPath();clip.addRoundedRect(r,15,15);p.setClipPath(clip)
        # A single grazing reflection describes a surface. The rest of the page
        # and all controls are opaque, quiet and drawable in high contrast.
        base=QColor(("#121117" if dark else "#efeff4") if not contrast else "#000")
        p.fillPath(clip,base)
        if not contrast:
            glow=QRadialGradient(QPointF(w*.96,h*1.72),max(180,w*.73))
            for stop,light,dusk in [(0,"#c0bbdc","#504462"),(.23,"#d0cce4","#343041"),
                                    (.52,"#e3e1ee","#201e29"),(1,base.name(),base.name())]:
                glow.setColorAt(stop,QColor(dusk if dark else light))
            p.fillPath(clip,glow)
            # Quiet rim, just below the objects rather than a glow on labels.
            p.save()
            p.translate(w*.89,h*1.065);p.scale(1,.125)
            glint=QRadialGradient(QPointF(0,0),min(w*.40,240))
            glint.setColorAt(0,rgba("#b0a7d8" if dark else "#aaa4c3",78 if dark else 68))
            glint.setColorAt(1,rgba(base,0))
            p.setPen(NO);p.setBrush(QBrush(glint));p.drawEllipse(QPointF(0,0),min(w*.40,240),min(w*.40,240));p.restore()
        compact=w<327;x=15 if compact else 20
        if self.mode=="display":
            current=self.screen.get("current") or ""
            display=current.replace("x"," × ") if current else "Sem monitor"
            avail=w*(.54 if w>380 else .62)
            p.setPen(QColor(fg if contrast else muted));letters(p,11,QFont.Weight.Medium)
            p.drawText(QRectF(x,20,avail,19),LEFT,"MONITOR ATIVO" if current else "MONITOR")
            p.setPen(QColor(fg));letters(p,22 if compact else 26,QFont.Weight.Medium)
            p.drawText(QRectF(x,47,avail-x,32),LEFT,p.fontMetrics().elidedText(self.source or "Não detetado",Qt.TextElideMode.ElideRight,int(avail-x)))
            letters(p,13);p.setPen(QColor(muted));hz=self.screen.get("rate")
            try: rate=float(hz) if hz else 0
            except ValueError: rate=0
            orientation=""
            try:
                pw,ph=map(int,current.rstrip("i").split("x"))
                orientation="Vertical" if ph>pw else "Horizontal" if pw>ph else "Quadrado"
            except ValueError: pass
            desc=orientation+(f"   ·   {rate:g} Hz" if rate>0 else "")
            p.drawText(QRectF(x,81,avail-5,21),LEFT,p.fontMetrics().elidedText(desc,Qt.TextElideMode.ElideRight,int(avail-x)))
            if current and "x" in current and w>243:
                try:a,b=map(int,current.rstrip("i").split("x"));aspect=max(.5,min(3.,a/b))
                except (ValueError,ZeroDivisionError):aspect=1.6
                iw=min(166,w*.39);ih=iw/aspect
                if ih>89:iw*=89/ih;ih=89
                cx=w-max(iw/2+13.,w*.218);dy=h*.465
                border=QRectF(cx-iw/2,dy-ih/2,iw,ih)
                p.setPen(line("#c1becb" if dark else "#6c6d77",172,1.1))
                p.setBrush(QColor("#0c0c0f"));p.drawRoundedRect(border,5,5)
                screen=border.adjusted(3,3,-3,-4);path=QPainterPath();path.addRoundedRect(screen,2.7,2.7)
                img=self.thumb(cfg,dark)
                if img is not None and not img.isNull():
                    p.save();p.setClipPath(path,Qt.ClipOperation.IntersectClip)
                    imgr=QRectF(img.rect());a=screen.width()/screen.height()
                    if imgr.width()/imgr.height()>a:
                        sw=imgr.height()*a;imgr.setLeft((imgr.width()-sw)/2);imgr.setWidth(sw)
                    else:
                        sh=imgr.width()/a;imgr.setTop((imgr.height()-sh)/2);imgr.setHeight(sh)
                    p.drawImage(screen,img,imgr);p.restore()
                letters(p,10,QFont.Weight.DemiBold)
                label=display.replace(" × ","×")
                tw=p.fontMetrics().horizontalAdvance(label)+10
                if tw<screen.width()-3:
                    tag=QRectF(screen.left()+4,screen.bottom()-17,tw,14)
                    p.setPen(NO);p.setBrush(rgba("#090a0d",208));p.drawRoundedRect(tag,3,3)
                    p.setPen(QColor("#f7f7fa"));p.drawText(tag,CENTER,label)
                p.setPen(line("#aaa9b5" if dark else "#535461",190,2))
                p.drawLine(QPointF(cx,border.bottom()+2),QPointF(cx,border.bottom()+7))
                p.drawLine(QPointF(cx-12,border.bottom()+9),QPointF(cx+12,border.bottom()+9))
        else:
            large=cfg.get("large",False)
            # A quiet, deliberately clipped optical specimen is not a second item.
            if w>385:
                letters(p,103 if w>500 else 76,QFont.Weight.Light)
                p.setPen(rgba(fg,54 if dark else 49))
                p.drawText(QRectF(w*.715,43,w*.40,h-14),CENTER,"Aa")
            avail=w*.69 if w>385 else w-x*2
            p.setPen(QColor(fg if contrast else muted));letters(p,11,QFont.Weight.Medium)
            p.drawText(QRectF(x,17,avail,19),LEFT,"AMOSTRA DE LEITURA")
            letters(p,26 if large else 22,QFont.Weight.Medium);p.setPen(QColor(fg))
            p.drawText(QRectF(x,46,avail,34),LEFT,"O texto no teu ecrã")
            letters(p,15 if large else 13);p.setPen(QColor(fg if contrast else muted))
            p.drawText(QRectF(x,82,avail,20),LEFT,
                       "Esta linha acompanha o tamanho escolhido." if avail>300 else "Este é o texto secundário.")
        p.setClipping(False);p.setBrush(Qt.BrushStyle.NoBrush);p.setPen(line(fg,180))
        if contrast:p.drawPath(clip)
        p.end()
