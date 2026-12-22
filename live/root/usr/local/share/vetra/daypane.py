"""Calendar flyout. Both panes use the same local agenda and focus documents."""
from PyQt6.QtCore import QDate, QLocale, QPoint, QRectF, Qt, QSize
from PyQt6.QtGui import QColor, QPainter, QPainterPath, QLinearGradient, QPen
from PyQt6.QtWidgets import QHBoxLayout, QLabel, QPushButton, QVBoxLayout, QWidget
from material import live_surface
from notch import read_tasks, complete, entries
from art import cached_icon
from strip_calendar import StripCalendar
import theme


def caption(text, px, weight=400, color=None):
    item=QLabel(text)
    item.setTextFormat(Qt.TextFormat.PlainText)
    style=f"font-size:{px}px;font-weight:{weight};background:transparent;"
    if color:style+="color:"+color
    item.setStyleSheet(style)
    return item


class DayPane(QWidget):
    def __init__(self,desktop):
        super().__init__()
        self.desktop=desktop
        self.setFixedWidth(235)
        self.setStyleSheet("QLabel,QPushButton{color:white;background:transparent} QPushButton{text-align:left;padding:3px;border-radius:10px;font-size:13px} QPushButton:hover{background:rgba(255,255,255,30)}")
        box=QVBoxLayout(self)
        box.setContentsMargins(18,23,18,18)
        box.setSpacing(4)
        self.day=caption("",27,650)
        self.week=caption("",15,500)
        box.addWidget(self.day)
        box.addWidget(self.week)
        box.addSpacing(14)
        self.events=caption("",13)
        self.count=caption("",13)
        for key,label in (("agenda",self.events),("writer",self.count)):
            line=QHBoxLayout()
            image=QLabel()
            image.setPixmap(cached_icon(key,False,"white").pixmap(QSize(18,18),self.devicePixelRatioF()))
            line.addWidget(image)
            line.addWidget(label,1)
            box.addLayout(line)
        box.addSpacing(21)
        box.addWidget(caption("Lembretes",16,600))
        box.addSpacing(3)
        self.lines=[]
        for i in range(4):
            b=QPushButton()
            b.setFixedSize(199,36)
            b.setIcon(cached_icon("focus-ring",False,"#fdfdff"))
            b.clicked.connect(lambda _,button=b:self.finish(button))
            box.addWidget(b)
            self.lines.append(b)
        self.empty=caption("Sem tarefas pendentes",13)
        box.addWidget(self.empty)
        box.addStretch()
        self.editor=QPushButton("Editar tarefas")
        self.editor.setIcon(cached_icon("notes",False,"white"))
        self.editor.setFixedHeight(31)
        box.addWidget(self.editor)

    def finish(self,b):
        try:complete(b.property("task"))
        except (OSError,UnicodeError):
            b.setToolTip("Não foi possível guardar a alteração")
            return
        self.refresh()

    def refresh(self):
        items=read_tasks()
        self.empty.setVisible(not items)
        self.count.setText("1 tarefa" if len(items)==1 else f"{len(items)} tarefas")
        for i,b in enumerate(self.lines):
            b.setVisible(i<len(items))
            if i>=len(items):continue
            t=items[i]
            b.setProperty("task",t)
            b.setToolTip("Concluir · "+t)
            b.setText("  "+b.fontMetrics().elidedText(t,Qt.TextElideMode.ElideRight,154).replace("&","&&"))

    def select(self,date):
        pt=QLocale("pt_PT")
        self.day.setText(f"{date.day()} {pt.monthName(date.month(),QLocale.FormatType.ShortFormat).rstrip('.').upper()}")
        self.week.setText(pt.dayName(date.dayOfWeek()).capitalize())
        count=len(entries(date))
        self.events.setText("1 compromisso" if count==1 else f"{count} compromissos")

    def paintEvent(self,e):
        p=QPainter(self)
        p.setRenderHints(QPainter.RenderHint.Antialiasing|QPainter.RenderHint.SmoothPixmapTransform)
        path=QPainterPath()
        path.addRoundedRect(QRectF(self.rect()).adjusted(.5,.5,-.5,-.5),23,23)
        p.setClipPath(path)
        d=self.desktop
        # Parent popup already carries the true background. Only deepen the
        # text region; never stamp a wallpaper image over the live scene.
        p.fillRect(self.rect(),QColor(20,20,20,165 if live_surface(self,d) else 255))
        p.setPen(QPen(QColor(255,255,255,30),1));p.drawPath(path)
        p.end()


def setup_calendar(sheet,desktop,edit):
    sheet.setWindowTitle("Vetra · Calendário")
    sheet.body.setContentsMargins(11,11,18,11)
    panes=QHBoxLayout()
    panes.setSpacing(15)
    day=DayPane(desktop)
    calendar=StripCalendar()
    sheet.calendar=calendar
    sheet.day=day
    calendar.setFixedHeight(268)
    panes.addWidget(day)
    side=QVBoxLayout()
    side.setSpacing(4)
    side.setContentsMargins(0,6,0,3)
    side.addWidget(calendar)
    side.addSpacing(8)
    heading=caption("",15,600)
    side.addWidget(heading)
    upcoming=[caption("",13) for _ in range(2)]
    for item in upcoming:
        item.setFixedSize(286,24)
        side.addWidget(item)
    side.addStretch()
    buttons=QHBoxLayout()
    today=QPushButton("Hoje")
    def reset():
        calendar.setSelectedDate(QDate.currentDate())
        calendar.showToday()
        calendar.setFocus()
    today.clicked.connect(reset)
    full=QPushButton("Abrir calendário")
    full.clicked.connect(lambda:sheet.launch(["vetra","agenda",calendar.selectedDate().toString("yyyy-MM-dd")]))
    buttons.addWidget(today)
    buttons.addStretch()
    buttons.addWidget(full)
    side.addLayout(buttons)
    panes.addLayout(side)
    sheet.body.addLayout(panes)
    def task_file():
        sheet.hide()
        edit()
    day.editor.clicked.connect(task_file)
    def update():
        date=calendar.selectedDate()
        day.select(date)
        events=entries(date)
        heading.setText("Hoje" if date==QDate.currentDate() else date.toString("dd/MM"))
        if not events:
            events=entries(date.addDays(1),7)
            if events:heading.setText("Próximos 7 dias")
        for i,item in enumerate(upcoming):
            value="Sem compromissos" if not events and not i else ""
            if i<len(events):
                d,title=events[i]
                value=(d.toString("dd/MM")+"   " if d!=date else "")+title
                if i==1 and len(events)>2:value=f"+ {len(events)-1} compromissos"
            item.setText(item.fontMetrics().elidedText(value,Qt.TextElideMode.ElideRight,280))
            item.setToolTip(value)
    def prepare():
        reset()
        day.refresh()
        update()
    calendar.selectionChanged.connect(update)
    sheet.prepare=prepare
