"""Presentation of the native Vetra sign-in seat. No user data or auth routines."""
from pathlib import Path
from math import sin,pi
from PyQt6.QtCore import Qt, QEvent, QSize, QSizeF, QRectF, QPointF, QTimer, QVariantAnimation, QEasingCurve
from PyQt6.QtGui import (QColor, QFont, QFontMetricsF, QFontDatabase, QIcon, QPalette, QPainter, QPen,
    QPainterPath, QLinearGradient, QRadialGradient, QPixmap, QKeySequence, QShortcut)
from PyQt6.QtSvg import QSvgRenderer
from PyQt6.QtWidgets import (QFrame,QHBoxLayout,QLabel,QLineEdit,QPushButton,QVBoxLayout,QWidget,QGraphicsOpacityEffect,QMenu)

DATA=Path(__file__).resolve().parent
BRAND=Path("/usr/share/icons/hicolor/scalable/apps/vetra.svg")
REDUCE=Path("/etc/vetra/reduce-motion")
CENTER=Qt.AlignmentFlag.AlignCenter

def label(text="", name=""):
    w=QLabel(text);w.setTextFormat(Qt.TextFormat.PlainText);w.setObjectName(name)
    return w

def native_font():
    families=QFontDatabase.families()
    fam=next((x for x in ("Inter","Inter Variable","Noto Sans","DejaVu Sans") if x in families),"Sans Serif")
    return QFont(fam,11)

def ink(col,width=1.5):
    return QPen(QColor(col),width,Qt.PenStyle.SolidLine,Qt.PenCapStyle.RoundCap,Qt.PenJoinStyle.RoundJoin)

class GlassTime(QLabel):
    """Optically centered native digits with fixed minute cells and wallpaper-derived ink."""
    def face(self):
        f=self.font()
        key=(self.text(),f.toString(),f.pixelSize(),f.weight(),self.width(),self.height())
        if getattr(self,"_face_key",None)==key:return self._face
        path=QPainterPath();path.setFillRule(Qt.FillRule.WindingFill)
        fm=QFontMetricsF(f)
        step=max(fm.horizontalAdvance(ch) for ch in "0123456789")
        # Give the colon less room than a numeral. No stretched/compressed glyphs.
        advances=[step*.47 if c==":" else step*.96 for c in self.text()]
        x=(self.width()-sum(advances))*.5
        zero=QPainterPath();zero.addText(0,0,f,"0")
        baseline=self.height()*.5-zero.boundingRect().center().y()
        for c,advance in zip(self.text(),advances):
            unit=QPainterPath();unit.addText(0,0,f,c)
            unit.translate(x+advance*.5-unit.boundingRect().center().x(),baseline)
            path.addPath(unit);x+=advance
        self._face_key,self._face=key,path
        return path
    def paintEvent(self,_):
        p=QPainter(self);p.setRenderHint(QPainter.RenderHint.Antialiasing)
        glyph=self.face()
        if glyph.isEmpty():return
        seat=self.parent()
        if getattr(seat,"solid",False):
            p.fillPath(glyph,QColor("#fff"));return
        p.save();p.setClipPath(glyph)
        # Refract just the public, pre-authentication background already painted
        # by this seat. Child text never samples the screen or a home directory.
        scene=getattr(seat,"cached",None)
        if scene is not None and not scene.isNull():
            d=scene.devicePixelRatio();source=QRectF(self.x()*d,(self.y()-6)*d,self.width()*d,self.height()*d)
            p.setRenderHint(QPainter.RenderHint.SmoothPixmapTransform)
            p.drawPixmap(QRectF(self.rect()),scene,source)
        box=glyph.boundingRect()
        g=QLinearGradient(box.topLeft(),box.bottomRight())
        dark=getattr(seat,"clock_dark",False)
        for t,light,ink in ((0,(255,255,255,250),(12,23,37,248)),(.47,(246,250,255,237),(14,26,44,238)),(1,(228,240,251,213),(20,34,48,222))):
            g.setColorAt(t,QColor(*(ink if dark else light)))
        p.fillRect(self.rect(),g);p.restore()

class Dayline(QLabel):
    """The actual lock state, not a decorative lock on a cold-boot screen."""
    def sizeHint(self):
        size=super().sizeHint()
        if self.parent().locked:size.setWidth(size.width()+round(self.fontMetrics().height()*.92))
        return size
    def paintEvent(self,_):
        p=QPainter(self);p.setRenderHint(QPainter.RenderHint.Antialiasing);p.setRenderHint(QPainter.RenderHint.TextAntialiasing)
        dark=getattr(self.parent(),"clock_dark",False) and not getattr(self.parent(),"solid",False)
        color=QColor("#101e30" if dark else "#f8fafc")
        p.setPen(color)
        x=0
        if self.parent().locked:
            size=self.fontMetrics().height()*.50
            margin=size*.18;cy=self.height()*.5
            shackle=QPainterPath();shackle.moveTo(margin+size*.23,cy)
            shackle.lineTo(margin+size*.23,cy-size*.26)
            shackle.cubicTo(margin+size*.23,cy-size*.63,margin+size*.76,cy-size*.63,margin+size*.76,cy-size*.26)
            shackle.lineTo(margin+size*.76,cy)
            p.setPen(QPen(color,max(1.05,size*.10),Qt.PenStyle.SolidLine,Qt.PenCapStyle.RoundCap))
            p.drawPath(shackle);p.setPen(Qt.PenStyle.NoPen);p.setBrush(color)
            p.drawRoundedRect(QRectF(margin+size*.07,cy-size*.08,size*.85,size*.58),size*.14,size*.14)
            x=round(self.fontMetrics().height()*.92)
        p.setPen(color);p.drawText(self.rect().adjusted(x,0,0,0),Qt.AlignmentFlag.AlignCenter,self.text())

