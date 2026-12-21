"""Focus and tasks on a stationary X11 surface with an animated input shape."""
import os
import tempfile
import time
from pathlib import Path
from PyQt6.QtCore import QSize, Qt, QTimer, QEasingCurve, QVariantAnimation
from PyQt6.QtGui import QCursor, QPainter, QPainterPath, QRegion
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

class Notch(QWidget):
    def __init__(self,flags,obscured,launch):
        super().__init__(None,flags)
        self.obscured=obscured
        self.setAccessibleName("Foco e tarefas")
        self.setObjectName("vetraNotch")
        self.setWindowTitle("Vetra · Foco e tarefas")
        self.setAttribute(Qt.WidgetAttribute.WA_ShowWithoutActivating)
        self.setAttribute(Qt.WidgetAttribute.WA_OpaquePaintEvent)
        self.setStyleSheet("QLabel{color:#f4f4f5;background:transparent}"
            "QPushButton{color:#f4f4f5;background:#1c1c20;border:0;border-radius:10px;padding:7px 12px}"
            "QPushButton:hover{background:#2c2c32}QPushButton#task{text-align:left;background:transparent}"
            "QPushButton#task:hover{background:#1c1c20}")
        self.left=FOCUS;self.since=None;self.open=False;self.tasks=None
        self.head=QLabel(self,alignment=Qt.AlignmentFlag.AlignCenter)
        self.head.setTextFormat(Qt.TextFormat.PlainText)
        self.body=QWidget(self)
        inner=QVBoxLayout(self.body);inner.setContentsMargins(0,0,0,0);inner.setSpacing(6)
        row=QHBoxLayout();self.timer_label=QLabel()
        self.timer_label.setStyleSheet("font-size:22pt;font-weight:600")
        self.play=QPushButton("Iniciar foco");self.play.clicked.connect(self.toggle)
        row.addWidget(self.timer_label);row.addStretch();row.addWidget(self.play);inner.addLayout(row)
        self.list=QVBoxLayout();self.list.setSpacing(0);inner.addLayout(self.list)
        edit=QPushButton("Editar tarefas")
        def open_list():
            try:
                TASKS.parent.mkdir(parents=True,exist_ok=True)
                if not TASKS.exists():TASKS.touch()
            except OSError:return
            self.expand(False)
            launch(["vetra","open",str(TASKS)])
        edit.clicked.connect(open_list);inner.addWidget(edit)
        self.body.hide()
        self.anim=QVariantAnimation(self)
        self.anim.setEasingCurve(QEasingCurve.Type.OutCubic)
        self.anim.valueChanged.connect(self.place)
        self.anim.finished.connect(self.settled)
        self.close_later=QTimer(self,singleShot=True,interval=180)
        self.close_later.timeout.connect(self.checkLeave)
        self.clock=QTimer(self,interval=1000)
        self.clock.timeout.connect(self.tick)
        self.clock.start()
        self.frame=QSize()
        self.fit()
        self.tick()

    def fit(self,*_):
        # The X window never changes size or position during hover. Reveal a
        # centred region of it, so hidden pixels also pass input to apps below.
        g=QApplication.primaryScreen().geometry()
        w=min(410,max(250,g.width()-528))
        self.closed=QSize(min(250,max(108,g.width()-528)),HEADER)
        self.anim.stop()
        self.close_later.stop()
        self.open=False
        self.body.hide()
        self.setFixedSize(w,min(g.height(),340))
        self.move(g.x()+(g.width()-w)//2,g.y())
        self.head.setGeometry(EAR,0,w-2*EAR,HEADER-3)
        self.frame=QSize()
        self.place(self.closed)
        self.tasks=None
        self.stamp=None

    def remaining(self):
        return max(0,self.left-(int(time.monotonic()-self.since) if self.since is not None else 0))

    def toggle(self):
        if self.since is not None:self.left,self.since=self.remaining(),None
        else:self.left,self.since=self.left or FOCUS,time.monotonic()
        self.tick()

    def done(self,task):
        try:
            if complete(task): self.left,self.since=FOCUS,None
        except (OSError,UnicodeError):return
        self.tick()

    def rebuild(self,tasks):
        self.tasks=tasks
        while self.list.count():
            w=self.list.takeAt(0).widget();w.hide();w.deleteLater()
        width=self.width()-2*(EAR+14)
        # Show new rows before measuring. Qt defers this if the panel is open,
        # so the first layout pass would otherwise omit every task.
        for t in tasks[:4]:
            text=self.fontMetrics().elidedText(t,Qt.TextElideMode.ElideRight,width-46)
            b=QPushButton("○  "+text.replace("&","&&"))
            b.setObjectName("task");b.setToolTip("Marcar como feita")
            b.clicked.connect(lambda _,t=t:self.done(t));self.list.addWidget(b);b.show()
        if not tasks:
            empty=QLabel("Sem tarefas. Escreve uma por linha.")
            empty.setWordWrap(True)
            self.list.addWidget(empty);empty.show()
        self.body.layout().activate()
        height=max(self.body.sizeHint().height(),self.body.layout().heightForWidth(width))
        self.body.setGeometry(EAR+14,HEADER,width,height)
        self.expanded=QSize(self.width(),min(self.height(),HEADER+height+13))
        if self.open:self.expand(True)

    def syncPrivacy(self,hidden):
        if hidden:
            self.close_later.stop()
            self.anim.stop()
            self.open=False
            self.body.hide()
            self.hide()
            self.place(self.closed)
        elif self.isHidden():self.show()

    def tick(self):
        if self.since is not None and not self.remaining(): self.left,self.since=0,None
        try:
            st=TASKS.stat()
            stamp=(st.st_ino,st.st_mtime_ns,st.st_size)
        except OSError: stamp=None
        if self.tasks is None or stamp!=self.stamp:
            tasks=read_tasks()[:4]
            if tasks!=self.tasks:self.rebuild(tasks)
            self.stamp=stamp
        tasks=self.tasks
        mins="%02d:%02d"%divmod(self.remaining(),60)
        running=self.since is not None
        now=mins if running else time.strftime("%H:%M")
        first=tasks[0] if tasks else "Sem tarefas"
        title=now
        if self.closed.width()>=155:
            title+="  ·  "+self.head.fontMetrics().elidedText(first,Qt.TextElideMode.ElideRight,self.closed.width()-108)
        for widget,value in ((self.timer_label,mins),(self.play,"Pausar" if running else "Iniciar foco"),(self.head,title)):
            if widget.text()!=value:widget.setText(value)
        self.syncPrivacy(self.obscured())

    def place(self,size):
        if size==self.frame:return
        self.frame=QSize(size)
        w,h=size.width(),size.height()
        x=(self.width()-w)/2
        e,r=EAR,min(18,h/2)
        p=QPainterPath()
        p.moveTo(x,0);p.quadTo(x+e,0,x+e,e);p.lineTo(x+e,h-r)
        p.quadTo(x+e,h,x+e+r,h);p.lineTo(x+w-e-r,h)
        p.quadTo(x+w-e,h,x+w-e,h-r);p.lineTo(x+w-e,e)
        p.quadTo(x+w-e,0,x+w,0);p.closeSubpath()
        self.setMask(QRegion(p.toFillPolygon().toPolygon()))

    def settled(self):
        if not self.open:self.body.hide()

    def expand(self,open_):
        if open_ and self.obscured():return
        self.open=open_
        self.anim.stop()
        if open_:
            self.body.show()
            self.raise_()
        target=self.expanded if open_ else self.closed
        if getattr(QApplication.instance(),"still",False) or self.frame==target:
            self.place(target);self.settled();return
        self.anim.setDuration(220 if open_ else 165)
        self.anim.blockSignals(True)
        self.anim.setStartValue(self.frame)
        self.anim.setEndValue(target)
        self.anim.blockSignals(False)
        self.anim.start()

    def enterEvent(self,e):
        self.close_later.stop()
        if not self.open:self.expand(True)

    def leaveEvent(self,e):
        if self.open:self.close_later.start()

    def checkLeave(self):
        if not self.mask().contains(self.mapFromGlobal(QCursor.pos())):
            self.expand(False)

    def paintEvent(self,e):
        p=QPainter(self)
        p.fillRect(e.rect(),Qt.GlobalColor.black)
        p.end()
