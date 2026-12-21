"""Presentation of the native Vetra sign-in seat. No user data or auth routines."""
from pathlib import Path
from PyQt6.QtCore import Qt, QEvent, QSize, QSizeF, QRectF, QPointF, QVariantAnimation, QEasingCurve
from PyQt6.QtGui import (QColor, QFont, QFontDatabase, QIcon, QImageReader, QPalette, QPainter, QPen,
    QPainterPath, QLinearGradient, QRadialGradient, QPixmap, QKeySequence, QShortcut)
from PyQt6.QtWidgets import (QFrame,QHBoxLayout,QLabel,QLineEdit,QPushButton,QVBoxLayout,QWidget,QGraphicsOpacityEffect)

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
        for s,c in ((0,"#c9d4db"),(.26,"#82909e"),(.62,"#47505e"),(1,"#303a4a")):g.setColorAt(s,QColor(c))
        p.setBrush(g);p.drawEllipse(r)
        clip=QPainterPath();clip.addEllipse(r);p.setClipPath(clip)
        # One folded arc from Seda, rather than a family of colored avatar tiles.
        wave=QPainterPath(QPointF(x-d*.16,y+d*.80))
        wave.cubicTo(x+d*.31,y+d*1.03,x+d*.53,y+d*.32,x+d*1.15,y+d*.13)
        wave.lineTo(x+d*1.15,y+d*1.1);wave.lineTo(x-d*.16,y+d*1.1);wave.closeSubpath()
        p.fillPath(wave,QColor(11,19,32,115))
        p.setClipping(False);p.setBrush(Qt.BrushStyle.NoBrush);p.setPen(ink("#b9c3cf",.9));p.drawEllipse(r.adjusted(.5,.5,-.5,-.5))
        p.setOpacity(.72+.28*self.pulse)
        f=native_font();f.setPixelSize(round(d*.43));f.setWeight(QFont.Weight.Medium)
        p.setFont(f);p.setPen(QColor("#f8fbff"))
        if self.name:
            chars=[t[:1] for t in self.name.replace("-"," ").replace("_"," ").replace("."," ").split() if t][:2]
            p.drawText(r,CENTER,"".join(chars).upper()[:2])
        else:
            p.setPen(ink("#f7fcff",max(1.7,d*.032)));p.setBrush(Qt.BrushStyle.NoBrush)
            p.drawEllipse(QRectF(x+.399*d,y+.275*d,.202*d,.212*d))
            arc=QPainterPath(QPointF(x+.291*d,y+.680*d))
            arc.cubicTo(x+.317*d,y+.505*d,x+.686*d,y+.505*d,x+.711*d,y+.680*d)
            p.drawPath(arc)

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
        fill=QLinearGradient(0,0,0,self.height());fill.setColorAt(0,QColor(35,42,50,226));fill.setColorAt(.45,QColor(20,25,32,231));fill.setColorAt(1,QColor(12,17,23,237))
        p.setBrush(fill);p.drawRoundedRect(frame,frame.height()/2,frame.height()/2)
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
        r=QImageReader(str(DATA/"Seda.jpg"));self.photo=QPixmap.fromImage(r.read())
        self.cached=None;self.cache_key=None
    def artbox(self):return self.rect()
    def paintEvent(self,event):
        p=QPainter(self)
        w,h=self.width(),self.height();dpr=self.devicePixelRatioF()
        key=(w,h,round(dpr,3),getattr(self,"locked",False))
        if self.cache_key!=key:
            target=QPixmap(max(1,round(w*dpr)),max(1,round(h*dpr)));target.setDevicePixelRatio(dpr)
            target.fill(QColor("#111820"));q=QPainter(target)
            q.setRenderHint(QPainter.RenderHint.SmoothPixmapTransform)
            area=QRectF(0,0,w,h)
            if not self.photo.isNull():
                size=QSizeF(self.photo.size());size.scale(area.size(),Qt.AspectRatioMode.KeepAspectRatioByExpanding)
                dest=QRectF(0,0,size.width(),size.height());dest.moveCenter(area.center())
                q.drawPixmap(dest,self.photo,QRectF(self.photo.rect()))
            # Keep the actual desktop wallpaper unbroken; a local photographic
            # vignette provides contrast without ever sampling the user's desktop.
            g=QLinearGradient(0,0,0,h)
            for s,a in ((0,56),(.40,16),(.72,35),(1,104)):g.setColorAt(s,QColor(9,12,17,a))
            q.fillRect(area,g)
            cx,cy=w*.50,h*((.51 if h<570 else .65) if key[-1] else .48)
            shade=QRadialGradient(cx,cy,max(260,min(500,w*.46)))
            shade.setColorAt(0,QColor(10,14,20,199 if key[-1] else 142));shade.setColorAt(.56,QColor(10,14,20,133 if key[-1] else 90));shade.setColorAt(1,QColor(13,17,24,0))
            q.fillRect(area,shade)
            if not key[-1]:
                # Feedback may sit over Seda's silver fold. A bounded lens
                # supports those few lines, not a banner or opaque form panel.
                q.save();q.translate(w*.5,h*(.612 if h<570 else .580));q.scale(1,.54)
                rr=max(210,min(370,w*.37));lens=QRadialGradient(0,0,rr)
                lens.setColorAt(0,QColor(6,11,18,173));lens.setColorAt(.55,QColor(6,11,18,114));lens.setColorAt(1,QColor(6,11,18,0))
                q.fillRect(QRectF(-rr,-rr,rr*2,rr*2),lens);q.restore()
            q.end();self.cached=target;self.cache_key=key
        p.drawPixmap(0,0,self.cached)