class ClockOptions(QPushButton):
    def __init__(self,seat):
        super().__init__(seat);self.seat=seat;self.setText("Aa");self.setFixedSize(40,38)
        self.setAccessibleName("Aspeto do relógio e acessibilidade")
        self.setToolTip("Aspeto do relógio e acessibilidade")
        self.setStyleSheet("QPushButton{background:transparent;color:#f5f8fc;border:1px solid transparent;border-radius:8px;font-size:14px;font-weight:600}QPushButton:hover,QPushButton:focus{background:rgba(24,30,39,180);border-color:#aab8c3}")
        self.clicked.connect(self.open_menu)
    def open_menu(self):
        g=self.seat;menu=QMenu(g);menu.setAttribute(Qt.WidgetAttribute.WA_DeleteOnClose)
        menu.setStyleSheet("QMenu{background:#242730;color:#fff;border:1px solid #707786;padding:5px;border-radius:8px}QMenu::item{padding:7px 14px}QMenu::item:selected{background:#475967}")
        def act(t,state,fn):
            a=menu.addAction(t);a.setCheckable(True);a.setChecked(state);a.triggered.connect(lambda _checked:fn())
        act("Números de traço forte",g.bold_clock,lambda:g.set_bold_clock(not g.bold_clock))
        if g.locked:act("Relógio de profundidade  ·  F7",g.depth_style,lambda:g.set_depth_style(not g.depth_style))
        menu.addSeparator();act("Contraste elevado  ·  F9",g.solid,g.toggle_contrast)
        act("Reduzir movimento  ·  F8",g.reduced,lambda:g.set_reduced(not g.reduced))
        from PyQt6.QtCore import QPoint
        menu.popup(self.mapToGlobal(QPoint(self.width()-menu.sizeHint().width(),self.height()+4)))

class Action(QPushButton):
    """The button is part of the actual input row, with the same keyboard action."""
    def paintEvent(self,_):
        p=QPainter(self);p.setRenderHint(QPainter.RenderHint.Antialiasing)
        r=QRectF(self.rect()).adjusted(3,3,-3,-3)
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(QColor("#c5d3df" if self.isDown() else ("#fafcff" if self.underMouse() else "#e2e8ef")) if self.isEnabled() else QColor("#515965"))
        p.drawEllipse(r)
        if self.hasFocus() and self.isEnabled():
            p.setBrush(Qt.BrushStyle.NoBrush);p.setPen(ink("#dce8f6",1));p.drawEllipse(r.adjusted(-2,-2,2,2))
        x,y=r.center().x(),r.center().y()
        p.setPen(ink("#19232e" if self.isEnabled() else "#b1bac6",1.75))
        if getattr(self,"waiting",False):
            p.setBrush(Qt.BrushStyle.NoBrush);p.setPen(ink("#e4edf7",1.65))
            p.drawArc(QRectF(x-5.7,y-5.7,11.4,11.4),(90-getattr(self,"spin",0))*16,245*16)
            return
        if self.text()=="Tentar novamente":
            p.setBrush(Qt.BrushStyle.NoBrush)
            p.drawArc(QRectF(x-5,y-5,10,10),48*16,270*16)
            path=QPainterPath(QPointF(x+5,y-6));path.lineTo(x+5,y-2);path.lineTo(x+1,y-2)
        else:
            path=QPainterPath(QPointF(x-5,y));path.lineTo(x+5,y);path.moveTo(x,y-5);path.lineTo(x+5,y);path.lineTo(x,y+5)
        p.drawPath(path)
    def keyPressEvent(self,e):
        if e.key() in (Qt.Key.Key_Return,Qt.Key.Key_Enter):self.click();e.accept();return
        super().keyPressEvent(e)

