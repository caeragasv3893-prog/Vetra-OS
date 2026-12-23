"""Client-side Vetra window border, controls and resizing."""
import subprocess
from motion import tween
from surface_optics import window_curve as curve,light
from native_chrome import FRAME_RADIUS,TITLE_HEIGHT,sidebar_fill
from PyQt6.QtCore import Qt, QPointF, QRect, QRectF, QSize, QEvent, QTimer
from PyQt6.QtGui import QColor, QPalette, QPainter, QPen, QRegion, QPainterPath, QLinearGradient
from PyQt6.QtWidgets import QApplication,QMainWindow,QWidget,QHBoxLayout,QVBoxLayout,QLabel,QPushButton,QFrame,QAbstractButton,QSizePolicy
from art import icon

STYLE="""
QWidget { color:#202631; font:10pt 'Noto Sans'; }
QMainWindow { background:#f7f8fb; }
QFrame#outer { background:#f7f8fb; border:1px solid #aeb8c9; border-radius:22px; }
QWidget#caption { background:transparent; }
QPushButton { background:transparent; border:none; border-radius:7px; padding:8px 11px; }
QPushButton:hover { background:#e4e9f2; }
QPushButton:pressed { background:#d3dcef; }
QPushButton#primary { background:#3562d3; color:white; }
QPushButton#primary:hover { background:#234cae; }
QPushButton#close:hover { background:#ffc7c6; }
QLabel#title { font-size:15pt; font-weight:600; }
QLabel#muted { color:#58677c; }
QLineEdit,QComboBox,QTextEdit,QPlainTextEdit,QListWidget,QTableWidget {
    background:white; padding:7px; border:1px solid #d6dbe4; border-radius:8px;
    selection-background-color:#3765d6; selection-color:white; }
QLineEdit:focus,QPlainTextEdit:focus { border-color:#4b78e1; }
QHeaderView::section { border:none; padding:6px; background:#e8ecf3; }
QSlider::groove:horizontal { height:5px; background:#d6dce6; }
QSlider::sub-page:horizontal { background:#3466dd; }
QSlider::handle:horizontal { background:white; border:1px solid #aab4c4; width:17px; margin:-7px 0; border-radius:9px; }
"""

def rounded(w,r=19):
    path=QPainterPath()
    path.addRoundedRect(0.,0.,float(w.width()),float(w.height()),r,r)
    w.setMask(QRegion(path.toFillPolygon().toPolygon()))

def _mix(a,b,t):
    """Mix two actual palette colours; retain the selected high-contrast theme."""
    return QColor.fromRgbF(a.redF()+(b.redF()-a.redF())*t,
                           a.greenF()+(b.greenF()-a.greenF())*t,
                           a.blueF()+(b.blueF()-a.blueF())*t)

def _ink(widget):
    palette=widget.palette()
    bg=palette.color(QPalette.ColorRole.Window)
    # The window backing store is explicitly transparent; this must not be
    # interpreted as black/dark mode when calculating optical transmission.
    if bg.alpha()<128:bg=QApplication.palette().color(QPalette.ColorRole.Base)
    return bg,palette.color(QPalette.ColorRole.WindowText)

class CaptionTitle(QLabel):
    # A document name can be thousands of characters; never push the controls away.
    def __init__(self,text):
        super().__init__(text)
        self.setTextFormat(Qt.TextFormat.PlainText)
        self.setSizePolicy(QSizePolicy.Policy.Preferred,QSizePolicy.Policy.Fixed)
        self.setMinimumWidth(0)
        self.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents)

    def minimumSizeHint(self):
        return QSize(0,super().minimumSizeHint().height())

    def sizeHint(self):
        hint=super().sizeHint()
        hint.setWidth(min(270,hint.width()))
        return hint

    def paintEvent(self,e):
        p=QPainter(self)
        p.setFont(self.font())
        bg,fg=_ink(self)
        p.setPen(_mix(bg,fg,.74+.26*self.parentWidget().activity))
        fm=self.fontMetrics()
        text=fm.elidedText(self.text(),Qt.TextElideMode.ElideRight,self.width())
        p.drawText(self.rect(),Qt.AlignmentFlag.AlignLeft|Qt.AlignmentFlag.AlignVCenter,text)

