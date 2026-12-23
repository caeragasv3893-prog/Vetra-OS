"""Music surface for the top-centre shell. One continuous silhouette (no pop-up window)."""
import math, os, stat, time
from pathlib import Path
from PyQt6.QtCore import Qt, QTimer, QSize, QRectF, QPointF, QVariantAnimation, QEasingCurve, QUrl
from PyQt6.QtGui import QColor, QPainter, QPainterPath, QPen, QRegion, QFont, QImageReader, QPixmap
from PyQt6.QtWidgets import QApplication,QWidget,QPushButton,QGraphicsOpacityEffect
from notch import Notch as Shape, EAR
from music_link import Link
from data import prefs

C=Qt.GlobalColor
AA=QPainter.RenderHint.Antialiasing
def pen(color,w):return QPen(QColor(color),w,Qt.PenStyle.SolidLine,Qt.PenCapStyle.RoundCap,Qt.PenJoinStyle.RoundJoin)
def rounded(p,r,c,radius):
    p.setPen(Qt.PenStyle.NoPen);p.setBrush(QColor(c));p.drawRoundedRect(r,radius,radius)
def music_note(p,r,color):
    p.save();p.translate(r.x(),r.y());p.scale(r.width()/24,r.height()/24);p.setPen(pen(color,1.8))
    path=QPainterPath(QPointF(8,16));path.lineTo(8,7);path.lineTo(18,4.7);path.lineTo(18,14.4);p.drawPath(path)
    p.setPen(Qt.PenStyle.NoPen);p.setBrush(QColor(color));p.drawEllipse(QRectF(3,14.6,6,4.6));p.drawEllipse(QRectF(13,12.8,6,4.6));p.restore()

def album(p,r,img):
    radius=r.width()*.22
    if img and not img.isNull():
        clip=QPainterPath();clip.addRoundedRect(r,radius,radius);p.save();p.setClipPath(clip);p.setRenderHint(QPainter.RenderHint.SmoothPixmapTransform)
        src=QRectF(img.rect());a=min(src.width(),src.height());src=QRectF((src.width()-a)/2,(src.height()-a)/2,a,a)
        p.drawPixmap(r,img,src);p.restore()
    else:
        rounded(p,r,"#28282d",radius);i=r.width()*.21;music_note(p,r.adjusted(i,i,-i,-i),"#b9b9c3")

def cover(url):
    # No HTTP, network shares, SVG/external references, FIFOs or oversized images.
    u=QUrl(url)
    if not u.isLocalFile() or u.host():return QPixmap()
    path=Path(u.toLocalFile())
    try:
        s=path.stat()
        if not stat.S_ISREG(s.st_mode) or not 1<=s.st_size<=5*1024*1024:return QPixmap()
        reader=QImageReader(str(path));wh=reader.size()
        if bytes(reader.format()).lower() not in (b"png",b"jpeg",b"jpg",b"webp") or min(wh.width(),wh.height())<1 or max(wh.width(),wh.height())>4096:return QPixmap()
        wh.scale(192,192,Qt.AspectRatioMode.KeepAspectRatio);reader.setScaledSize(wh);reader.setAutoTransform(True)
        return QPixmap.fromImage(reader.read())
    except (OSError,ValueError):return QPixmap()

def heights(t,active=True):
    """Playback activity, not a visualisation of sampled audio. Timeless pause pose."""
    if not active:return (0.25,.48,.66,.42,.55,.31,.20)
    weights=(.49,.79,.91,1,.83,.68,.44)
    return tuple(.16+w*(.18+.68*(.5+.5*math.sin(t*(3.25+j*.47)+j*1.14+.72*math.sin(t*1.72+j*.62)))**1.25) for j,w in enumerate(weights))

def bars(p,x,y,w,h,t,active,ink):
    gap=w*.052;bw=(w-6*gap)/7
    p.setPen(Qt.PenStyle.NoPen);p.setBrush(QColor(ink))
    for j,k in enumerate(heights(t,active)):
        bh=max(bw,h*k);p.drawRoundedRect(QRectF(x+j*(bw+gap),y+(h-bh)/2,bw,bh),bw/2,bw/2)

