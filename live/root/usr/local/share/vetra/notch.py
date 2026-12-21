"""Top notch: clock and current task; hover for focus timer and next tasks.
Tasks are plain lines in ~/Documentos/Tarefas.txt."""
import time
from pathlib import Path
from PyQt6.QtCore import QPoint,QRect,QSize,Qt,QTimer,QVariantAnimation
from PyQt6.QtGui import QColor,QPainter,QPainterPath,QRegion
from PyQt6.QtWidgets import QApplication,QHBoxLayout,QLabel,QPushButton,QVBoxLayout,QWidget

TASKS=Path.home()/"Documentos"/"Tarefas.txt"
EAR,FOCUS=12,25*60

def read_tasks():
    try: return [l.strip() for l in TASKS.read_text("utf-8").splitlines() if l.strip()]
    except (OSError,UnicodeError): return []

def complete(task):
    """Remove one matching line, re-reading so outside edits are kept."""
    lines=TASKS.read_text("utf-8").splitlines(keepends=True)
    for i,line in enumerate(lines):
        if line.strip()==task:
            del lines[i]
            tmp=TASKS.with_suffix(".tmp");tmp.write_text("".join(lines),"utf-8");tmp.replace(TASKS)
            return

class Notch(QWidget):
    def __init__(self,flags,obscured,launch):
        super().__init__(None,flags)
        self.obscured=obscured
        self.setAccessibleName("Foco e tarefas")
        self.setAttribute(Qt.WidgetAttribute.WA_ShowWithoutActivating)
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground)
        self.setStyleSheet("QLabel{color:#f4f4f5;background:transparent}"
            "QPushButton{color:#f4f4f5;background:#1c1c20;border:0;border-radius:10px;padding:7px 12px}"
            "QPushButton:hover{background:#2c2c32}QPushButton#task{text-align:left;background:transparent}"
            "QPushButton#task:hover{background:#1c1c20}")
        self.left=FOCUS;self.since=None;self.open=False;self.tasks=None
        box=QVBoxLayout(self);box.setContentsMargins(EAR+14,6,EAR+14,12);box.setSpacing(6)
        self.head=QLabel(alignment=Qt.AlignmentFlag.AlignCenter);box.addWidget(self.head)
        self.body=QWidget();inner=QVBoxLayout(self.body);inner.setContentsMargins(0,4,0,0)
        row=QHBoxLayout();self.timer_label=QLabel()
        self.timer_label.setStyleSheet("font-size:22pt;font-weight:600")
        self.play=QPushButton("Iniciar foco");self.play.clicked.connect(self.toggle)
        row.addWidget(self.timer_label);row.addStretch();row.addWidget(self.play);inner.addLayout(row)
        self.list=QVBoxLayout();self.list.setSpacing(0);inner.addLayout(self.list)
        edit=QPushButton("Editar tarefas")
        def open_list():
            TASKS.parent.mkdir(parents=True,exist_ok=True);TASKS.touch()
            launch(["vetra","open",str(TASKS)])
        edit.clicked.connect(open_list);inner.addWidget(edit)
        box.addWidget(self.body);box.addStretch();self.body.hide()
        self.anim=QVariantAnimation(self,duration=180)
        self.anim.valueChanged.connect(self.place)
        self.close_later=QTimer(self,singleShot=True,interval=350)
        self.close_later.timeout.connect(lambda:self.expand(False))
        self.clock=QTimer(self,interval=1000);self.clock.timeout.connect(self.tick);self.clock.start()
        self.place(QSize(250,34));self.tick()

    def remaining(self):
        return max(0,self.left-(int(time.monotonic()-self.since) if self.since else 0))

    def toggle(self):
        if self.since: self.left,self.since=self.remaining(),None
        else: self.left,self.since=self.left or FOCUS,time.monotonic()
        self.tick()

    def done(self,task):
        try: complete(task)
        except (OSError,UnicodeError): return
        self.left,self.since=FOCUS,None
        self.tick()
        if self.open: self.expand(True)

    def tick(self):
        if self.since and not self.remaining(): self.left,self.since=0,None
        tasks=read_tasks()
        if tasks!=self.tasks:
            self.tasks=tasks
            while self.list.count():
                w=self.list.takeAt(0).widget();w.hide();w.deleteLater()
            for t in tasks[:4]:
                b=QPushButton("○  "+self.fontMetrics().elidedText(t,Qt.TextElideMode.ElideRight,300))
                b.setObjectName("task");b.setToolTip("Marcar como feita")
                b.clicked.connect(lambda _,t=t:self.done(t));self.list.addWidget(b)
            if not tasks: self.list.addWidget(QLabel("Sem tarefas. Escreve uma por linha."))
        mins="%02d:%02d"%divmod(self.remaining(),60)
        self.timer_label.setText(mins)
        self.play.setText("Pausar" if self.since else "Iniciar foco")
        now=mins if self.since else time.strftime("%H:%M")
        first=tasks[0] if tasks else "Sem tarefas"
        self.head.setText(now+"  ·  "+self.fontMetrics().elidedText(first,Qt.TextElideMode.ElideRight,140))
        self.setVisible(not self.obscured())

    def place(self,size):
        screen=QApplication.primaryScreen().geometry()
        self.setFixedSize(size)
        self.move(screen.center().x()-size.width()//2,screen.top())
        self.setMask(QRegion(self.shape().toFillPolygon().toPolygon()))
        self.update()

    def shape(self):
        w,h,e,r=self.width(),self.height(),EAR,18
        p=QPainterPath();p.moveTo(0,0)
        p.quadTo(e,0,e,e);p.lineTo(e,h-r);p.quadTo(e,h,e+r,h)
        p.lineTo(w-e-r,h);p.quadTo(w-e,h,w-e,h-r);p.lineTo(w-e,e);p.quadTo(w-e,0,w,0)
        p.closeSubpath();return p

    def expand(self,open_):
        self.open=open_
        self.anim.stop();self.body.setVisible(open_)
        target=QSize(250,34)
        if open_:
            self.layout().activate()
            target=QSize(410,126+31*max(1,min(4,len(self.tasks))))
        if getattr(QApplication.instance(),"still",False): return self.place(target)
        self.anim.setStartValue(self.size());self.anim.setEndValue(target);self.anim.start()

    def enterEvent(self,e):
        self.close_later.stop()
        if not self.open: self.expand(True)

    def leaveEvent(self,e):
        self.close_later.start()

    def paintEvent(self,e):
        p=QPainter(self);p.setRenderHint(QPainter.RenderHint.Antialiasing)
        p.fillPath(self.shape(),QColor("#000000"));p.end()