class CaptionAction(QAbstractButton):
    """Three small, live vectors; buttons keep normal Qt click/accessibility events."""
    def __init__(self,role,tip,handler,rail):
        super().__init__(rail)
        self.role=role
        self.rail=rail
        self.heat=0.
        self.setObjectName("window-"+role)
        self.setAccessibleName(tip)
        self.setToolTip(tip)
        self.setFixedSize(21,32)
        self.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        self.clicked.connect(handler)

    def heatTo(self,end):
        start=self.heat
        def step(t):
            self.heat=start+(end-start)*t
            self.update()
        tween(self,"_hover",100,step)

    def enterEvent(self,e):
        self.heatTo(1.)
        super().enterEvent(e)

    def leaveEvent(self,e):
        self.heatTo(0.)
        super().leaveEvent(e)

    def paintEvent(self,e):
        p=QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        bg,fg=_ink(self)
        heat=max(self.heat,1. if self.isDown() else 0.)
        active=self.rail.caption.activity
        color=QColor({"close":"#ff605c","min":"#ffbd44","max":"#31c952"}[self.role])
        contrast=bg.name()=="#000000" and fg.name()=="#ffffff"
        visible=max(active,heat,float(self.rail.underMouse()))
        fill=_mix(_mix(bg,fg,.26),color,visible)
        if self.isDown():fill=fill.darker(121)
        p.translate(self.width()/2,self.height()/2)
        p.setPen(QPen(_mix(fill,bg,.17),.7))
        highlight=QLinearGradient(0,-6,0,6);highlight.setColorAt(0,_mix(fill,QColor("white"),.19));highlight.setColorAt(.36,fill);highlight.setColorAt(1,_mix(fill,QColor("black"),.055))
        p.setBrush(highlight)
        radius=6.0+heat*.18
        p.drawEllipse(QPointF(),radius,radius)
        if not (contrast or self.rail.underMouse() or heat>.01):return
        p.scale(.77,.77)
        pen=QPen(QColor("#30201a") if fill.lightness()>115 else fg,1.55)
        pen.setCapStyle(Qt.PenCapStyle.RoundCap)
        pen.setJoinStyle(Qt.PenJoinStyle.RoundJoin)
        p.setPen(pen)
        p.setBrush(Qt.BrushStyle.NoBrush)
        if self.role=="min":
            p.drawLine(QPointF(-4.3,1.5),QPointF(4.3,1.5))
        elif self.role=="max":
            # Opposed, softly joined corners: expand toward the edges,
            # contract toward the middle. Paths are painted at the device DPR.
            path=QPainterPath()
            corners=(((4.8,-1.),(1.,-1.),(1.,-4.8)),
                     ((-4.8,1.),(-1.,1.),(-1.,4.8))) if self.window().isMaximized() else (
                     ((.2,-4.5),(4.5,-4.5),(4.5,-.2)),
                     ((-.2,4.5),(-4.5,4.5),(-4.5,.2)))
            for first,elbow,last in corners:
                path.moveTo(*first)
                path.lineTo(*elbow)
                path.lineTo(*last)
            p.drawPath(path)
        else:
            p.drawLine(QPointF(-3.7,-3.7),QPointF(3.7,3.7))
            p.drawLine(QPointF(-3.7,3.7),QPointF(3.7,-3.7))

class CaptionRail(QWidget):
    def __init__(self,caption):
        super().__init__(caption)
        self.caption=caption
        row=QHBoxLayout(self)
        row.setContentsMargins(2,2,2,2)
        row.setSpacing(0)
        for role,tip,fn in [("close","Fechar",caption.owner.close),
                            ("min","Minimizar",caption.owner.showMinimized),
                            ("max","Maximizar",caption.toggle)]:
            b=CaptionAction(role,tip,fn,self)
            if role=="max": self.maxButton=b
            row.addWidget(b)
        self.setFixedSize(self.layout().sizeHint())

    def sync(self):
        word="Restaurar" if self.caption.owner.isMaximized() else "Maximizar"
        self.maxButton.setAccessibleName(word)
        self.maxButton.setToolTip(word)
        self.maxButton.update()

    def enterEvent(self,e):
        super().enterEvent(e)
        for button in self.findChildren(CaptionAction):button.update()

    def leaveEvent(self,e):
        super().leaveEvent(e)
        for button in self.findChildren(CaptionAction):button.update()