class SeatView(Backdrop):
    def build(self,brand):
        self.setStyleSheet("""
            QLabel { color:#f8fafc;background:transparent; }
            QLabel#date { color:#e4e9f0;font-weight:450; }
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
        self.clock=depth.DepthClock(self) if self.locked else label("","clock");self.clock.setParent(self);self.date=label("","date");self.date.setParent(self)
        if self.locked:self.month=depth.Month(self)
        self.card=QFrame(self);self.card.setObjectName("seatIdentity")
        col=QVBoxLayout(self.card);col.setContentsMargins(0,0,0,0);col.setSpacing(0)
        self.header=QWidget();head=(QHBoxLayout(self.header) if self.locked else QVBoxLayout(self.header))
        head.setSpacing(10 if self.locked else 8);head.setContentsMargins(0,0,0,0);self.stamp=Stamp(self.header)
        self.stamp.setFixedSize(45 if self.locked else 82,45 if self.locked else 82)
        self.identity=QWidget();names=QVBoxLayout(self.identity);names.setContentsMargins(0,0,0,0);names.setSpacing(2)
        self.title=label("","title");self.caption=label("","caption")
        for wid in (self.title,self.caption):
            wid.setAlignment(Qt.AlignmentFlag.AlignLeft|Qt.AlignmentFlag.AlignVCenter if self.locked else CENTER);names.addWidget(wid)
        head.addWidget(self.stamp,0,CENTER);head.addWidget(self.identity,0,CENTER)
        self.ink_layer=QGraphicsOpacityEffect(self.header);self.ink_layer.setOpacity(1.);self.header.setGraphicsEffect(self.ink_layer)
        col.addWidget(self.header,0,CENTER);col.addSpacing(15)
        self.field_label=label("","fieldLabel");self.field_label.setAlignment(CENTER);self.field_label.setWordWrap(True)
        col.addWidget(self.field_label)
        self.well=InputWell(self.card);self.well.setFixedHeight(46)
        row=QHBoxLayout(self.well);row.setContentsMargins(17,2,5,2);row.setSpacing(4)
        self.entry=QLineEdit();self.entry.setMaxLength(1024)
        pal=self.entry.palette()
        for grp in (QPalette.ColorGroup.Active,QPalette.ColorGroup.Inactive,QPalette.ColorGroup.Disabled):
            pal.setColor(grp,QPalette.ColorRole.PlaceholderText,QColor("#bac6d3"))
        self.entry.setPalette(pal)
        self.field_label.setBuddy(self.entry);row.addWidget(self.entry,1)
        self.action=Action("Continuar");self.action.setFixedSize(38,38);row.addWidget(self.action)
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
        self.card.installEventFilter(self)
        self.setTabOrder(self.entry,self.action);self.setTabOrder(self.action,self.back);self.setTabOrder(self.back,self.motion_toggle)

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
        text=name or ("Sessão bloqueada" if self.locked else "Conta local")
        self.title.setToolTip(text)
        self.title.setText(self.title.fontMetrics().elidedText(text,Qt.TextElideMode.ElideRight,238))
        self.caption.setText(("Sessão bloqueada" if name else "Retomar sessão") if self.locked else "Iniciar sessão")
        ordinary=self.field_label.text() in ("Utilizador","Palavra-passe")
        self.field_label.setVisible(not ordinary and self.phase=="prompt")
        if ordinary:self.entry.setPlaceholderText("Nome de utilizador" if self.phase=="account" else self.field_label.text())
        if self.phase=="retry":
            self.entry.setPlaceholderText("Tentar novamente")
        self.action.setAccessibleName(self.action.text());self.action.setToolTip(self.action.text())
        if hasattr(self,"caps_watcher"):
            self.caps_watcher.refresh()
            if self.phase!="prompt" or self.entry.echoMode()!=QLineEdit.EchoMode.Password:self.caps_hint.hide()
        self.well.denied=self.phase=="retry";self.stamp.update();self.well.update()
        self.place_content()
        if kind:self.transition(kind)

    def eventFilter(self,obj,event):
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
        f.setWeight(QFont.Weight.Light if self.locked else QFont.Weight.Medium)
        f.setPixelSize(max(46,min(124,round(h*.142))) if self.locked else 17)
        df.setPixelSize((16 if compact else 19) if self.locked else 13)
        self.clock.setFont(f);self.date.setFont(df);self.clock.adjustSize();self.date.adjustSize()
        title_font=native_font();title_font.setPixelSize((21 if compact else 23) if self.locked else (27 if compact else 32))
        title_font.setWeight(QFont.Weight.Medium);self.title.setFont(title_font)
        width=max(195,min(305 if self.locked else 322,w-52))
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
        if self.locked:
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
            self.clock.move(w-inset-self.clock.width(),inset)
            self.date.move(w-inset-self.date.width(),self.clock.y()+self.clock.height()+1)
            y=max(inset+33,min(h-inset-32-height,round(h*.49)-anchor_height//2))
        self.card.setGeometry((w-width)//2,y,width,height)
        if hasattr(self,"controls"):self.controls.position()
