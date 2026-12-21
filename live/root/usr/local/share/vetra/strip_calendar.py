"""Small calendar for the status strip. Date navigation remains Qt-native."""
from PyQt6.QtCore import QDate, QLocale, Qt, QRectF
from PyQt6.QtGui import QColor, QFont, QPainter, QPen, QTextCharFormat
from PyQt6.QtWidgets import QCalendarWidget, QToolButton, QFrame, QHBoxLayout, QLabel
from art import cached_icon
import theme


class StripCalendar(QCalendarWidget):
    def __init__(self):
        super().__init__()
        self.setAccessibleName("Calendário")
        self.setLocale(QLocale("pt_PT"))
        self.setFirstDayOfWeek(Qt.DayOfWeek.Monday)
        self.setVerticalHeaderFormat(QCalendarWidget.VerticalHeaderFormat.NoVerticalHeader)
        self.setHorizontalHeaderFormat(QCalendarWidget.HorizontalHeaderFormat.NoHorizontalHeader)
        self.setFixedWidth(286)
        self.setMinimumHeight(218)
        # Three-letter weekday names stay readable without expanding the popup.
        weekdays=QFrame(self)
        weekdays.setObjectName("weekdays")
        row=QHBoxLayout(weekdays)
        row.setSpacing(0)
        row.setContentsMargins(0,0,0,0)
        for short in ("Seg", "Ter", "Qua", "Qui", "Sex", "Sáb", "Dom"):
            day=QLabel(short)
            day.setAlignment(Qt.AlignmentFlag.AlignCenter)
            row.addWidget(day,1)
        self.layout().insertWidget(1,weekdays)
        self.setGridVisible(False)
        self._colors=None
        self.refresh()

    def refresh(self):
        colors=theme.colors()
        if self._colors==colors:
            return
        self._colors=colors
        bg,base,fg,hover,tint,_,muted=colors
        self.setStyleSheet(f"""
            QCalendarWidget QWidget#qt_calendar_navigationbar {{background:transparent;}}
            QCalendarWidget QTableView {{background:transparent;border:0;alternate-background-color:transparent;
                selection-background-color:transparent;selection-color:{fg};outline:0;}}
            QCalendarWidget QTableView::item:selected {{background:transparent;}}
            QCalendarWidget QFrame#weekdays QLabel {{background:transparent;color:{muted};font-size:9pt;}}
            QCalendarWidget QToolButton {{color:{fg};font-weight:600;background:transparent;
                border:1px solid transparent;border-radius:7px;padding:3px 6px;}}
            QCalendarWidget QToolButton:hover {{background:{hover};}}
            QCalendarWidget QToolButton:focus {{border:1px solid {muted};}}
            QCalendarWidget QToolButton::menu-indicator {{width:0;}}
            QCalendarWidget QSpinBox {{background:{base};color:{fg};border:1px solid {muted};border-radius:5px;}}
        """)
        section=QTextCharFormat()
        section.setForeground(QColor(muted))
        section.setBackground(QColor(0,0,0,0))
        section.setFontWeight(QFont.Weight.Medium)
        self.setHeaderTextFormat(section)
        for day in (Qt.DayOfWeek.Saturday,Qt.DayOfWeek.Sunday):
            self.setWeekdayTextFormat(day,section)
        for name,icon,title in (("prev","back","Mês anterior"),("next","next","Mês seguinte")):
            button=self.findChild(QToolButton,f"qt_calendar_{name}month")
            if button:
                button.setIcon(cached_icon(icon,False,fg))
                button.setAccessibleName(title)
                button.setToolTip(title)

    def showEvent(self,event):
        self.refresh()
        super().showEvent(event)

    def paintCell(self,painter,rect,date):
        if date < self.minimumDate() or date > self.maximumDate():
            super().paintCell(painter,rect,date)
            return
        bg,_,fg,_,_,_,muted=self._colors
        selected=date==self.selectedDate()
        today=date==QDate.currentDate()
        activeMonth=date.month()==self.monthShown()
        r=QRectF(rect)
        side=min(r.width()-3,r.height()-2,31.)
        box=QRectF(0,0,side,side)
        box.moveCenter(r.center())
        painter.save()
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        if selected or today:
            painter.setBrush(QColor("#1455b4" if self._colors==theme.THEMES["Contraste"] else "#d94720") if selected else Qt.BrushStyle.NoBrush)
            painter.setPen(Qt.PenStyle.NoPen if selected else QPen(QColor(muted),1.0))
            painter.drawEllipse(box)
        f=QFont(self.font())
        if today or selected: f.setWeight(QFont.Weight.DemiBold)
        painter.setFont(f)
        painter.setPen(QColor("#ffffff" if selected else (fg if activeMonth else muted)))
        painter.drawText(rect,Qt.AlignmentFlag.AlignCenter,str(date.day()))
        painter.restore()