class Caption(QWidget):
    def __init__(self,owner,title,name):
        super().__init__()
        self.owner=owner
        self.drag=None
        self.origin=None
        self.moved=False
        self.activity=0.
        self.setObjectName("caption")
        self.setFixedHeight(TITLE_HEIGHT)
        row=QHBoxLayout(self)
        # Files inserts navigation after the title, regardless of caption controls.
        row.setContentsMargins(9,0,8,0)
        row.setSpacing(2)
        self.rail=CaptionRail(self)
        row.addWidget(self.rail)
        self.sideGap=QWidget();self.sideGap.setFixedWidth(11)
        self.sideGap.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents)
        row.addWidget(self.sideGap)
        self.title=CaptionTitle(title)
        row.addWidget(self.title)
        self.title.setStyleSheet("font-weight:600;padding:0;")
        row.addStretch()

    def focusTransition(self):
        begin=self.activity
        end=float(self.owner.isActiveWindow())
        if begin==end: return
        def step(t):
            self.activity=begin+(end-begin)*t
            self.rail.update()
            self.title.update()
            for b in self.rail.findChildren(CaptionAction): b.update()
        tween(self,"_activity",140,step)

    def toggle(self):
        if self.owner.isMaximized(): self.owner.showNormal()
        else: self.owner.showMaximized()

    def mousePressEvent(self,e):
        if e.button()==Qt.MouseButton.LeftButton:
            self.origin=e.globalPosition().toPoint()
            self.drag=self.origin-self.owner.pos()
            self.moved=False

    def mouseMoveEvent(self,e):
        if self.drag is None: return
        if not self.moved:
            self.moved=(e.globalPosition().toPoint()-self.origin).manhattanLength()>=QApplication.startDragDistance()
            if not self.moved: return
        pos=e.globalPosition().toPoint()-self.drag
        geom=QApplication.primaryScreen().geometry()
        self.owner.move(max(70-self.owner.width(),min(geom.width()-70,pos.x())),
                        max(0,min(geom.height()-96,pos.y())))

    def mouseDoubleClickEvent(self,e):
        if e.button()==Qt.MouseButton.LeftButton:
            self.drag=None
            self.toggle()

    def mouseReleaseEvent(self,e):
        if self.drag is not None and self.moved:
            pos=e.globalPosition().toPoint()
            width=QApplication.primaryScreen().geometry().width()
            key="Left" if pos.x()<6 else "Right" if pos.x()>=width-6 else "Up" if pos.y()<5 else None
            if key: subprocess.Popen(["xdotool","key","super+"+key])
        self.drag=None

