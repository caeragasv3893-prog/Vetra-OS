"""Vetra month view, shared by the shell and the agenda."""
from PyQt6.QtCore import QDate,QLocale,Qt,QRectF,QAbstractTableModel,QModelIndex,pyqtSignal,QSize
from PyQt6.QtGui import QColor,QFont,QPainter,QPen
from PyQt6.QtWidgets import (QWidget,QVBoxLayout,QHBoxLayout,QLabel,QToolButton,QTableView,
    QHeaderView,QStyledItemDelegate,QStyle,QAbstractItemView)
from art import cached_icon
from data import STATE,read_json
from motion import tween

A=Qt.AlignmentFlag.AlignCenter
CORAL="#ed5636"


class Month(QAbstractTableModel):
    def rowCount(self,parent=QModelIndex()):return 0 if parent.isValid() else getattr(self,"weeks",6)
    def columnCount(self,parent=QModelIndex()):return 0 if parent.isValid() else 7
    def date(self,index):return self.start.addDays(index.row()*7+index.column())
    def data(self,index,role):
        if not index.isValid():return None
        d=self.date(index)
        if role==Qt.ItemDataRole.DisplayRole:return str(d.day())
        if role==Qt.ItemDataRole.AccessibleTextRole:return self.parent().locale().toString(d,"dddd d MMMM yyyy")
        if role==Qt.ItemDataRole.ToolTipRole:
            return "\n".join(self.parent().events(d)[:5]) or None


class Day(QStyledItemDelegate):
    def paint(self,p,option,index):
        c=self.parent()
        date=c.model.date(index)
        selected=date==c.date
        today=date==QDate.currentDate()
        hover=option.state & QStyle.StateFlag.State_MouseOver
        r=QRectF(option.rect)
        p.save()
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        p.setClipRect(r)
        p.setPen(Qt.PenStyle.NoPen)
        ink=c.palette().windowText().color()
        inactive=date.month()!=c.date.month()
        wide=c.full and r.height()>=47
        if wide:
            p.fillRect(r.adjusted(1,1,-1,-r.height()+2),QColor(ink.red(),ink.green(),ink.blue(),28))
        side=min(r.width()-4,r.height()-4,33 if c.full else 26)
        dot=QRectF(0,0,side,side)
        dot.moveCenter(r.center())
        if wide:dot.moveTop(3+r.top())
        if selected or hover:
            p.setBrush(QColor(CORAL) if selected else QColor(ink.red(),ink.green(),ink.blue(),32))
            k=0 if not selected else (1-c.progress)*3
            p.drawEllipse(dot.adjusted(k,k,-k,-k))
        f=p.font()
        f.setPixelSize(15 if c.full else 13)
        f.setWeight(QFont.Weight.DemiBold if selected or today else QFont.Weight.Medium)
        p.setFont(f)
        if inactive:ink.setAlpha(96)
        p.setPen(QColor("white") if selected else QColor(CORAL) if today else ink)
        p.drawText(dot,A,str(date.day()))
        events=c.events(date)
        if events:
            if wide and r.height()>55:
                f.setPixelSize(11)
                p.setFont(f)
                p.setPen(ink)
                p.drawText(r.adjusted(2,38,-2,-1),A,p.fontMetrics().elidedText(events[0],Qt.TextElideMode.ElideRight,int(r.width()-5)))
            else:
                p.setPen(Qt.PenStyle.NoPen)
                p.setBrush(QColor("#54a4ff"))
                count=min(3,len(events))
                for i in range(count):
                    p.drawEllipse(QRectF(r.center().x()+5*(i-(count-1)/2)-1.7,r.bottom()-4,3.4,3.4))
        p.restore()


class Dates(QTableView):
    def keyPressEvent(self,e):
        k=Qt.Key
        delta={k.Key_Left:-1,k.Key_Right:1,k.Key_Up:-7,k.Key_Down:7}
        c=self.month
        if e.key() in delta:c.setSelectedDate(c.date.addDays(delta[e.key()]))
        elif e.key()==k.Key_PageUp:c.advance(-1)
        elif e.key()==k.Key_PageDown:c.advance(1)
        elif e.key()==k.Key_Home:c.showToday()
        else:super().keyPressEvent(e)

    def wheelEvent(self,e):
        if e.angleDelta().y():self.month.advance(-1 if e.angleDelta().y()>0 else 1)
        e.accept()