class Stamp(QWidget):
    """Optical account seal, transitioning between blind/manual and named input."""
    def __init__(self,parent):
        super().__init__(parent);self.name="";self.pulse=1.
        self.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents)
        self.setAccessibleName("Identidade da conta")
    def paintEvent(self,_):
        p=QPainter(self);p.setRenderHint(QPainter.RenderHint.Antialiasing)
        w,h=self.width(),self.height()
        d=(min(w,h)-4.)*(.92+.08*self.pulse);x=(w-d)/2;y=(h-d)/2
        r=QRectF(x,y,d,d)
        p.setPen(Qt.PenStyle.NoPen)
        g=QLinearGradient(r.topLeft(),r.bottomRight())
        for s,c in ((0,"#c9d4db"),(.26,"#849ba7"),(.62,"#536e7b"),(1,"#314e5b")):g.setColorAt(s,QColor(c))
        p.setBrush(g);p.drawEllipse(r)
        clip=QPainterPath();clip.addEllipse(r);p.setClipPath(clip)
        # One folded coastal horizon, rather than a family of colored avatar tiles.
        wave=QPainterPath(QPointF(x-d*.16,y+d*.80))
        wave.cubicTo(x+d*.31,y+d*1.03,x+d*.53,y+d*.32,x+d*1.15,y+d*.13)
        wave.lineTo(x+d*1.15,y+d*1.1);wave.lineTo(x-d*.16,y+d*1.1);wave.closeSubpath()
        p.fillPath(wave,QColor(11,19,32,115))
        p.setClipping(False);p.setBrush(Qt.BrushStyle.NoBrush);p.setPen(ink("#b9c3cf",.9));p.drawEllipse(r.adjusted(.5,.5,-.5,-.5))
        # The public avatar is original seat artwork, not account imagery.
        # A small luminous folded ribbon remains recognizable at 32 device px.
        p.setPen(Qt.PenStyle.NoPen)
        warm=QLinearGradient(x,y,x+d*.9,y+d);warm.setColorAt(0,QColor("#d2b7ff"));warm.setColorAt(.38,QColor("#9095f0"));warm.setColorAt(.7,QColor("#65c1db"));warm.setColorAt(1,QColor("#2b5575"))
        p.setClipPath(clip);p.fillPath(clip,warm)
        wave=QPainterPath(QPointF(x-d*.09,y+d*.7))
        wave.cubicTo(x+d*.31,y+d*.52,x+d*.28,y+d*.13,x+d*.87,y+d*.07)
        wave.cubicTo(x+d*.53,y+d*.23,x+d*.64,y+d*.55,x+d*.16,y+d*.82)
        wave.lineTo(x-d*.09,y+d*.9);wave.closeSubpath();p.fillPath(wave,QColor(246,239,254,175))
        wave=QPainterPath(QPointF(x-d*.1,y+d*.80));wave.cubicTo(x+d*.44,y+d*.79,x+d*.62,y+d*.13,x+d*1.14,y+d*.38)
        wave.cubicTo(x+d*.50,y+d*.45,x+d*.53,y+d*.95,x-d*.10,y+d*1.09);wave.closeSubpath();p.fillPath(wave,QColor(49,62,136,187))
        p.setClipping(False);p.setBrush(Qt.BrushStyle.NoBrush);p.setPen(ink("#d6dcec",.8));p.drawEllipse(r.adjusted(.5,.5,-.5,-.5))

class InputWell(QFrame):
    def __init__(self,parent):
        super().__init__(parent);self.attention=0.;self.denied=False
    def paintEvent(self,_):
        p=QPainter(self);p.setRenderHint(QPainter.RenderHint.Antialiasing)
        frame=QRectF(self.rect()).adjusted(1.5,1.5,-1.5,-1.5)
        focused=any(c.hasFocus() for c in self.findChildren(QWidget))
        col=QColor("#e2b9ae" if self.denied else ("#c8d5e0" if focused else "#82909e"))
        col.setAlpha(round(154+64*self.attention) if focused or self.denied else 105)
        p.setPen(QPen(col,1.15 if not self.denied else 1.65))
        fill=QLinearGradient(0,0,0,self.height());fill.setColorAt(0,QColor(48,64,78,206));fill.setColorAt(.45,QColor(35,47,58,197));fill.setColorAt(1,QColor(29,40,52,209))
        p.setBrush(QColor('#13202f') if getattr(self,'solid',False) else fill);p.drawRoundedRect(frame,frame.height()/2,frame.height()/2)
        # One specular lip, confined to the upper third, not a neon halo.
        p.setClipRect(QRectF(0,0,self.width(),self.height()*.28));p.setBrush(Qt.BrushStyle.NoBrush);p.setPen(ink("#58616c",.7))
        p.drawRoundedRect(frame.adjusted(1.5,1.5,-1.5,-1.5),frame.height()/2-1,frame.height()/2-1)

class MotionButton(QPushButton):
    def __init__(self,parent):
        super().__init__(parent);self.setCheckable(True);self.setFixedSize(42,40)
        self.setAccessibleName("Reduzir movimento");self.setToolTip("Reduzir movimento (F8)")
    def paintEvent(self,_):
        p=QPainter(self);p.setRenderHint(QPainter.RenderHint.Antialiasing)
        p.setPen(ink("#e4e9ef",1.5));p.setBrush(QColor(15,21,30,130) if self.underMouse() or self.hasFocus() else Qt.BrushStyle.NoBrush)
        if self.hasFocus() or self.underMouse():
            p.setPen(ink("#b9c9d6" if self.hasFocus() else "#56616d",.9));p.drawRoundedRect(QRectF(2,2,38,36),17,17);p.setPen(ink("#e4e9ef",1.5))
        x,y=21.,20.
        if self.isChecked():
            p.drawLine(QPointF(x-2,y-5),QPointF(x-2,y+5));p.drawLine(QPointF(x+3,y-5),QPointF(x+3,y+5))
        else:
            # A moving point with two short trails; not a menu affordance.
            p.setBrush(Qt.BrushStyle.NoBrush);p.drawEllipse(QRectF(x-.7,y-4,8,8))
            p.drawLine(QPointF(x-7.5,y-2.8),QPointF(x-2.5,y-2.8))
            p.drawLine(QPointF(x-10,y+2.8),QPointF(x-3.5,y+2.8))
    def nextCheckState(self):
        super().nextCheckState()
        self.setToolTip("Permitir movimento (F8)" if self.isChecked() else "Reduzir movimento (F8)")