class Window(QMainWindow):
    def __init__(self,title,name,width=820,height=545):
        super().__init__(None,Qt.WindowType.FramelessWindowHint|Qt.WindowType.Window)
        # Request an ARGB backing store before the native window is created.
        # XShape provides the exterior hit/visual boundary even without compositing.
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground)
        self.setAttribute(Qt.WidgetAttribute.WA_NoSystemBackground)
        self.setAttribute(Qt.WidgetAttribute.WA_OpaquePaintEvent,False)
        self.setObjectName("vetraNativeWindow")
        self.setProperty("vetraContrast",QApplication.palette().color(QPalette.ColorRole.Window).name()=="#000000")
        self.setProperty("vetraAppShadow",True)
        self.setStyleSheet("QMainWindow#vetraNativeWindow{background:transparent;}")
        self.setWindowTitle(title)
        self.setWindowIcon(icon(name,True))
        self.on_close=None
        self.setMouseTracking(True)
        self.sizing=None
        self._sidebar=0
        self._cm=True;self._cmDisplay=None;self._cmAtom=None
        if QApplication.platformName()=="xcb":
            self._cm=False
            try:
                from Xlib import display
                self._cmDisplay=display.Display();self._cmAtom=self._cmDisplay.intern_atom("_NET_WM_CM_S"+str(self._cmDisplay.get_default_screen()))
                self._cm=bool(self._cmDisplay.get_selection_owner(self._cmAtom))
            except Exception:self._cmDisplay=None
        self._cmTimer=QTimer(self,interval=1250)
        if self._cmDisplay:
            self._cmTimer.timeout.connect(self.checkCompositor);self._cmTimer.start()
            handle=self._cmDisplay
            self.destroyed.connect(lambda:handle.close())

        self._nativeSurface=None
        self._tagEligible=name in ("files","settings","notes","calc","writer","tables","slides","archive","photos","pdf","monitor","music","video","media","updates","calendar","store")
        self._curveKey=None;self._outline=None
        self.container=QWidget()
        self.container.setObjectName("container")
        self.column=QVBoxLayout(self.container)
        self.column.setSpacing(0)
        self.column.setContentsMargins(0,0,0,0)
        self.caption=Caption(self,title,name)
        self.column.addWidget(self.caption)
        self.setCentralWidget(self.container)
        self.container.setAttribute(Qt.WidgetAttribute.WA_StyledBackground,False)
        self.setContentsMargins(2,2,2,2)
        self.container.installEventFilter(self)
        screen=QApplication.primaryScreen().geometry()
        self.resize(min(width,screen.width()-48),min(height,screen.height()-154))
        self.setMinimumSize(min(380,width),min(260,height))
        # Defer the preview service until the actual first-party window is shown.
        from dock_preview import serve_window
        serve_window(self)

    def changeEvent(self,e):
        super().changeEvent(e)
        if not hasattr(self,"caption"): return
        if e.type()==QEvent.Type.ActivationChange:
            self.caption.focusTransition()
            self.update()
        elif e.type()==QEvent.Type.WindowStateChange:
            self.caption.rail.sync()
            self.updateFrameMask()

    def setSidebarExtent(self,width):
        """Continue a sidebar underneath the caption, but never move a resize edge."""
        width=max(0,int(width))
        if self._sidebar==width:return
        self._sidebar=width
        self.caption.sideGap.setFixedWidth(max(7,width-self.caption.rail.width()-8) if width else 11)
        self.update()

    def showEvent(self,event):
        super().showEvent(event)
        if self._tagEligible and self._nativeSurface is None:
            try:from glass_client import attach_surface
            except ImportError:return  # feature absent: stay completely opaque
            self._nativeSurface=attach_surface(self,lambda *_:self.update())

    def nativeGlass(self):
        return bool(self._cm and self._nativeSurface and self._nativeSurface.active and
                    not getattr(QApplication.instance(),"solidNativeControls",False))

    def outline(self):
        key=(self.width(),self.height(),self.isMaximized() or self.isFullScreen())
        if self._curveKey!=key:
            self._curveKey=key;self._outline=curve(QRectF(self.rect()),0 if key[2] else FRAME_RADIUS)
        return self._outline

    def paintEvent(self,e):
        # Never let QMainWindow's stylesheet pre-fill the rectangular backing store.
        p=QPainter(self);p.setRenderHint(QPainter.RenderHint.Antialiasing)
        p.setCompositionMode(QPainter.CompositionMode.CompositionMode_Source)
        p.fillRect(self.rect(),Qt.GlobalColor.transparent)
        p.setCompositionMode(QPainter.CompositionMode.CompositionMode_SourceOver)
        pal=QApplication.palette();base=pal.color(QPalette.ColorRole.Base);bg,fg=_ink(self)
        box=QRectF(self.rect());flat=self.isFullScreen() or self.isMaximized()
        radius=0 if flat else FRAME_RADIUS;outer=self.outline();live=self.nativeGlass()
        side=self._sidebar+self.contentsMargins().left() if self._sidebar else 0
        top=self.caption.geometry().bottom()+self.contentsMargins().top()+1
        pw=1./max(1.,self.devicePixelRatioF())
        # Draw on the rounded path, not over a rectangular uniform underlay.
        sidetone=sidebar_fill(pal);paper=QColor(base)
        if live:
            # One ARGB surface. Picom blurs only marked windows. Document
            # contents are subsequently restored to opacity 1; text stays crisp.
            sidetone.setAlpha(150 if base.lightness()>=128 else 170)
            paper.setAlpha(138 if base.lightness()>=128 else 160)
        # Optional compositor: only the native Imagens caption, never passwords, content or all apps.
        sub=self._nativeSurface
        if sub and getattr(sub.hub,"optics_v6",False) and self._tagEligible and QApplication.applicationName()=="vetra-photos":
            from optics_v6 import caption
            if caption(self):
                paper.setAlpha(23 if base.lightness()>=128 else 37)

        backing=QLinearGradient(0,0,max(1.,box.width()),0)
        if side and box.width()>1:
            stop=max(.00001,min(.9999,side/box.width()))
            backing.setColorAt(0,sidetone);backing.setColorAt(stop-.000001,sidetone)
            backing.setColorAt(stop,paper);backing.setColorAt(1,paper)
        else:backing.setColorAt(0,paper);backing.setColorAt(1,paper)
        if not flat and not self._cm:
            # ARGB without a compositor is displayed premultiplied on black.
            # Fill the pixels XShape keeps *opaquely*. Exterior pixels continue
            # to expose whatever application is behind, without reading it.
            p.save();p.setClipRegion(self.mask(),Qt.ClipOperation.IntersectClip);p.fillRect(box,backing);p.restore()
        p.fillPath(outer,backing);p.save()
        # Leave the antialiased edge free of overlapping opaque child paints.
        d=1.5*pw if not flat else 0;inner=curve(box.adjusted(d,d,-d,-d),max(0,radius-d))
        p.setClipPath(inner,Qt.ClipOperation.IntersectClip)
        # The document pane stays opaque in every mode. No second decorative
        # card: it follows the actual window's outside and inside perimeter.
        p.fillRect(QRectF(side,top,box.width()-side,box.height()-top),base)
        high=pal.color(QPalette.ColorRole.Window).name()=="#000000"
        # The rail is already separated by its material. Do not daub a second
        # vertical rule over that boundary, or draw an outline around the page.
        if high:
            if side:p.fillRect(QRectF(side-pw,0,pw,box.height()),fg)
            else:p.fillRect(QRectF(0,top-pw,box.width(),pw),fg)
        p.restore()
        if not flat and (high or not self._cm):
            # With a compositor the silhouette and its contact shadow suffice.
            # The shaped/no-compositor fallback gets one edge, never two.
            half=pw/2;frame=curve(box.adjusted(half,half,-half,-half),radius-half)
            p.strokePath(frame,QPen(fg if high else light(fg,27),pw))

    def eventFilter(self,obj,event):
        if obj is getattr(self,"container",None) and event.type()==QEvent.Type.Resize:
            self.updateFrameMask()
        return super().eventFilter(obj,event)

    def checkCompositor(self):
        try:present=bool(self._cmDisplay.get_selection_owner(self._cmAtom))
        except Exception:present=False
        if self._cm!=present:
            self._cm=present;self.updateFrameMask();self.update()

    def updateFrameMask(self):
        if not hasattr(self,"container"):return
        if self.isMaximized() or self.isFullScreen():
            self.clearMask();self.container.clearMask()
        else:
            box=QRectF(self.rect())
            shape=self.outline()
            # One additional pixel of coverage lets the 8-bit AA edge survive a
            # compositor; X servers without one still exclude rectangular corners.
            from PyQt6.QtGui import QPainterPathStroker
            stroke=QPainterPathStroker();stroke.setWidth(1.)
            maskPath=shape.united(stroke.createStroke(shape)) if self._cm else shape
            self.setMask(QRegion(maskPath.toFillPolygon().toPolygon()))
            geo=self.container.geometry();skin=curve(box.adjusted(2,2,-2,-2),FRAME_RADIUS-2)
            self.container.setMask(QRegion(skin.translated(-geo.x(),-geo.y()).toFillPolygon().toPolygon()))

    def content(self,widget):
        self.column.addWidget(widget,1)

    def resizeEvent(self,e):
        super().resizeEvent(e)
        self.updateFrameMask()

    def closeEvent(self,e):
        if self.on_close and not self.on_close():
            e.ignore()
        else:
            super().closeEvent(e)

    def edges(self,p):
        if self.isMaximized() or self.isFullScreen(): return 0,0
        x=-1 if p.x()<6 else (1 if p.x()>=self.width()-6 else 0)
        y=-1 if p.y()<6 else (1 if p.y()>=self.height()-6 else 0)
        return x,y

    def mousePressEvent(self,e):
        x,y=self.edges(e.position())
        if (x or y) and e.button()==Qt.MouseButton.LeftButton:
            self.sizing=(x,y,e.globalPosition().toPoint(),self.geometry())

    def mouseMoveEvent(self,e):
        if not self.sizing:
            x,y=self.edges(e.position())
            shape=Qt.CursorShape
            self.setCursor(shape.SizeFDiagCursor if x*y>0 else shape.SizeBDiagCursor if x*y<0 else
                           shape.SizeHorCursor if x else shape.SizeVerCursor if y else shape.ArrowCursor)
            return
        x,y,origin,geo=self.sizing
        delta=e.globalPosition().toPoint()-origin
        rect=QRect(geo)
        if x<0: rect.setLeft(min(geo.right()-self.minimumWidth()+1,geo.left()+delta.x()))
        if x>0: rect.setWidth(max(self.minimumWidth(),geo.width()+delta.x()))
        if y<0: rect.setTop(max(0,min(geo.bottom()-self.minimumHeight()+1,geo.top()+delta.y())))
        if y>0: rect.setHeight(max(self.minimumHeight(),geo.height()+delta.y()))
        self.setGeometry(rect)

    def mouseReleaseEvent(self,e):
        self.sizing=None
