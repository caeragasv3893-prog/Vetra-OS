"""Small native peripherals belonging to the LightDM seat, not the user desktop."""
import json
from pathlib import Path
from PyQt6.QtCore import Qt,QProcess,QTimer,QPoint,QRectF,QPointF
from PyQt6.QtGui import QPainter,QPainterPath,QPen,QColor
from PyQt6.QtWidgets import QPushButton,QMenu,QDialog,QLabel,QHBoxLayout,QVBoxLayout

class OptionProbe:
    def __init__(self,parent):
        self.parent=parent;self.jobs=set()
    def request(self,args,fn):
        p=QProcess(self.parent);self.jobs.add(p);finished=False
        def done(*_):
            nonlocal finished
            if finished:return
            finished=True;self.jobs.discard(p)
            try:
                raw=bytes(p.readAllStandardOutput())
                obj=json.loads(raw) if len(raw)<8000 else {}
                if not isinstance(obj,dict):obj={}
            except (ValueError,TypeError):obj={}
            try:fn(obj)
            finally:p.deleteLater()
        p.errorOccurred.connect(lambda *_:done() if p.state()==QProcess.ProcessState.NotRunning else None)
        p.finished.connect(done)
        timer=QTimer(p);timer.setSingleShot(True);timer.timeout.connect(lambda:p.kill() if p.state()!=QProcess.ProcessState.NotRunning else None)
        p.start("/usr/bin/python3",["-I",str(Path(__file__).with_name("seat_options.py")),*args])
        timer.start(8000)
    def close(self):
        for p in list(self.jobs):
            p.kill();p.waitForFinished(180)

class UtilityButton(QPushButton):
    def __init__(self,role,parent):
        super().__init__(parent);self.role=role
        self.setFixedSize(63 if role=="keyboard" else 40,40)
    def paintEvent(self,_):
        p=QPainter(self);p.setRenderHint(QPainter.RenderHint.Antialiasing)
        line=QPen(QColor("#eaf0f6"),1.5,Qt.PenStyle.SolidLine,Qt.PenCapStyle.RoundCap,Qt.PenJoinStyle.RoundJoin)
        p.setPen(line);p.setBrush(Qt.BrushStyle.NoBrush)
        if self.hasFocus() or self.underMouse():
            p.setBrush(QColor(21,27,35,180));p.drawRoundedRect(QRectF(self.rect()).adjusted(2,2,-2,-2),10,10)
            p.setBrush(Qt.BrushStyle.NoBrush)
        if self.role=="keyboard":
            p.drawRoundedRect(QRectF(6,14,17,12),2.5,2.5)
            for x in (10,14,18):p.drawPoint(QPointF(x,18))
            p.drawLine(QPointF(11,22),QPointF(18,22))
            f=self.font();f.setPixelSize(12);f.setWeight(f.Weight.DemiBold);p.setFont(f)
            p.drawText(QRectF(28,0,self.width()-29,self.height()),Qt.AlignmentFlag.AlignVCenter|Qt.AlignmentFlag.AlignLeft,self.text())
        else:
            p.drawArc(QRectF(12.5,13,15,15),128*16,284*16)
            p.drawLine(QPointF(20,10.5),QPointF(20,19))