def text(p,box,label,size,bold,col):
    f=QFont(p.font());f.setPixelSize(size);f.setWeight(QFont.Weight.DemiBold if bold else QFont.Weight.Normal);p.setFont(f);p.setPen(QColor(col))
    s=p.fontMetrics().elidedText(label,Qt.TextElideMode.ElideRight,int(box.width()))
    p.drawText(box,Qt.AlignmentFlag.AlignVCenter|Qt.AlignmentFlag.AlignLeft,s)

class Transport(QPushButton):
    def __init__(self,parent,owner,kind):
        super().__init__(parent);self.owner=owner;self.kind=kind
        self.setCursor(Qt.CursorShape.PointingHandCursor);self.setFlat(True)
        self.setFocusPolicy(Qt.FocusPolicy.StrongFocus)
    def paintEvent(self,e):
        p=QPainter(self);p.setRenderHint(AA);w,h=self.width(),self.height()
        if self.underMouse() or self.hasFocus() or self.isDown():
            rounded(p,QRectF(2,2,w-4,h-4),"#303035" if not self.isDown() else "#3d3d44",min(14,h/2))
        if self.hasFocus():p.setBrush(Qt.BrushStyle.NoBrush);p.setPen(pen("#858591",1));p.drawRoundedRect(QRectF(2.5,2.5,w-5,h-5),12,12)
        ink="#fafafb" if self.isEnabled() else "#58585e";p.setPen(Qt.PenStyle.NoPen);p.setBrush(QColor(ink));cx=w/2;cy=h/2
        if self.kind=="play" and not self.owner.track:
            f=p.font();f.setPixelSize(13);f.setWeight(QFont.Weight.Medium);p.setFont(f);p.setPen(QColor("#e6e6e9"));p.drawText(self.rect(),Qt.AlignmentFlag.AlignCenter,"Abrir Multimédia");return
        if self.kind=="play" and self.owner.track.get("status")=="Playing":
            for dx in (-6,2):p.drawRoundedRect(QRectF(cx+dx,cy-7,4.4,14),1.25,1.25)
        else:
            p.translate(cx,cy);p.scale(-1 if self.kind=="prev" else 1,1)
            if self.kind!="play":p.drawRoundedRect(QRectF(5.1,-6,2.3,12),1.05,1.05)
            tri=QPainterPath();x=-6 if self.kind!="play" else -4.7;y=5.9 if self.kind!="play" else 7.4
            tri.moveTo(x,-y+1);tri.quadTo(x,-y-1,x+1.6,-y+.1);tri.lineTo(x+1.5*y,y*-.13);tri.quadTo(x+1.75*y,0,x+1.5*y,y*.13);tri.lineTo(x+1.6,y-.1);tri.quadTo(x,y+1,x,y-1);tri.closeSubpath();p.drawPath(tri)

class Face(QWidget):
    def __init__(self,parent,owner,header):
        super().__init__(parent);self.owner=owner;self.header=header
        self.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents,True)
    def paintEvent(self,e):
        o=self.owner;t=o.track;playing=t.get("status")=="Playing";w=self.width();h=self.height()
        p=QPainter(self);p.setRenderHint(AA);tm=time.monotonic()-o.epoch
        moving=playing and not getattr(QApplication.instance(),"still",False)
        if self.header:
            alpha=1-min(1.,o.progress*2.7);p.setOpacity(alpha)
            if not playing:
                rounded(p,QRectF(w/2-7.5,h/2-1.25,15,2.5),"#85858a",1.25);return
            ww=o.closed.width()-(35 if o.styleName=="notch" else 18);left=(w-ww)*.5
            size=min(17,h-6);album(p,QRectF(left+4,(h-size)/2,size,size),o.artwork)
            bars(p,left+ww-29,(h-12)/2,23,12,tm,moving,"#eeeeef");return
        if t:
            side=58 if w>=280 else 45
            album(p,QRectF(0,0,side,side),o.artwork)
            x=side+15;available=w-x
            text(p,QRectF(x,0,available,20),"A REPRODUZIR" if playing else "EM PAUSA",10,True,"#aaaab1")
            text(p,QRectF(x,18,available,28),t.get("title") or "Sem título",20 if w>=280 else 17,True,"#fafafa")
            if t.get("artist"):text(p,QRectF(x,45,available,18),t["artist"],13,False,"#b5b5bc")
            bars(p,0,h-27,30,17,tm,moving,"#d4d4d9")
        else:
            rounded(p,QRectF(0,5,45,45),"#242428",12);music_note(p,QRectF(9,14,27,27),"#dddde3")
            text(p,QRectF(59,4,w-59,25),"Nada a tocar",19,True,"#fafafa")
            text(p,QRectF(59,29,w-59,19),"A música aparece aqui.",13,False,"#b6b6bf")