class StripCalendar(QWidget):
    selectionChanged=pyqtSignal()
    def __init__(self,full=False):
        super().__init__()
        self.setLocale(QLocale("pt_PT"))
        self.setAccessibleName("Calendário Vetra")
        self.full=full
        self.date=QDate.currentDate()
        self.progress=1.
        self.book={}
        if not full:self.setFixedWidth(286)
        self.setMinimumHeight(218)
        layout=QVBoxLayout(self)
        layout.setContentsMargins(0,0,0,0)
        layout.setSpacing(2)
        top=QHBoxLayout();top.setSpacing(7)
        top.setContentsMargins(10,0,4,0)
        self.month=QLabel()
        self.month.setStyleSheet("font-weight:600;font-size:%dpx"%(25 if full else 16))
        self.year=QLabel()
        self.year.setStyleSheet("color:palette(placeholder-text);font-size:%dpx"%(22 if full else 15))
        top.addWidget(self.month)
        top.addWidget(self.year)
        top.addStretch()
        for direction,name,key,tip in [(-1,"prev","back","Mês anterior"),(1,"next","next","Mês seguinte")]:
            button=QToolButton()
            button.setObjectName("qt_calendar_"+name+"month")
            button.setFixedSize(28,28)
            button.setAccessibleName(tip)
            button.setToolTip(tip)
            button.setCursor(Qt.CursorShape.PointingHandCursor)
            button.setIconSize(QSize(16,16))
            button.setIcon(cached_icon(key,False,self.palette().windowText().color().name()))
            button.setProperty("symbol",key)
            button.clicked.connect(lambda _,n=direction:self.advance(n))
            button.setStyleSheet("QToolButton{padding:0;background:palette(alternate-base);border-radius:14px}QToolButton:hover{background:palette(midlight)}")
            top.addWidget(button)
        layout.addLayout(top)
        labels=QHBoxLayout()
        labels.setSpacing(0)
        for word in ("Seg","Ter","Qua","Qui","Sex","Sáb","Dom"):
            label=QLabel(word,alignment=A)
            label.setFixedHeight(29 if full else 22)
            label.setStyleSheet("font-size:11px;font-weight:600;color:palette(placeholder-text)")
            labels.addWidget(label,1)
        layout.addLayout(labels)
        self.model=Month(self)
        self.view=v=Dates()
        v.month=self
        v.setAccessibleName("Dias do mês")
        v.setMouseTracking(True)
        v.viewport().setCursor(Qt.CursorShape.PointingHandCursor)
        v.setStyleSheet("QTableView{background:transparent;selection-background-color:transparent;border:none;outline:0;padding:0;border-radius:0;}QTableView::item{border:none;background:transparent}")
        v.setShowGrid(False)
        v.setEditTriggers(QAbstractItemView.EditTrigger.NoEditTriggers)
        v.setSelectionMode(QAbstractItemView.SelectionMode.NoSelection)
        for h in (v.horizontalHeader(),v.verticalHeader()):
            h.hide()
            h.setMinimumSectionSize(1)
            h.setSectionResizeMode(QHeaderView.ResizeMode.Stretch)
        v.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        v.setVerticalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        self.model.start=self.date
        v.setModel(self.model)
        v.setItemDelegate(Day(self))
        v.clicked.connect(lambda i:self.setSelectedDate(self.model.date(i)))
        layout.addWidget(v,1)
        self.setFocusProxy(v)
        self.setSelectedDate(self.date,False)
        self.refresh()

    def firstDayOfWeek(self):return Qt.DayOfWeek.Monday
    def selectedDate(self):return self.date
    def showToday(self):self.setSelectedDate(QDate.currentDate())
    def yearShown(self):return self.date.year()
    def monthShown(self):return self.date.month()
    def advance(self,n):self.setSelectedDate(self.date.addMonths(n))
    def events(self,date):
        rows=self.book.get(date.toString("yyyy-MM-dd"))
        return [s for s in rows if isinstance(s,str)] if isinstance(rows,list) else []

    def refresh(self):
        value=read_json(STATE/"agenda.json",{})
        self.book=value if isinstance(value,dict) else {}
        for button in self.findChildren(QToolButton):
            if button.property("symbol"):
                button.setIcon(cached_icon(button.property("symbol"),False,self.palette().windowText().color().name()))
        self.view.viewport().update()

    def showEvent(self,event):
        self.refresh()
        super().showEvent(event)

    def setSelectedDate(self,date,animate=True):
        if not date.isValid() or not 1<=date.year()<=9999:return
        first=QDate(date.year(),date.month(),1)
        self.date=date
        self.month.setText(self.locale().monthName(date.month()).capitalize())
        self.year.setText(str(date.year()))
        self.model.beginResetModel()
        self.model.start=first.addDays(1-first.dayOfWeek())
        self.model.weeks=max(5,(first.dayOfWeek()-1+first.daysInMonth()+6)//7)
        self.model.endResetModel()
        offset=self.model.start.daysTo(date)
        self.view.setCurrentIndex(self.model.index(offset//7,offset%7))
        def frame(t):
            self.progress=t
            self.view.viewport().update()
        if animate and self.isVisible():tween(self,"_select",145,frame)
        else:frame(1.)
        self.selectionChanged.emit()