class SeatControls:
    def __init__(self,gate,provider):
        self.gate=gate;self.provider=provider;self.menu=None;self.confirm=None
        self.state={};self.pending=False
        self.keyboard=UtilityButton("keyboard",gate);self.power=UtilityButton("power",gate)
        self.keyboard.setAccessibleName("Disposição do teclado");self.power.setAccessibleName("Energia")
        self.power.setToolTip("Energia");self.keyboard.hide();self.power.hide()
        self.keyboard.clicked.connect(lambda:self.pop(False));self.power.clicked.connect(lambda:self.pop(True))
        if provider is not None:QTimer.singleShot(0,self.refresh)
    def refresh(self):
        if self.provider is not None:self.provider.request(["inspect"],self.updated)
    def updated(self,res):
        self.state=res if res.get("ok") else {}
        layouts={a:b for a,b in self.state.get("choices",[]) if isinstance(a,str) and isinstance(b,str)}
        key=self.state.get("current","")
        shown=key in layouts
        self.keyboard.setVisible(shown)
        if shown:
            self.keyboard.setText(key.split("\t")[0].split("(")[0].upper()[:3])
            self.keyboard.setToolTip("Disposição do teclado: "+layouts[key])
        self.power.setVisible(not self.gate.locked and any(a in ("restart","shutdown") for a in self.state.get("power",[])))
        self.position()
    def position(self):
        g=self.gate;i=max(16,min(35,min(g.width(),g.height())//20))
        x=g.width()-i;y=max(6,i//3)
        for button in (self.power,g.appearance_button,self.keyboard,g.motion_toggle):
            if button.isHidden():continue
            x-=button.width();button.move(x,y);x-=5
    def pop(self,is_power):
        if self.pending:return
        g=self.gate;b=self.power if is_power else self.keyboard
        if b.isHidden():return
        menu=QMenu(g);self.menu=menu;menu.setAttribute(Qt.WidgetAttribute.WA_DeleteOnClose)
        menu.setStyleSheet("QMenu{background:#1b222c;color:#f4f6fb;border:1px solid #49515d;padding:5px;border-radius:8px}QMenu::item{padding:8px 13px;border-radius:5px}QMenu::item:selected{background:#3a4655}")
        if is_power:
            for a,title in (("restart","Reiniciar…"),("shutdown","Desligar…")):
                if a in self.state.get("power",[]):menu.addAction(title).triggered.connect(lambda checked=False,v=a:self.ask(v))
        else:
            for key,title in self.state.get("choices",[]):
                action=menu.addAction(title);action.setCheckable(True);action.setChecked(key==self.state.get("current"))
                action.triggered.connect(lambda checked=False,v=key:self.change(v))
        s=menu.sizeHint()
        pos=b.mapToGlobal(QPoint(b.width()-s.width(),b.height()+4));menu.popup(pos)
    def change(self,key):
        if not self.provider or key not in dict(self.state.get("choices",[])):return
        self.pending=True
        def after(result):
            self.pending=False
            if not result.get("ok"):self.gate.feedback("Não foi possível aplicar a disposição do teclado.")
            self.refresh()
            if self.gate.entry.isEnabled():self.gate.entry.setFocus()
        self.provider.request(["layout",key],after)
    def ask(self,action):
        if self.gate.locked or self.pending or self.confirm or action not in self.state.get("power",[]):return
        d=QDialog(self.gate,Qt.WindowType.Dialog|Qt.WindowType.FramelessWindowHint)
        self.confirm=d
        title="Reiniciar o computador?" if action=="restart" else "Desligar o computador?"
        d.setWindowTitle(title);d.setWindowModality(Qt.WindowModality.WindowModal)
        d.setStyleSheet("QDialog{background:#1b212a;border:1px solid #67707c;border-radius:14px}QLabel{color:#f3f5f8}QPushButton{background:#303945;border:1px solid #606b79;color:#f3f6fa;padding:7px 13px;border-radius:6px}QPushButton:focus{border:2px solid #dfeaf5}")
        box=QVBoxLayout(d);box.setContentsMargins(23,20,23,17);box.setSpacing(12)
        head=QLabel(title);head.setStyleSheet("font-size:20px; font-weight:550;")
        box.addWidget(head)
        hint=QLabel("As sessões abertas podem perder trabalho não guardado.");hint.setWordWrap(True);box.addWidget(hint)
        row=QHBoxLayout();row.addStretch();cancel=QPushButton("Cancelar");go=QPushButton("Reiniciar" if action=="restart" else "Desligar")
        cancel.clicked.connect(d.reject);go.clicked.connect(d.accept);row.addWidget(cancel);row.addWidget(go);box.addLayout(row)
        cancel.setDefault(True);go.setAutoDefault(False);d.adjustSize();d.resize(min(368,self.gate.width()-28),d.sizeHint().height())
        center=self.gate.mapToGlobal(self.gate.rect().center());d.move(center.x()-d.width()//2,center.y()-d.height()//2)
        def completed(result):
            self.confirm=None;d.deleteLater()
            if result!=QDialog.DialogCode.Accepted:
                if self.gate.entry.isEnabled():self.gate.entry.setFocus()
                return
            self.pending=True
            def after(res):
                self.pending=False
                if not res.get("ok"):self.gate.feedback("O serviço de energia recusou o pedido.")
                self.refresh()
            self.provider.request(["power",action],after)
        d.finished.connect(completed);d.open();cancel.setFocus()
