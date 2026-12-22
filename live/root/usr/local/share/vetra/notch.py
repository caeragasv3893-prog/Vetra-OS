"""Focus and tasks on a stationary X11 surface with an animated input shape."""
import os
import math
import tempfile
import time
from pathlib import Path
from PyQt6.QtCore import QSize, Qt, QTimer, QEasingCurve, QVariantAnimation
from PyQt6.QtGui import QCursor, QPainter, QPainterPath, QRegion, QTransform
from PyQt6.QtWidgets import QApplication, QHBoxLayout, QLabel, QPushButton, QVBoxLayout, QWidget

TASKS=Path.home()/"Documentos"/"Tarefas.txt"
EAR,FOCUS=12,25*60
HEADER=34

def read_tasks():
    try: return [l.strip() for l in TASKS.read_text("utf-8").splitlines() if l.strip()]
    except (OSError,UnicodeError): return []

def complete(task):
    """Remove one matching line and never clobber an unrelated Tarefas.tmp."""
    lines=TASKS.read_text("utf-8").splitlines(keepends=True)
    for i,line in enumerate(lines):
        if line.strip()!=task: continue
        del lines[i]
        with tempfile.NamedTemporaryFile("w",encoding="utf-8",dir=TASKS.parent,delete=False) as tmp:
            tmp.write("".join(lines))
        try: os.replace(tmp.name,TASKS)
        finally: Path(tmp.name).unlink(missing_ok=True)
        return True
    return False

from PyQt6.QtCore import QRectF, QDate
from PyQt6.QtGui import QPen, QColor, QFont
from PyQt6.QtWidgets import QLineEdit, QFrame, QGraphicsOpacityEffect
from art import cached_icon
from data import STATE, read_json, prefs


def entries(date, days=1):
    agenda=read_json(STATE/"agenda.json",{})
    if not isinstance(agenda,dict):return []
    result=[]
    for offset in range(days):
        day=date.addDays(offset)
        events=agenda.get(day.toString("yyyy-MM-dd"))
        if isinstance(events,list):
            result.extend((day,s) for s in events if isinstance(s,str) and s.strip())
    return result


def add_task(text):
    text=" ".join(text.splitlines()).strip()
    if not text:return False
    TASKS.parent.mkdir(parents=True,exist_ok=True)
    with TASKS.open("a+b") as f:
        if f.tell():
            f.seek(-1,2)
            if f.read(1)!=b"\n":f.write(b"\n")
        f.write((text+"\n").encode())
    return True


class FocusDial(QWidget):
    def __init__(self):
        super().__init__()
        self.setFixedSize(74,74)
        self.seconds=FOCUS
        self.running=False

    def paintEvent(self,e):
        p=QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        r=QRectF(4,4,66,66)
        p.setPen(QPen(QColor(255,255,255,43),4))
        p.drawEllipse(r)
        p.setPen(QPen(QColor("#ffffff" if self.running else "#e8e8ea"),4,
                      Qt.PenStyle.SolidLine,Qt.PenCapStyle.RoundCap))
        p.drawArc(r,90*16,-round(5760*self.seconds/FOCUS))
        f=self.font()
        f.setPixelSize(17)
        f.setWeight(QFont.Weight.DemiBold)
        p.setFont(f)
        p.setPen(QColor("white"))
        p.drawText(self.rect(),Qt.AlignmentFlag.AlignCenter,"%02d:%02d"%divmod(self.seconds,60))
        p.end()