class MusicNotch(Shape):
    def __init__(self,flags,obscured,launch,xdisplay=None):
        QWidget.__init__(self,None,flags&~Qt.WindowType.WindowDoesNotAcceptFocus)
        self.obscured=obscured;self.launch=launch;self._xdisplay=xdisplay;self.composited=False;self.hitShape=QRegion()
        self.setObjectName("vetraNotch");self.setAccessibleName("Música");self.setWindowTitle("Vetra · Música")
        self.setAttribute(Qt.WidgetAttribute.WA_ShowWithoutActivating);self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground)
        self.open=False;self.progress=0.;self.track={};self.artwork=QPixmap();self.epoch=time.monotonic();self.private=True
        self.head=Face(self,self,True);self.body=QWidget(self);self.face=Face(self.body,self,False)
        self.fade=QGraphicsOpacityEffect(self.body);self.body.setGraphicsEffect(self.fade);self.fade.setEnabled(False)
        self.play=Transport(self.body,self,"play");self.prev=Transport(self.body,self,"prev");self.next=Transport(self.body,self,"next")
        self.link=Link(self,"follow");self.link.message.connect(self.receive)
        for b,method in ((self.prev,"Previous"),(self.play,"PlayPause"),(self.next,"Next")):
            b.clicked.connect(lambda _,m=method:self.command(m))
        self.anim=QVariantAnimation(self);self.anim.setEasingCurve(QEasingCurve.Type.OutCubic);self.anim.valueChanged.connect(self.transition);self.anim.finished.connect(self.settled)
        self.close_later=QTimer(self,singleShot=True,interval=180);self.close_later.timeout.connect(self.checkLeave)
        self.motion=QTimer(self,interval=16);self.motion.setTimerType(Qt.TimerType.PreciseTimer);self.motion.timeout.connect(self.animateNotes)
        self.clock=QTimer(self,interval=1000);self.clock.timeout.connect(self.tick);self.clock.start()
        self.frame=QSize();self.preferences=(None,None,None);self.applyPreferences(prefs());self.tick()
        QApplication.instance().aboutToQuit.connect(self.link.stop)
    def fit(self,*_):
        g=QApplication.primaryScreen().geometry();wide,tiny,maximum={"compacto":(116,84,342),"normal":(150,100,388),"largo":(182,112,430)}[self.sizeName]
        w=min(maximum,max(200,g.width()-32));island=self.styleName=="ilha";margin=5 if island else 0
        self.closed=QSize(wide if g.width()>=800 else tiny,24 if island else 28);self.expanded=QSize(w,152)
        self.anim.stop();self.close_later.stop();self.open=False;self.body.hide()
        if hasattr(self,"openChanged"):self.openChanged(False)
        self.setFixedSize(w,self.expanded.height());self.move(g.x()+(g.width()-w)//2,g.y()+margin)
        self.body.setGeometry(32,23,w-64,110);self.face.setGeometry(self.body.rect());self.head.setGeometry(0,0,w,self.closed.height());self.frame=QSize();self.progress=0.;self.place(self.closed);self.layoutControls()
    def layoutControls(self):
        w=self.body.width();pop=bool(self.track)
        self.prev.setVisible(pop);self.next.setVisible(pop)
        self.prev.setEnabled(bool(self.track.get("prev")));self.next.setEnabled(bool(self.track.get("next")))
        for b,label in ((self.prev,"Faixa anterior"),(self.next,"Faixa seguinte"),(self.play,("Pausa" if self.track.get("status")=="Playing" else "Reproduzir") if pop else "Abrir Multimédia")):
            b.setAccessibleName(label);b.setToolTip(label);b.update()
        self.play.setEnabled(not pop or bool(self.track.get("play")))
        if pop:
            self.prev.setGeometry(w-125,73,38,34);self.play.setGeometry(w-83,72,41,36);self.next.setGeometry(w-40,73,38,34)
        else:self.play.setGeometry(49,62,132,34)
        self.face.setAccessibleName((self.track.get("title","")+" · "+self.track.get("artist","")).strip(" ·") if pop else "Nada a tocar");self.face.update();self.head.update()
    def receive(self,msg):
        if self.private or self.obscured():return
        track=msg.get("track",{})
        if track!=self.track:
            if track.get("art")!=self.track.get("art"):self.artwork=cover(track.get("art",""))
            self.track=track;self.layoutControls()
        self.motionState()
    def command(self,m):
        if self.private or self.obscured():return
        if not self.track and m=="PlayPause":self.expand(False);self.launch(["vetra","media"])
        elif self.track:self.link.write({"method":m,"owner":self.track["owner"]})
    def motionState(self):
        on=not self.private and self.isVisible() and self.track.get("status")=="Playing" and not getattr(QApplication.instance(),"still",False)
        if on and not self.motion.isActive():self.motion.start()
        elif not on and self.motion.isActive():self.motion.stop();self.head.update();self.face.update()
    def animateNotes(self):
        if not self.private and not self.obscured() and not getattr(QApplication.instance(),"still",False):
            if self.progress<.99:
                ww=self.closed.width()-(35 if self.styleName=="notch" else 18);self.head.update(round((self.head.width()+ww)*.5)-31,0,29,self.head.height())
            if self.progress>.1:self.face.update(0,self.face.height()-32,32,28)
        else:self.tick()
    def syncPrivacy(self,hidden):
        if hidden:
            self.private=True;self.close_later.stop();self.anim.stop();self.open=False;self.link.stop();self.motion.stop();self.track={};self.artwork=QPixmap()
            self.body.hide();self.hide();self.layoutControls();self.transition(0.)
            if hasattr(self,"openChanged"):self.openChanged(False)
        else:
            if self.private:self.private=False;self.link.start()
            if self.isHidden():self.show()
            self.motionState()
    def tick(self):
        self.syncPrivacy(bool(self.obscured()))
    def transition(self,t):
        self.progress=max(0.,min(1.,float(t)));t=self.progress
        self.place(QSize(round(self.closed.width()+(self.expanded.width()-self.closed.width())*t),round(self.closed.height()+(self.expanded.height()-self.closed.height())*t)))
        alpha=max(0.,min(1.,(t-.23)/.65));self.body.move(32,round(23+6*(1-alpha)));self.fade.setEnabled(0<t<1)
        if self.fade.isEnabled():self.fade.setOpacity(alpha)
        self.head.update()
    def expand(self,open_):
        if open_ and (self.private or self.obscured()):return
        if self.open==open_ and self.anim.state()==QVariantAnimation.State.Running:return
        self.open=open_;self.anim.stop()
        if hasattr(self,"openChanged"):self.openChanged(open_)
        if open_:self.close_later.stop();self.body.show();self.raise_()
        target=float(bool(open_))
        if getattr(QApplication.instance(),"still",False) or self.progress==target:self.transition(target);self.settled();return
        self.anim.setDuration(max(65,round((240 if open_ else 185)*abs(target-self.progress))))
        self.anim.blockSignals(True);self.anim.setStartValue(self.progress);self.anim.setEndValue(target);self.anim.blockSignals(False);self.anim.start()
    def checkLeave(self):
        from PyQt6.QtGui import QCursor
        if not self.hitShape.contains(self.mapFromGlobal(QCursor.pos())):self.expand(False)