class Backdrop(QWidget):
    def __init__(self):
        super().__init__(None,Qt.WindowType.FramelessWindowHint)
        # Only root-packaged, public art is rendered before authentication.
        self.depth_style=False
        self.landscape=QSvgRenderer(str(DATA/"greeter-art"/"encosta.svg"),self)
        self.bridge=QSvgRenderer(str(DATA/"greeter-art"/"tejo.svg"),self)
        # Only the public, immutable default is allowed before authentication.
        # Never inspect HOME, preferences, thumbnails or the last user's photo.
        self.stock=QPixmap(str(DATA/"Luz.jpg")) if (DATA/"Luz.jpg").is_file() else QPixmap()
        self.cached=None;self.cache_key=None
    def artbox(self):return self.rect()
    def paintEvent(self,event):
        p=QPainter(self)
        w,h=self.width(),self.height();dpr=self.devicePixelRatioF()
        key=(w,h,round(dpr,3),getattr(self,"locked",False),self.depth_style,getattr(self,"solid",False))
        if self.cache_key!=key:
            target=QPixmap(max(1,round(w*dpr)),max(1,round(h*dpr)));target.setDevicePixelRatio(dpr)
            target.fill(QColor("#111820"));q=QPainter(target)
            q.setRenderHint(QPainter.RenderHint.SmoothPixmapTransform)
            area=QRectF(0,0,w,h)
            art=self.landscape if self.depth_style else self.bridge
            use_photo=not self.depth_style and not self.stock.isNull()
            if art.isValid() or use_photo:
                size=QSizeF(self.stock.size() if use_photo else art.defaultSize());size.scale(area.size(),Qt.AspectRatioMode.KeepAspectRatioByExpanding)
                dest=QRectF(0,0,size.width(),size.height());dest.moveCenter(area.center())
                q.setRenderHint(QPainter.RenderHint.Antialiasing)
                if use_photo:q.drawPixmap(dest,self.stock,QRectF(self.stock.rect()))
                else:art.render(q,dest)
            # Keep the actual desktop wallpaper unbroken; a local photographic
            # vignette provides contrast without ever sampling the user's desktop.
            g=QLinearGradient(0,0,0,h)
            for s,a in ((0,63),(.25,17),(.49,0),(.72,4),(1,75)):g.setColorAt(s,QColor(9,12,17,a))
            q.fillRect(area,g)
            cx,cy=w*.50,h*(.76 if self.depth_style else .91)
            shade=QRadialGradient(cx,cy,max(260,min(500,w*.46)))
            shade.setColorAt(0,QColor(10,14,20,140 if self.depth_style else 77));shade.setColorAt(.56,QColor(10,14,20,90 if self.depth_style else 46));shade.setColorAt(1,QColor(13,17,24,0))
            q.fillRect(area,shade)
            if self.depth_style:
                # Feedback may sit over the coastal ridge. A bounded lens
                # supports those few lines, not a banner or opaque form panel.
                q.save();q.translate(w*.5,h*(.73 if h<570 else .81));q.scale(1,.54)
                rr=max(210,min(370,w*.37));lens=QRadialGradient(0,0,rr)
                lens.setColorAt(0,QColor(6,11,18,173));lens.setColorAt(.55,QColor(6,11,18,114));lens.setColorAt(1,QColor(6,11,18,0))
                q.fillRect(QRectF(-rr,-rr,rr*2,rr*2),lens);q.restore()
            # Sample a tiny map once per resize/style, never per frame. An entirely
            # light clock region can carry charcoal type; mixed light/dark sky
            # gets a local soft scrim behind the date and time, not a rectangle.
            q.end()
            sky=target.scaled(48,32,Qt.AspectRatioMode.IgnoreAspectRatio,Qt.TransformationMode.SmoothTransformation).toImage()
            def luminance(c):
                v=[a/12.92 if a<=.04045 else ((a+.055)/1.055)**2.4 for a in (c.redF(),c.greenF(),c.blueF())]
                return sum(a*b for a,b in zip(v,(.2126,.7152,.0722)))
            samples=sorted(luminance(sky.pixelColor(x,y)) for x in range(14,35) for y in range(3,10))
            self.clock_dark=not self.depth_style and not getattr(self,"solid",False) and samples[len(samples)//12]>.36
            bright=samples[-1]
            if getattr(self,"solid",False) or (not self.clock_dark and bright>.18 and not self.depth_style):
                q=QPainter(target);q.translate(w*.5,h*.20);q.scale(1,.70)
                radius=max(220,min(w*.67,h*.97))
                shade=QRadialGradient(0,0,radius);alpha=222 if getattr(self,"solid",False) else min(176,int(60+bright*142))
                shade.setColorAt(0,QColor(11,21,36,alpha));shade.setColorAt(.55,QColor(11,21,36,round(alpha*.92)));shade.setColorAt(1,QColor(11,21,36,0))
                q.fillRect(QRectF(-radius,-radius,2*radius,2*radius),shade);q.end()
            # Known controls remain white independently of the clock. On bright
            # artwork lower only their immediate background, not the whole sky.
            q=QPainter(target)
            def local_shade(cx,cy,rx,ry,alpha):
                q.save();q.translate(cx,cy);q.scale(1,ry/rx)
                sg=QRadialGradient(0,0,rx)
                sg.setColorAt(0,QColor(6,12,22,alpha));sg.setColorAt(.55,QColor(6,12,22,alpha));sg.setColorAt(1,QColor(6,12,22,0))
                q.fillRect(QRectF(-rx,-rx,2*rx,2*rx),sg);q.restore()
            def max_lum(xs,ys):return max(luminance(sky.pixelColor(x,y)) for x in xs for y in ys)
            if max_lum(range(35,48),range(0,4))>.15:
                local_shade(w-min(115,w*.15),0,max(200,w*.16),max(120,h*.15),174)
            if max_lum(range(17,32),range(24,32))>.15:
                local_shade(w*.5,h*.94,max(225,w*.22),max(150,h*.23),180)
            if max_lum(range(0,7),range(28,32))>.15:
                local_shade(0,h,max(155,w*.12),max(110,h*.12),169)
            q.end()
            self.cached=target;self.cache_key=key
            self.diffused=target.scaled(max(2,round(w*dpr/11)),max(2,round(h*dpr/11)),Qt.AspectRatioMode.IgnoreAspectRatio,Qt.TransformationMode.SmoothTransformation)
        p.drawPixmap(0,0,self.cached)
        strength=getattr(self,"material_strength",0.)
        if strength>0 and not self.depth_style:
            p.save();p.setRenderHint(QPainter.RenderHint.SmoothPixmapTransform)
            # Keep the time and the horizon sharp while typing. The only
            # diffuse layer is the input well; track its actual geometry.
            if hasattr(self,"well"):
                at=self.well.mapTo(self,self.well.rect().topLeft());rect=QRectF(at.x()+1,at.y()+1,self.well.width()-2,self.well.height()-2)
                aperture=QPainterPath();aperture.addRoundedRect(rect,rect.height()*.5,rect.height()*.5);p.setClipPath(aperture)
            p.setOpacity(.64*strength);p.drawPixmap(QRectF(0,0,w,h),self.diffused,QRectF(self.diffused.rect()));p.setOpacity(1.)
            p.fillRect(self.rect(),QColor(12,18,26,round(56*strength)));p.restore()

class SeatView(Backdrop):
    def build(self,brand):
        self.setStyleSheet("""
            QLabel { color:#f8fafc;background:transparent; }
            QLabel#date { font-weight:550; }
            QLabel#caption { color:#d5dde6;font-size:13px;font-weight:450; }
            QLabel#fieldLabel { color:#f0f3f6;font-size:13px; }
            QLabel#note { color:#ffdbcc;font-size:13px; }
            QLineEdit { color:#f5f8fc;background:transparent;border:0;padding:0 2px;font-size:15px;selection-background-color:#4b617a; }
            QPushButton#back { border:0;background:transparent;color:#e4eaf2;font-size:13px;padding:3px 8px; }
            QPushButton#back:hover,QPushButton#back:focus { text-decoration:underline;color:white; }
        """)
        self.mark=QWidget(self);top=QHBoxLayout(self.mark);top.setContentsMargins(0,0,0,0);top.setSpacing(7)
        if brand.exists():
            logo=label();logo.setPixmap(QIcon(str(brand)).pixmap(QSize(21,21),self.devicePixelRatioF()));top.addWidget(logo)
        word=label("Vetra");word.setStyleSheet("font-size:15px;font-weight:600;");top.addWidget(word)
        self.standard_clock=GlassTime("",self);self.standard_clock.setObjectName("clock");self.standard_clock.setAccessibleName("Hora");self.clock=self.standard_clock;self.date=Dayline("",self);self.date.setObjectName("date");self.date.setTextFormat(Qt.TextFormat.PlainText)
        self.date.setAccessibleName("Data · sessão bloqueada" if self.locked else "Data")
        if self.locked:
            self.month=depth.Month(self);self.month.hide()
            self.art_clock=depth.DepthClock(self);self.art_clock.hide()
            self.display_shortcut=QShortcut(QKeySequence("F7"),self)
            self.display_shortcut.activated.connect(lambda:self.set_depth_style(not self.depth_style))
        self.card=QFrame(self);self.card.setObjectName("seatIdentity")
        col=QVBoxLayout(self.card);col.setContentsMargins(0,0,0,0);col.setSpacing(0)
        self.header=QWidget();head=QVBoxLayout(self.header)
        head.setSpacing(5);head.setContentsMargins(0,0,0,0);self.stamp=Stamp(self.header)
        self.stamp.setFixedSize(62,62)
        self.identity=QWidget();names=QVBoxLayout(self.identity);names.setContentsMargins(0,0,0,0);names.setSpacing(2)
        self.title=label("","title");self.caption=label("","caption")
        for wid in (self.title,self.caption):
            wid.setAlignment(CENTER);names.addWidget(wid)
        head.addWidget(self.stamp,0,CENTER);head.addWidget(self.identity,0,CENTER)
        self.ink_layer=QGraphicsOpacityEffect(self.header);self.ink_layer.setOpacity(1.);self.header.setGraphicsEffect(self.ink_layer)
        col.addWidget(self.header,0,CENTER);col.addSpacing(7)
        self.field_label=label("","fieldLabel");self.field_label.setAlignment(CENTER);self.field_label.setWordWrap(True)
        col.addWidget(self.field_label)
        self.well=InputWell(self.card);self.well.setFixedHeight(36)
        row=QHBoxLayout(self.well);row.setContentsMargins(10,1,3,1);row.setSpacing(4)
        self.entry=QLineEdit();self.entry.setMaxLength(1024);self.entry.setAlignment(Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter);self.entry.setTextMargins(8,0,0,0)
        pal=self.entry.palette()
        for grp in (QPalette.ColorGroup.Active,QPalette.ColorGroup.Inactive,QPalette.ColorGroup.Disabled):
            pal.setColor(grp,QPalette.ColorRole.PlaceholderText,QColor("#bac6d3"))
        self.entry.setPalette(pal)
        self.field_label.setBuddy(self.entry);row.addWidget(self.entry,1)
        self.action=Action("Continuar");self.action.setFixedSize(30,30);row.addWidget(self.action)
        self.entry.installEventFilter(self);self.action.installEventFilter(self)
        col.addWidget(self.well)
        self.caps_hint=label("Caps Lock ativado","capsHint");self.caps_hint.setStyleSheet("color:#f7d8aa;font-size:13px;");self.caps_hint.setAlignment(CENTER);self.caps_hint.hide();col.addWidget(self.caps_hint)
        self.note=label("","note");self.note.setAlignment(CENTER);self.note.setWordWrap(True);self.note.hide();col.addWidget(self.note)
        self.back=QPushButton("Usar outra conta");self.back.setObjectName("back");self.back.setMinimumHeight(30)
        col.addSpacing(5);col.addWidget(self.back,0,CENTER);self.back.hide()
        self.motion_toggle=MotionButton(self);self.motion_toggle.toggled.connect(self.set_reduced)
        self.shortcut=QShortcut(QKeySequence("F8"),self);self.shortcut.activated.connect(self.motion_toggle.click)
        self.reduced=REDUCE.exists();self.motion_toggle.setChecked(self.reduced)
        self.motion=None;self.progress=1.;self.motion_kind="";self.initialized=False
        self.action.waiting=False;self.action.spin=0
        self.pulseTimer=QTimer(self);self.pulseTimer.setInterval(85);self.pulseTimer.timeout.connect(self.pulse_action)
        self.access_shortcut=QShortcut(QKeySequence("F9"),self);self.access_shortcut.activated.connect(self.toggle_contrast)
        self.solid=False;self.well.solid=False;self.bold_clock=False
        self.appearance_button=ClockOptions(self)
        self.entry.textEdited.connect(lambda _value:self.focus_material())
        self.material_strength=0.;self.material_animation=None
        self.motion_toggle.setAccessibleDescription("F8: reduzir movimento. F9: realçar contraste. Com a sessão bloqueada, F7 muda o relógio.")
        self.card.installEventFilter(self)
        self.setTabOrder(self.entry,self.action);self.setTabOrder(self.action,self.back);self.setTabOrder(self.back,self.motion_toggle)

    def set_bold_clock(self,enabled):
        self.bold_clock=bool(enabled);self.place_content();self.clock.update()
    def focus_material(self):
        self.set_material(1. if self.entry.text() else 0.)
    def _update_material(self):
        origin=self.well.mapTo(self,self.well.rect().topLeft())
        self.update(self.well.rect().translated(origin).adjusted(-2,-2,2,2))
    def set_material(self,end):
        if not hasattr(self,"material_strength"):return
        if self.material_animation is not None:
            if self.material_animation.endValue()==end:return
            self.material_animation.stop();self.material_animation.deleteLater();self.material_animation=None
        if self.material_strength==end:return
        if self.reduced or not self.isVisible():
            self.material_strength=end;self._update_material();return
        anim=QVariantAnimation(self);self.material_animation=anim;anim.setDuration(190)
        anim.setStartValue(self.material_strength);anim.setEndValue(end);anim.setEasingCurve(QEasingCurve.Type.OutCubic)
        def paint(v):self.material_strength=float(v);self._update_material()
        anim.valueChanged.connect(paint);anim.start()

    def toggle_contrast(self):
        self.solid=not self.solid;self.well.solid=self.solid;self.well.update()
        self.date.setStyleSheet("color:white;font-weight:650;" if self.solid else "")
        self.clock.setStyleSheet("color:white;" if self.solid else "")
        self.cache_key=None;self.update()
    def pulse_action(self):
        self.action.spin=(self.action.spin+30)%360;self.action.update()
    def sync_wait(self):
        if not hasattr(self,"pulseTimer"):return
        waiting=self.phase in ("starting","waiting","cancelling")
        self.action.waiting=waiting;self.action.update()
        if waiting and not self.reduced and self.isVisible():self.pulseTimer.start()
        else:self.pulseTimer.stop()
    def set_depth_style(self,enabled):
        """Opt-in depth clock (F7). Flipping a display mode never touches the conversation."""
        if not self.locked:return
        self.clock.hide()
        self.depth_style=bool(enabled)
        self.clock=self.art_clock if self.depth_style else self.standard_clock
        self.clock.setText(self.standard_clock.text() or self.art_clock.text())
        self.clock.show();self.month.setVisible(False);self.cache_key=None
        self.tick();self.place_content();self.update()

    def indicate_caps(self,value):
        self.caps_hint.setVisible(value is True and self.phase=="prompt" and self.entry.echoMode()==QLineEdit.EchoMode.Password)
        if self.initialized:self.place_content()

    def set_reduced(self,value):
        self.reduced=bool(value)
        if self.motion_toggle.isChecked()!=self.reduced:
            self.motion_toggle.blockSignals(True);self.motion_toggle.setChecked(self.reduced);self.motion_toggle.blockSignals(False)
        self.motion_toggle.setToolTip("Permitir movimento (F8)" if self.reduced else "Reduzir movimento (F8)")
        if hasattr(self,"motion") and self.motion is not None:self.motion.stop()
        if hasattr(self,"progress"):self.sample(1.)
        self.sync_wait()
        if self.reduced and getattr(self,"material_animation",None) is not None:
            self.material_strength=float(self.material_animation.endValue())
            self.material_animation.stop();self.update()

    def transition(self,kind):
        if self.motion is not None:self.motion.stop();self.motion.deleteLater();self.motion=None
        self.motion_kind=kind
        if self.reduced or not self.isVisible():self.sample(1.);return
        anim=QVariantAnimation(self);self.motion=anim
        anim.setStartValue(0.);anim.setEndValue(1.)
        anim.setDuration({"arrival":320,"prompt":210,"retry":250}.get(kind,165))
        anim.setEasingCurve(QEasingCurve.Type.OutCubic)
        anim.valueChanged.connect(self.sample);self.sample(0.);anim.start()

    def sample(self,t):
        self.progress=float(t);self.stamp.pulse=self.progress;self.stamp.update()
        self.ink_layer.setOpacity((.35+.65*self.progress) if self.motion_kind=="arrival" else (.76+.24*self.progress))
        self.well.attention=(1-self.progress);self.well.update()
        self.place_content()

    def visual_state(self,kind=""):
        # A name supplied to LightDM is not identity verification. No environment
        # home, profile, account list or old credentials are inspected.
        name=self.account if self.phase!="account" else ""
        if self.locked and not name:name=self.hint
        self.stamp.name=name
        self.caption.setVisible(not bool(name) and self.phase!="account")
        text=name or ("Sessão bloqueada" if self.locked else "Conta local")
        self.title.setToolTip(text)
        self.title.setText(self.title.fontMetrics().elidedText(text,Qt.TextElideMode.ElideRight,238))
        self.caption.setText(("Sessão bloqueada" if name else "Retomar sessão") if self.locked else "Iniciar sessão")
        ordinary=self.field_label.text() in ("Utilizador","Palavra-passe")
        self.field_label.setVisible(not ordinary and self.phase=="prompt")
        if ordinary:self.entry.setPlaceholderText("Nome de utilizador" if self.phase=="account" else self.field_label.text())
        if self.phase in ("starting","waiting","cancelling"):
            self.entry.setPlaceholderText("A cancelar…" if self.phase=="cancelling" else "A verificar…")
        elif self.phase=="retry":
            self.entry.setPlaceholderText("Tentar novamente")
        self.action.setAccessibleName(self.action.text());self.action.setToolTip(self.action.text())
        if hasattr(self,"caps_watcher"):
            self.caps_watcher.refresh()
            if self.phase!="prompt" or self.entry.echoMode()!=QLineEdit.EchoMode.Password:self.caps_hint.hide()
        end=1. if self.phase in ("retry","starting","waiting","cancelling") else .20 if self.phase=="prompt" else 0.
        self.set_material(end)
        self.sync_wait();self.well.denied=self.phase=="retry";self.stamp.update();self.well.update()
        self.place_content()
        if kind:self.transition(kind)

    def eventFilter(self,obj,event):
        if obj is getattr(self,"entry",None) and event.type()==QEvent.Type.KeyPress and event.key()==Qt.Key.Key_Escape and self.locked and self.phase=="prompt":
            self.entry.clear();self.set_material(0.);return True
        if hasattr(self,"card") and obj is self.card and event.type()==QEvent.Type.LayoutRequest:self.place_content()
        if hasattr(self,"well") and event.type() in (QEvent.Type.FocusIn,QEvent.Type.FocusOut):self.well.update()
        return super().eventFilter(obj,event)

    def resizeEvent(self,event):
        super().resizeEvent(event)
        if getattr(self,"initialized",False):self.place_content()

    def showEvent(self,event):
        super().showEvent(event)
        if getattr(self,"initialized",False):self.place_content();self.transition("arrival")

    def place_content(self):
        if not getattr(self,"initialized",False):return
        w,h=self.width(),self.height();compact=h<570
        inset=max(16,min(35,min(w,h)//20))
        self.mark.adjustSize();self.mark.move(inset,h-inset-self.mark.height())
        self.motion_toggle.move(w-inset-self.motion_toggle.width(),h-inset-self.motion_toggle.height()+8)
        f=native_font();df=native_font();df.setWeight(QFont.Weight.Medium)
        f.setWeight(QFont.Weight.Bold if self.bold_clock else QFont.Weight.Medium)
        hero=self.locked and not self.depth_style
        f.setPixelSize(max(40,min(round(h*(.192 if hero else .143)),round(w*.265),228 if hero else 166)))
        df.setPixelSize(max(15,min(28,round(h*.023))))
        self.clock.setFont(f);self.date.setFont(df)
        self.date.adjustSize()
        if self.clock is self.standard_clock:
            fm=QFontMetricsF(f);digit=max(fm.horizontalAdvance(x) for x in "0123456789")
            self.clock.resize(round(digit*4.4)+4,round(f.pixelSize()*.81)+6)
        else:self.clock.adjustSize()
        title_font=native_font();title_font.setPixelSize(16 if compact else 18)
        title_font.setWeight(QFont.Weight.Medium);self.title.setFont(title_font)
        width=max(195,min(282,w-52))
        self.title.setText(self.title.fontMetrics().elidedText(self.title.toolTip(),Qt.TextElideMode.ElideRight,width-(62 if self.locked else 10)))
        self.card.layout().activate()
        height=self.card.layout().heightForWidth(width)
        if height<0:height=self.card.layout().sizeHint().height()
        # Keep the field anchored when a secondary action, Caps warning or
        # rejection appears. Only a genuinely longer PAM question may reflow.
        extras=0
        for extra in (self.note,self.caps_hint,self.back):
            if not extra.isHidden():
                eh=extra.heightForWidth(width)
                extras+=eh if eh>=0 else extra.sizeHint().height()
        anchor_height=max(1,height-extras)
        if self.locked and self.depth_style:
            # Clock has its own stage. The active PAM input is always present;
            # there is no intervening click, swipe, animation or timer to dismiss.
            cw=round(min(w*.73,h*.94));ch=round(h*(.350 if compact else .370))
            if w/h>2.05:cw=round(h*.99)
            x=(w-cw)//2
            # Set the baseline against the native fold, leaving its upper lip
            # in front of the last figure, never through an entire numeral.
            lip=depth.fold_at(w,h,x+cw*.965)
            cy=round(lip+ch*.285-ch)
            cy=max(inset+self.date.height()+7,min(cy,round(h*.22)))
            arrive=round((1-self.progress)*-9) if self.motion_kind=="arrival" else 0
            self.clock.setGeometry(x,cy+arrive,cw,ch)
            self.date.move((w-self.date.width())//2,max(6,cy-self.date.height()-8+arrive))
            cal_w=149
            show_calendar=(w>=1100 and h>=650 and x>=cal_w+2*inset)
            self.month.setVisible(show_calendar)
            if show_calendar:self.month.setGeometry(inset,round(h*.22),cal_w,148)
            y=min(h-inset-32-height,round(h*(.76 if not compact else .70))-anchor_height//2)
            y=max(y,self.clock.y()+self.clock.height()+8)
        else:
            # Same spatial hierarchy on cold boot and unlock: date & time in
            # the open sky, then an identity and capsule nearer the foot.
            day_top=max(45 if compact else inset,round(h*(.135 if hero else .105)))
            # The type arrives in one short, damped settle. The live password
            # control stays focused, in the same place, for the entire entrance.
            rise=round((1-self.progress)*-min(12,h*.012)) if self.motion_kind=="arrival" and not self.reduced else 0
            self.date.move((w-self.date.width())//2,day_top+rise)
            self.clock.move((w-self.clock.width())//2,day_top+self.date.height()+round(f.pixelSize()*.045)+rise)
            y=max(self.clock.geometry().bottom()+8,min(h-inset-8-height,round(h*(.944 if compact else .949))-anchor_height))
        offset=(round(5*sin(self.progress*4*pi)*(1-self.progress)) if self.motion_kind=='retry' and not self.reduced else 0)
        self.card.setGeometry((w-width)//2+offset,y,width,height)
        if hasattr(self,"controls"):self.controls.position()