class TaskInput(QFrame):
    def __init__(self,owner):
        super().__init__(owner,Qt.WindowType.Popup|Qt.WindowType.FramelessWindowHint)
        self.owner=owner
        self.setStyleSheet("QFrame{background:#17171b;color:white} QLineEdit{color:white;background:#29292f;border:none;padding:9px 13px;border-radius:13px} QPushButton{background:#e8e8ea;color:#18181a;padding:9px;border-radius:13px}")
        self.line=QLineEdit()
        self.line.setPlaceholderText("Nova tarefa")
        self.line.setAccessibleName("Nova tarefa")
        self.line.setMaxLength(200)
        box=QHBoxLayout(self)
        box.addWidget(self.line,1)
        submit=QPushButton("Adicionar")
        box.addWidget(submit)
        submit.clicked.connect(self.save)
        self.line.returnPressed.connect(self.save)

    def save(self):
        try:
            if not add_task(self.line.text()):return
        except OSError:
            self.line.setPlaceholderText("Não foi possível guardar")
            self.line.setToolTip("Não foi possível guardar a tarefa")
            self.line.selectAll()
            return
        self.line.clear()
        self.hide()
        self.owner.tick()

    def hideEvent(self,e):
        super().hideEvent(e)
        if self.owner.open:self.owner.close_later.start()

    def present(self):
        from window import rounded
        self.setFixedWidth(min(400,self.owner.width()))
        self.adjustSize()
        rounded(self,18)
        self.move(self.owner.x()+(self.owner.width()-self.width())//2,self.owner.y()+HEADER+4)
        self.show()
        self.line.setFocus()


def input_spans(path,dpr):
    """XShapeInput lives in *device* pixels, independent of ARGB coverage.
    One horizontal interval per scanline for both connected silhouettes.
    Merge identical lines; the square central section costs one X rectangle.
    """
    poly=path.toFillPolygon(QTransform.fromScale(dpr,dpr));xs={}
    for a,b in zip(poly,list(poly)[1:]):
        if a.y()==b.y():continue
        if a.y()>b.y():a,b=b,a
        dx=(b.x()-a.x())/(b.y()-a.y())
        for y in range(math.ceil(a.y()-.5),math.ceil(b.y()-.5)):
            xs.setdefault(y,[]).append(a.x()+(y+.5-a.y())*dx)
    spans=[]
    for y,edges in sorted(xs.items()):
        x=math.ceil(min(edges)-.5);w=math.ceil(max(edges)-.5)-x
        if w<=0:continue
        if spans and spans[-1][0]==x and spans[-1][2]==w and spans[-1][1]+spans[-1][3]==y:spans[-1][3]+=1
        else:spans.append([x,y,w,1])
    return [tuple(span) for span in spans]


class Notch(QWidget):
    def __init__(self,flags,obscured,launch,xdisplay=None):
        # Hover never activates the window; the explicit keyboard shortcut may
        # focus its real controls and return to the former application on Esc.
        super().__init__(None,flags&~Qt.WindowType.WindowDoesNotAcceptFocus)
        self.obscured=obscured
        self._xdisplay=xdisplay;self.composited=False;self.hitShape=QRegion()
        self.launch=launch
        self.setAccessibleName("Foco e tarefas")
        self.setObjectName("vetraNotch")
        self.setWindowTitle("Vetra · Foco e tarefas")
        self.setAttribute(Qt.WidgetAttribute.WA_ShowWithoutActivating)
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground)
        self.setToolTip("Foco e tarefas · Super+F")
        self.setStyleSheet("""
            QLabel{color:#fafafa;background:transparent;font-size:12px}
            QPushButton{color:white;background:transparent;border:none;border-radius:12px;padding:0;font-size:12px}
            QPushButton:hover{background:#29292d}
            QPushButton:checked{background:#303035}
            QPushButton#row{text-align:left;padding-left:7px}
            QPushButton#go{background:#e8e8ea;color:#18181a;font-weight:600}
            QPushButton#go:hover{background:#ffffff}
            QPushButton#neutral{background:rgba(255,255,255,32)}
            QPushButton#neutral:hover{background:rgba(255,255,255,55)}
            QFrame#focus{border-radius:18px;background:qlineargradient(x1:0,y1:0,x2:0.9,y2:1,stop:0 #323234,stop:0.66 #222224,stop:1 #18181a)}
        """)
        self.left=FOCUS
        self.since=None
        self.open=False
        self.tasks=None
        self.page=0
        self.head=QLabel(self,alignment=Qt.AlignmentFlag.AlignCenter)
        self.head.setTextFormat(Qt.TextFormat.PlainText)
        self.head.setStyleSheet("font-weight:500;font-size:12px")
        self.body=QWidget(self)
        self.fade=QGraphicsOpacityEffect(self.body);self.body.setGraphicsEffect(self.fade)
        self.fade.setEnabled(False);self.progress=0.
        self.card=QFrame(self.body)
        self.card.setObjectName("focus")
        self.dial=FocusDial()
        self.caption=QLabel("Foco",self.card)
        self.caption.setStyleSheet("color:#c3c3c5;font-weight:500")
        self.heading=QLabel(self.card)
        self.heading.setTextFormat(Qt.TextFormat.PlainText)
        self.heading.setStyleSheet("font-weight:600;font-size:14px")
        self.dial.setParent(self.card)
        self.play=QPushButton(self.card)
        self.play.setObjectName("neutral")
        self.play.clicked.connect(self.toggle)
        self.finish=QPushButton("Feito",self.card)
        self.finish.setObjectName("go")
        self.finish.clicked.connect(self.finishFirst)
        self.tabs=[]
        for i,name in enumerate(("Hoje","Semana","Foco")):
            b=QPushButton(name,self.body)
            b.setCheckable(True)
            b.clicked.connect(lambda _,k=i:self.select(k))
            self.tabs.append(b)
        self.rows=QWidget(self.body)
        self.list=QVBoxLayout(self.rows)
        self.list.setContentsMargins(0,0,0,0)
        self.list.setSpacing(0)
        self.list.setAlignment(Qt.AlignmentFlag.AlignTop)
        self.edit=QPushButton(self.body)
        self.edit.setIcon(cached_icon("notes",False,"#aeafb6"))
        self.edit.setToolTip("Editar lista de tarefas")
        self.edit.setAccessibleName(self.edit.toolTip())
        self.edit.clicked.connect(self.openList)
        self.add=QPushButton(self.body)
        self.add.setObjectName("row")
        self.add.clicked.connect(self.create)
        self.input=TaskInput(self)
        self.body.hide()
        self.anim=QVariantAnimation(self)
        self.anim.setEasingCurve(QEasingCurve.Type.OutCubic)
        self.anim.valueChanged.connect(self.transition)
        self.anim.finished.connect(self.settled)
        self.close_later=QTimer(self,singleShot=True,interval=180)
        self.close_later.timeout.connect(self.checkLeave)
        self.clock=QTimer(self,interval=1000)
        self.clock.timeout.connect(self.tick)
        self.clock.start()
        self.frame=QSize()
        self.preferences=(None,None,None)
        self.applyPreferences(prefs())
        self.tick()

    def applyPreferences(self,cfg):
        style=cfg.get("notch_style","notch");size=cfg.get("notch_size","normal");trigger=cfg.get("notch_trigger","hover")
        key=(style if style in ("notch","ilha") else "notch",
             size if size in ("compacto","normal","largo") else "normal",
             trigger if trigger in ("hover","click") else "hover")
        if self.preferences==key:return False
        previous=self.preferences
        self.preferences=key;self.styleName,self.sizeName,self.triggerMode=key
        if key[:2]!=previous[:2]:self.fit()
        return True

    def fit(self,*_):
        g=QApplication.primaryScreen().geometry()
        wide,compact,maximum={"compacto":(116,84,480),"normal":(150,100,550),"largo":(182,112,600)}[self.sizeName]
        w=min(maximum,max(248,g.width()-528));island=self.styleName=="ilha"
        margin=5 if island else 0
        self.closed=QSize(wide if g.width()>=800 else compact,24 if island else 28)
        self.anim.stop();self.close_later.stop()
        self.open=False;self.input.hide();self.body.hide()
        if hasattr(self,"openChanged"):self.openChanged(False)
        self.setFixedSize(w,min(g.height()-margin,364));self.move(g.x()+(g.width()-w)//2,g.y()+margin)
        self.head.setGeometry(EAR,0,w-2*EAR,self.closed.height());self.head.show()
        self.frame=QSize();self.progress=0.;self.tasks=None;self.stamp=None;self.weekstamp=None
        self.layoutBody();self.place(self.closed);self.update()

    def layoutBody(self):
        w=self.width()-2*(EAR+12)
        compact=w<414
        height=306 if compact else 214
        self.body.setGeometry(EAR+12,HEADER,w,height)
        self.expanded=QSize(self.width(),height+HEADER+13)
        x,y=(0,95) if compact else (198,0)
        cw=w if compact else 184
        self.card.setGeometry(0,0,cw,88 if compact else height)
        self.dial.move(8 if compact else 16,7 if compact else 13)
        left=89 if compact else 16
        self.caption.setGeometry(left,9 if compact else 98,cw-left-6,17)
        self.heading.setGeometry(left,26 if compact else 116,cw-left-7,22)
        bw=(cw-left-18)//2
        by=51 if compact else height-46
        self.play.setGeometry(left,by,bw,28)
        self.finish.setGeometry(left+bw+6,by,bw,28)
        width=w-x
        for b,start,size in zip(self.tabs,(0,49,116),(48,66,48)):
            b.setGeometry(x+start,y,size,26)
        self.edit.setGeometry(w-28,y,28,26)
        self.rows.setGeometry(x,y+33,width,140)
        self.add.setGeometry(x,y+178,width,30)

    def remaining(self):
        return max(0,self.left-(int(time.monotonic()-self.since) if self.since is not None else 0))

    def toggle(self):
        if self.since is not None:self.left,self.since=self.remaining(),None
        else:self.left,self.since=self.left or FOCUS,time.monotonic()
        self.tick()

    def finishFirst(self):
        if self.tasks:self.done(self.tasks[0])
        else:
            self.left,self.since=FOCUS,None
            self.tick()

    def done(self,task):
        try:
            if complete(task) and self.tasks and task==self.tasks[0]:
                self.left,self.since=FOCUS,None
        except (OSError,UnicodeError):return
        self.tick()

    def openList(self):
        try:
            TASKS.parent.mkdir(parents=True,exist_ok=True)
            if not TASKS.exists():TASKS.touch()
        except OSError:return
        self.expand(False)
        self.launch(["vetra","open",str(TASKS)])

    def create(self):
        if self.page==1:
            self.expand(False)
            self.launch(["vetra","agenda"])
        elif not self.obscured():
            self.input.present()

    def select(self,index):
        self.page=index
        self.rebuild(self.tasks)

    def rebuild(self,tasks):
        self.tasks=tasks
        for i,b in enumerate(self.tabs):b.setChecked(i==self.page)
        while self.list.count():
            w=self.list.takeAt(0).widget()
            w.hide()
            w.deleteLater()
        week=self.page==1
        self.add.setText("Abrir calendário" if week else "+   Adicionar tarefa")
        items=tasks[:1] if self.page==2 else tasks
        if week:
            items=[d.toString("dd/MM")+"   "+title for d,title in entries(QDate.currentDate(),7)[:4]]
        self.edit.setVisible(not week)
        if not items:
            empty=QLabel("Sem compromissos nos próximos 7 dias" if week else "Ainda sem tarefas")
            empty.setWordWrap(True)
            empty.setStyleSheet("padding:8px;color:#a6a6af")
            self.list.addWidget(empty)
            empty.show()
        for i,t in enumerate(items):
            b=QPushButton()
            b.setObjectName("row")
            b.setFixedHeight(35)
            b.setAccessibleName(t)
            color=("#69aeff","#fc927e","#bb8dfa","#66dbbf")[i]
            b.setIcon(cached_icon("agenda" if week else "focus-ring",False,color))
            b.setIconSize(QSize(16,16))
            b.setText("  "+b.fontMetrics().elidedText(t,Qt.TextElideMode.ElideRight,self.rows.width()-49).replace("&","&&"))
            if week:b.clicked.connect(self.create)
            else:b.clicked.connect(lambda _,task=t:self.done(task))
            b.setToolTip(("Abrir calendário" if week else "Marcar como feita")+" · "+t)
            self.list.addWidget(b)
            b.show()
        self.list.activate()

    def syncPrivacy(self,hidden):
        if hidden:
            self.close_later.stop()
            self.anim.stop()
            self.open=False
            self.input.hide()
            self.body.hide()
            self.hide()
            self.transition(0.)
            if hasattr(self,"openChanged"):self.openChanged(False)
        elif self.isHidden():self.show()

    def tick(self):
        if self.obscured():
            self.syncPrivacy(True);return
        if self.since is not None and not self.remaining(): self.left,self.since=0,None
        try:
            st=TASKS.stat()
            stamp=(st.st_ino,st.st_mtime_ns,st.st_size)
        except OSError: stamp=None
        if self.tasks is None or stamp!=self.stamp:
            tasks=read_tasks()[:4]
            if tasks!=self.tasks:self.rebuild(tasks)
            self.stamp=stamp
        if self.page==1 and self.open:
            try: version=(QDate.currentDate(),(STATE/"agenda.json").stat().st_mtime_ns)
            except OSError:version=None
            if version!=self.weekstamp:
                self.weekstamp=version
                self.rebuild(self.tasks)
        sec=self.remaining()
        running=self.since is not None
        if (sec,running)!=(self.dial.seconds,self.dial.running):
            self.dial.seconds,self.dial.running=sec,running
            self.dial.update()
        first=self.tasks[0] if self.tasks else "Tempo de foco"
        title="%02d:%02d"%divmod(sec,60) if running else "Foco"
        if self.closed.width()>=155:
            title+="   ·   "+self.head.fontMetrics().elidedText(first,Qt.TextElideMode.ElideRight,self.closed.width()-111)
        caption="Em foco" if running else ("Concluído" if not sec else "Foco")
        for widget,value in ((self.heading,self.heading.fontMetrics().elidedText(first,Qt.TextElideMode.ElideRight,self.heading.width())),
                             (self.caption,caption),(self.finish,"Feito" if self.tasks else "Repor"),
                             (self.play,"Pausa" if running else "Iniciar"),(self.head,title)):
            if widget.text()!=value:widget.setText(value)
        self.head.show()
        self.syncPrivacy(self.obscured())

    def setComposited(self,active):
        if self.composited==bool(active):return
        self.composited=bool(active);self.place(QSize(self.frame),force=True)

    def place(self,size,force=False):
        if size==self.frame and not force:return
        self.frame=QSize(size)
        w,h=size.width(),size.height()
        x=(self.width()-w)/2
        t=self.progress
        p=QPainterPath()
        # One contour from start to finish, anchored to the monitor's centre.
        # The attached shoulders and the corner curvature evolve with the
        # physical bounds; a floating island has no fake notch ears.
        if self.styleName=="ilha":
            r=(1-t)*self.closed.height()/2+t*26
            p.addRoundedRect(QRectF(x,0,w,h),r,r)
        else:
            e=EAR+4*t;r=min(h*.5,12+12*t)
            p.moveTo(x,0);p.cubicTo(x+.55*e,0,x+e,.45*e,x+e,e);p.lineTo(x+e,h-r)
            p.quadTo(x+e,h,x+e+r,h);p.lineTo(x+w-e-r,h);p.quadTo(x+w-e,h,x+w-e,h-r)
            p.lineTo(x+w-e,e);p.cubicTo(x+w-e,.45*e,x+w-.55*e,0,x+w,0);p.closeSubpath()
        self.outline=p
        previous=self.hitShape
        self.hitShape=QRegion(p.toFillPolygon().toPolygon())
        if self._xdisplay is None:self.setMask(self.hitShape)
        else:
            from Xlib import X
            from Xlib.ext import shape as xshape
            window=self._xdisplay.create_resource_object("window",int(self.winId()))
            hit=input_spans(p,self.devicePixelRatioF())
            # XShapeInput always follows the true contour in *physical* pixels.
            # XShapeBounding leaves a 2-device-pixel alpha gutter only when
            # composited. Fallback uses the physical (not scaled logical) cut.
            # One X11 connection owns both shapes, so Qt cannot race this pair.
            visible=[(x-2,y-2,w+4,h+4) for x,y,w,h in hit] if self.composited else hit
            window.shape_rectangles(xshape.SO.Set,xshape.SK.Bounding,X.Unsorted,0,0,visible)
            window.shape_rectangles(xshape.SO.Set,xshape.SK.Input,X.YXBanded,0,0,hit)
            self._xdisplay.flush()
        # XShape does not always produce a child expose. Dirty just the old
        # and new local silhouette, including partially covered outline pixels.
        self.update(previous.united(self.hitShape).boundingRect().adjusted(-3,-3,3,3))

    def transition(self,t):
        self.progress=max(0.,min(1.,float(t)));t=self.progress
        if hasattr(self,"expanded"):
            size=QSize(round(self.closed.width()+(self.expanded.width()-self.closed.width())*t),
                       round(self.closed.height()+(self.expanded.height()-self.closed.height())*t))
            self.place(size)
        # Keep content on the same backing store within the current outline.
        alpha=max(0.,min(1.,(t-.23)/.65))
        self.body.move(EAR+12,round(HEADER+7*(1-alpha)));self.fade.setEnabled(0<t<1)
        if self.fade.isEnabled():self.fade.setOpacity(alpha)
        self.head.setGeometry(EAR,0,self.width()-2*EAR,round(self.closed.height()+(HEADER-3-self.closed.height())*t))

    def settled(self):
        if not self.open:
            self.body.hide()
        else:
            self.update()
            self.body.update()
            QTimer.singleShot(0,self.refreshVisible)

    def refreshVisible(self):
        if not self.open or not self.isVisible():return
        for child in self.body.findChildren(QWidget):
            if child.isVisible():child.update()
        self.update()

    def expand(self,open_):
        if open_ and self.obscured():return
        if self.open==open_ and self.anim.state()==QVariantAnimation.State.Running:return
        self.open=open_;self.head.show();self.anim.stop()
        if hasattr(self,"openChanged"):self.openChanged(open_)
        if open_:
            self.close_later.stop();self.body.show();self.list.activate();self.raise_()
        target=1. if open_ else 0.
        if getattr(QApplication.instance(),"still",False) or self.progress==target:
            self.transition(target);self.settled();return
        self.anim.setDuration(max(65,round((240 if open_ else 185)*abs(target-self.progress))))
        self.anim.blockSignals(True)
        self.anim.setStartValue(self.progress);self.anim.setEndValue(target)
        self.anim.blockSignals(False);self.anim.start()

    def enterEvent(self,e):
        self.close_later.stop()
        if self.triggerMode=="hover" and not self.open:self.expand(True)

    def leaveEvent(self,e):
        if self.open:self.close_later.start()

    def mousePressEvent(self,e):
        if e.button()==Qt.MouseButton.LeftButton and e.position().y()<=HEADER:
            self.expand(not self.open);e.accept();return
        super().mousePressEvent(e)

    def checkLeave(self):
        if self.input.isVisible():return
        if not self.hitShape.contains(self.mapFromGlobal(QCursor.pos())):
            self.expand(False)

    def paintEvent(self,e):
        p=QPainter(self);p.setRenderHint(QPainter.RenderHint.Antialiasing)
        p.setCompositionMode(QPainter.CompositionMode.CompositionMode_Source)
        p.fillRect(e.rect(),Qt.GlobalColor.transparent)
        p.setCompositionMode(QPainter.CompositionMode.CompositionMode_SourceOver)
        if self.composited:p.fillPath(self.outline,QColor("#0c0c0d"))
        else:
            # Without an alpha compositor the X11 window has a binary shape.
            # Paint it fully solid: transparent edge samples would turn black
            # rather than blend with the real surface behind us.
            p.fillRect(e.rect(),QColor("#0c0c0d"))
        p.end()
