"""Frosted half of the calendar popup: today's date and tasks."""
from PyQt6.QtCore import QDate,QLocale,QPoint,QRectF,Qt
from PyQt6.QtGui import QColor,QPainter,QPainterPath
from PyQt6.QtWidgets import QLabel,QVBoxLayout,QWidget
from material import _sample
from notch import read_tasks

class DayPane(QWidget):
    def __init__(self,desktop):
        super().__init__()
        self.desktop=desktop;self.setFixedWidth(210)
        box=QVBoxLayout(self);box.setContentsMargins(18,18,18,18);box.setSpacing(4)
        self.day=QLabel();self.week=QLabel();self.tasks=QLabel()
        self.tasks.setWordWrap(True);self.tasks.setTextFormat(Qt.TextFormat.PlainText)
        self.day.setStyleSheet("font-size:22pt;font-weight:700")
        for label in (self.day,self.week,self.tasks):
            label.setStyleSheet(label.styleSheet()+";color:#ffffff;background:transparent")
            box.addWidget(label)
        box.addStretch()

    def showEvent(self,e):
        today,pt=QDate.currentDate(),QLocale("pt_PT")
        self.day.setText(f"{today.day()} {pt.monthName(today.month(),QLocale.FormatType.ShortFormat).rstrip('.').upper()}")
        self.week.setText(pt.dayName(today.dayOfWeek()).capitalize())
        tasks=read_tasks()
        self.tasks.setText("\n\nTarefas\n\n"+("\n\n".join("○  "+t[:60] for t in tasks[:5]) or "Nada para hoje"))
        super().showEvent(e)

    def paintEvent(self,e):
        p=QPainter(self);p.setRenderHints(QPainter.RenderHint.Antialiasing|QPainter.RenderHint.SmoothPixmapTransform)
        path=QPainterPath();path.addRoundedRect(QRectF(self.rect()).adjusted(.5,.5,-.5,-.5),22,22)
        p.setClipPath(path)
        d=self.desktop
        texture=None if d.image is None else _sample(d.image,d.size())
        if texture is not None:
            o=d.mapFromGlobal(self.mapToGlobal(QPoint(0,0)))
            sx,sy=texture.width()/d.width(),texture.height()/d.height()
            p.drawPixmap(QRectF(self.rect()),texture,QRectF(o.x()*sx,o.y()*sy,self.width()*sx,self.height()*sy))
        p.fillRect(self.rect(),QColor(10,10,14,105))
        p.setPen(QColor(255,255,255,70));p.drawPath(path);p.end()
