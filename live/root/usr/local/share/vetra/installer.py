"""Vetra's offline, VM-only native installer. The GUI itself never runs as root."""
import json
from pathlib import Path
import sys
from PyQt6.QtCore import Qt, QProcess, QTimer, QEvent, QSize, QRectF, QRect
from PyQt6.QtGui import QPalette, QColor, QFont, QPainter, QPen
from PyQt6.QtWidgets import (QApplication,QCheckBox,QFrame,QHBoxLayout,QLabel,QLineEdit,QListWidget,
                             QListWidgetItem,QStyledItemDelegate,QStyle,QProgressBar,QPushButton,QScrollArea,QStackedWidget,QVBoxLayout,QWidget)
from window import Window, STYLE
from setup_seal import Seal
from art import icon
import theme
from install_worker import credentials, Refused

WORKER="/usr/local/sbin/vetra-install-worker"
STEPS=["Começar","Destino","Conta","Revisão","Instalação"]
PHASES=("A verificar que todo o disco está vazio","A preparar o disco virtual",
        "A copiar o sistema da ISO","A configurar a conta e a sessão",
        "A instalar o arranque BIOS e UEFI","Instalação concluída")

def button(text, fn):
    btn=QPushButton(text); btn.clicked.connect(lambda:fn()); return btn

def label(text, big=False):
    w=QLabel(text); w.setTextFormat(Qt.TextFormat.PlainText); w.setWordWrap(True)
    if big:
        w.setStyleSheet("font-size:20pt; font-weight:600;")
    return w

class VolumeRow(QStyledItemDelegate):
    """Draw both lines inside the full available row; Qt's icon-mode elision
    otherwise hid the second line even where a whole list viewport was empty."""
    def sizeHint(self,option,index):
        return QSize(240,58)
    def paint(self,painter,option,index):
        item=index.data(Qt.ItemDataRole.UserRole)
        if not isinstance(item,dict):return super().paint(painter,option,index)
        p=painter;p.save();p.setRenderHint(QPainter.RenderHint.Antialiasing)
        dark=option.palette.color(QPalette.ColorRole.Window).lightness()<128
        selected=bool(option.state & QStyle.StateFlag.State_Selected)
        r=QRectF(option.rect).adjusted(3,2,-3,-2)
        p.setPen(QPen(QColor('#76acfa' if dark else '#69a5e9'),1.1) if selected else Qt.PenStyle.NoPen)
        p.setBrush(QColor('#32435c' if dark else '#dcecff') if selected else Qt.BrushStyle.NoBrush);p.drawRoundedRect(r,8,8)
        x=int(r.left())+8;y=int(r.top())
        icon('install',True).paint(p,QRect(x,y+5,43,43));x+=52
        width=max(10,int(r.right())-x-5);align=Qt.AlignmentFlag.AlignLeft|Qt.AlignmentFlag.AlignVCenter
        f=QFont(option.font);f.setPixelSize(14);f.setWeight(QFont.Weight.DemiBold);p.setFont(f)
        p.setPen(QColor('#f5f6f7' if dark else '#202830'));p.drawText(QRect(x,y+3,width,23),align,item['device'])
        f.setPixelSize(12);f.setWeight(QFont.Weight.Normal);p.setFont(f);p.setPen(QColor('#cdd3da' if dark else '#3f5265'))
        p.drawText(QRect(x,y+26,width,20),align,f"{item['model']}  ·  {item['bytes']/1024**3:.1f} GiB")
        p.restore()

class Installer(Window):
    def __init__(self):
        super().__init__("Instalar o Vetra","install",910,620)
        self.setProperty("vetraPrivatePreview",True);self.setObjectName("installerWindow")
        self.proc=None;self.busy=False;self.finished_ok=False;self.disks=[];self.last_error="";self.raw=bytearray()
        self.on_close=lambda:not self.busy
        shell=QWidget();shell.setObjectName("installerShell")
        layout=QHBoxLayout(shell);layout.setContentsMargins(7,3,7,7);layout.setSpacing(0)
        self.rail=None
        right=QWidget();right.setObjectName("setupBody");layout.addWidget(right,3)
        v=QVBoxLayout(right);v.setContentsMargins(25,20,20,18);v.setSpacing(0);self.readLayout=v
        self.step_label=label("");self.step_label.setObjectName("setupStep");self.step_label.setAlignment(Qt.AlignmentFlag.AlignCenter);v.addWidget(self.step_label)
        v.addSpacing(4);self.steps=QStackedWidget();v.addWidget(self.steps,1)
        self.pages=[]
        for _ in STEPS:
            sc=QScrollArea();sc.setWidgetResizable(True);sc.setFrameShape(QFrame.Shape.NoFrame)
            sc.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
            sc.setObjectName("setupScroll");sc.viewport().setObjectName("setupViewport")
            inner=QWidget();inner.setObjectName("setupPage")
            lay=QVBoxLayout(inner);lay.setContentsMargins(0,0,2,2);lay.setSpacing(7)
            sc.setWidget(inner);self.steps.addWidget(sc);self.pages.append(lay)
        def named(text,key):
            w=label(text);w.setObjectName(key);return w
        def page(i,title,desc):
            heading=named(title,"setupHeading");lead=named(desc,"setupLead")
            heading.setAlignment(Qt.AlignmentFlag.AlignCenter);lead.setAlignment(Qt.AlignmentFlag.AlignCenter)
            if i in (0,1,4):
                seal=Seal();seal.setFixedSize(104,104);self.pages[i].addWidget(seal,0,Qt.AlignmentFlag.AlignHCenter)
                self.pages[i].addSpacing(4)
            self.pages[i].addWidget(heading);self.pages[i].addWidget(lead);self.pages[i].addSpacing(10)
            if i==4:self.runTitle,self.runLead=heading,lead
        def ruled(lay):
            ln=QFrame();ln.setObjectName("setupRule");ln.setFixedHeight(1);lay.addWidget(ln)
        def section(i,num,title,detail):
            row=QHBoxLayout();row.setContentsMargins(0,0,0,0);row.setSpacing(12)
            numw=named(num,"setupNumber");numw.setFixedWidth(20);row.addWidget(numw,0,Qt.AlignmentFlag.AlignTop)
            detailcol=QVBoxLayout();detailcol.setSpacing(3);detailcol.addWidget(named(title,"setupLabel"));detailcol.addWidget(named(detail,"setupDetail"))
            row.addLayout(detailcol,1);self.pages[i].addLayout(row)
        page(0,"Vetra OS","Para começar a instalação do Vetra OS num disco virtual, escolhe Continuar.")
        for text in ("Liga uma cópia vazia de Vetra-Instalar.vdi com a máquina virtual desligada.",
                     "O disco de dados fica intacto. A instalação funciona offline.",
                     "Português (Portugal)  ·  Teclado PT  ·  Europe/Lisbon"):
            w=named(text,"setupFine");w.setAlignment(Qt.AlignmentFlag.AlignCenter);self.pages[0].addWidget(w)
        page(1,"Destino da instalação","Escolhe um disco Vetra-Instalar vazio com pelo menos 12 GiB. Os teus outros discos não aparecem.")
        self.pages[1].addWidget(named("Discos disponíveis","setupLabel"))
        self.list=QListWidget();self.list.setAccessibleName("Discos virtuais de instalação");self.list.setMinimumHeight(116);self.list.setMaximumHeight(152)
        self.list.setViewMode(QListWidget.ViewMode.ListMode);self.list.setMovement(QListWidget.Movement.Static);self.list.setItemDelegate(VolumeRow(self.list))
        self.list.setIconSize(QSize(43,43));self.list.setTextElideMode(Qt.TextElideMode.ElideNone)
        self.list.setSpacing(4);self.list.setWordWrap(True)
        self.pages[1].addWidget(self.list)
        self.reload=button("Procurar novamente",self.refresh);self.reload.setObjectName("setupSecondary")
        self.pages[1].addWidget(self.reload,0,Qt.AlignmentFlag.AlignCenter)
        page(2,"Cria a tua conta","Usa esta conta para iniciar sessão no Vetra instalado.")
        self.user=QLineEdit();self.user.setPlaceholderText("Ex.: bruno");self.user.setMaxLength(31)
        self.pw=QLineEdit();self.again=QLineEdit()
        for f in (self.pw,self.again):f.setEchoMode(QLineEdit.EchoMode.Password);f.setMaxLength(128)
        self.pw.setPlaceholderText("Pelo menos 8 caracteres")
        for text,field in (("Nome de utilizador",self.user),("Palavra-passe",self.pw),("Repetir palavra-passe",self.again)):
            lab=named(text,"setupLabel");lab.setBuddy(field);field.setAccessibleName(text);self.pages[2].addWidget(lab);self.pages[2].addWidget(field)
        page(3,"Revê a instalação","Ainda não foi escrito nada. Confirma o destino antes de o reparticionar.")
        self.targetName=named("","setupTarget");self.pages[3].addWidget(self.targetName)
        self.plan=named("","setupDetail");self.plan.setTextInteractionFlags(Qt.TextInteractionFlag.TextSelectableByMouse|Qt.TextInteractionFlag.TextSelectableByKeyboard);self.pages[3].addWidget(self.plan)
        self.pages[3].addSpacing(2);ruled(self.pages[3]);self.pages[3].addSpacing(3)
        self.consent=QCheckBox("Confirmo que este é o disco dedicado.");self.pages[3].addWidget(self.consent)
        self.confirm_label=named("","setupLabel");self.pages[3].addWidget(self.confirm_label)
        self.confirm=QLineEdit();self.confirm_label.setBuddy(self.confirm);self.confirm.setAccessibleName("Confirmação exata do disco");self.pages[3].addWidget(self.confirm)
        page(4,"A instalar o Vetra","Mantém a máquina virtual ligada. Vais poder arrancar pelo disco assim que a instalação terminar.")
        self.progress=QProgressBar();self.progress.setTextVisible(False);self.progress.setAccessibleName("Progresso da instalação");self.pages[4].addWidget(self.progress)
        self.status=named("","setupDetail");self.pages[4].addWidget(self.status)
        self.pages[4].addSpacing(6);ruled(self.pages[4]);self.pages[4].addSpacing(5)
        self.phaseList=[]
        for name in ("Verificar o destino","Preparar as partições","Copiar o Vetra OS","Configurar a conta","Instalar o arranque"):
            w=named(name,"setupDetail");self.phaseList.append((w,name));self.pages[4].addWidget(w)
        self.noteStage("")
        for lay in self.pages:lay.addStretch()
        self.notice=named("","setupNotice");self.notice.setAccessibleName("Estado do instalador");self.notice.setMinimumHeight(28);v.addWidget(self.notice)
        v.addSpacing(7)
        foot=QHBoxLayout();foot.setContentsMargins(0,0,0,0);self.back=button("Voltar",self.previous);self.next=button("Continuar",self.advance)
        self.back.setObjectName("setupSecondary");self.next.setObjectName("setupPrimary")
        foot.addStretch();foot.addWidget(self.back);foot.addWidget(self.next);foot.addStretch();v.addLayout(foot)
        self.uiShell=shell;self.installPalette()
        self.content(shell)
        self.list.currentRowChanged.connect(self.selection_change)
        for f in (self.user,self.pw,self.again,self.confirm): f.textChanged.connect(self.update_buttons)
        self.consent.toggled.connect(self.update_buttons)
        self.change(0)

    def update_buttons(self,*_):
        i=self.steps.currentIndex()
        self.back.setVisible(0<i<4);self.next.setText(("Continuar","Continuar","Rever instalação","Instalar","Fechar")[i])
        enabled=not self.busy
        if i==1: enabled=enabled and self.selected() is not None
        if i==2: enabled=enabled and bool(self.user.text() and self.pw.text() and self.again.text())
        if i==3: enabled=enabled and bool(self.consent.isChecked() and self.selected() and self.confirm.text()==self.selected()["confirm"])
        if i==4: enabled=not self.busy
        self.next.setEnabled(enabled)

    def selection_change(self,*_):
        self.update_buttons()
        if self.steps.currentIndex()!=1 or self.busy or self.proc:return
        d=self.selected()
        if d:
            ident=str(d.get("id",""))
            self.notice.setText(f"Destino selecionado: {d['device']}");self.notice.setToolTip(ident)
        elif self.disks:self.notice.setText("Seleciona um destino para continuar.")

    def selected(self):
        row=self.list.currentRow()
        return self.disks[row] if 0<=row<len(self.disks) else None

    def change(self,i):
        self.steps.setCurrentIndex(i);self.condenseStepLabel(i)
        self.notice.clear();self.notice.setToolTip("")
        if i==1:self.refresh()
        if i==3:
            d=self.selected();self.confirm.clear();self.consent.setChecked(False)
            self.targetName.setText(f"{d['device']}   ·   {d['model']}   ·   {d['bytes']/1024**3:.1f} GiB")
            self.plan.setText(f"ID do disco: {d.get('id','Indisponível')}\nGPT  ·  BIOS / EFI (512 MiB)  ·  ext4\nConta: {self.user.text()}   ·   Sem Secure Boot")
            self.confirm_label.setText("Escreve exatamente: "+d["confirm"])
        self.update_buttons()
        focus=(self.next,self.reload,self.user,self.consent,self.status)[i];QTimer.singleShot(0,focus.setFocus)

    def noteStage(self,text):
        if text:self.status.setText(text)
        i=PHASES.index(text) if text in PHASES else -1
        for n,(w,name) in enumerate(self.phaseList):
            w.setText(("✓    " if n<i else "●    " if n==i else "·     ")+name)
            w.setAccessibleName(name+(" · concluído" if n<i else " · em curso" if n==i else " · por fazer"))
            w.setStyleSheet("font-weight:600;" if i==n else "")

    def installPalette(self):
        dark=QApplication.palette().color(QPalette.ColorRole.Window).lightness()<128
        self.paletteDark=dark
        fg,muted,sub,rule,field,base,hover,focus=(
            ("#f6f7f8","#bac0c8","#abb6c1","#46505b","#24282e","#1d2025","#373e47","#89bfff") if dark else
            ("#242932","#515d6a","#526071","#cdd3da","#ffffff","#fafbfc","#e7ecf2","#2467ae"))
        dim,dimfg=("#302e36","#aaa4b2") if dark else ("#e0dce5","#625d6b")
        self.setStyleSheet(f"QMainWindow#installerWindow {{background:{base};}}")
        self.uiShell.setStyleSheet(f"""
            QWidget#setupPage,QWidget#setupBody,QWidget#setupViewport,QScrollArea#setupScroll {{background:{base};border:none;}}
            QWidget#setupBody {{border:0;}}
            QLabel#setupHeading {{color:{fg};font-size:26px;font-weight:650;padding:0;}}
            QLabel#setupLead {{color:{muted};font-size:14px;}}
            QLabel#setupStep {{color:{sub};font-size:11px;font-weight:500;}}
            QLabel#setupTarget {{color:{fg};font-size:17px;font-weight:600;}}
            QLabel#setupLabel {{color:{fg};font-size:13px;font-weight:600;}}
            QLabel#setupFine,QLabel#setupNumber {{color:{sub};font-size:11px;}}
            QLabel#setupDetail,QLabel#setupNotice {{color:{muted};font-size:13px;}}
            QLabel#setupPlan {{color:{fg};font-size:13px;background:{field};border:1px solid {rule};border-radius:8px;padding:10px;}}
            QFrame#setupRule {{background:{rule};border:none;}}
            QLineEdit,QListWidget {{color:{fg};background:{field};padding:8px;border:1px solid {rule};border-radius:8px;}}
            QLineEdit:focus,QListWidget:focus,QCheckBox:focus {{border:1px solid {focus};}}
            QCheckBox {{font-size:12px;color:{fg};padding:4px 1px;border:1px solid transparent;}}
            QPushButton#setupPrimary {{font-weight:600;color:white;background:#1675ee;padding:6px 15px;border:1px solid transparent;border-radius:8px;}}
            QPushButton#setupPrimary:hover {{background:#194e9a;border-color:{focus};}}
            QPushButton#setupPrimary:focus {{border:1px solid {focus};}}
            QPushButton#setupPrimary:disabled {{background:{dim};color:{dimfg};border:1px solid {rule};}}
            QPushButton#setupSecondary {{background:transparent;color:{muted};border:1px solid {rule};border-radius:8px;padding:7px 12px;}}
            QPushButton#setupSecondary:hover {{color:{fg};background:{hover};}}
            QPushButton#setupSecondary:focus {{border-color:{focus};}}
            QProgressBar {{border:0;background:{rule};border-radius:4px;max-height:8px;min-height:8px;}}
            QProgressBar::chunk {{background:{focus};border-radius:4px;}}
        """)

    def changeEvent(self,e):
        super().changeEvent(e)
        if e.type() in (QEvent.Type.ApplicationPaletteChange,QEvent.Type.PaletteChange) and hasattr(self,"uiShell"):
            if getattr(self,"paletteDark",None)!=(QApplication.palette().color(QPalette.ColorRole.Window).lightness()<128):
                self.installPalette()

    def condenseStepLabel(self,i):
        category=("INSTALAÇÃO LOCAL","ARMAZENAMENTO","IDENTIDADE","CONFIRMAÇÃO","SISTEMA")[i]
        self.step_label.setText("" if i==0 else f"{STEPS[i]}   ·   {i+1} de 5")
        self.step_label.setVisible(i!=0)

    def resizeEvent(self,e):
        super().resizeEvent(e)
        if hasattr(self,"rail"):
            small=self.width()<670 or self.height()<400
            self.condenseStepLabel(max(0,self.steps.currentIndex()))
            edge=max(14,min(125,(self.width()-480)//2))
            self.readLayout.setContentsMargins(edge,5 if small else 22,edge,10 if small else 22)

    def previous(self):
        if not self.busy and self.steps.currentIndex() in (1,2,3): self.change(self.steps.currentIndex()-1)

    def advance(self):
        if not self.next.isEnabled():return
        i=self.steps.currentIndex()
        if i==2:
            try: credentials(self.user.text(),self.pw.text())
            except Refused as e:self.notice.setText(str(e));return
            if self.pw.text()!=self.again.text():self.notice.setText("As palavras-passe não coincidem.");self.again.setFocus();return
        if i==3:
            data=dict(self.selected(),username=self.user.text(),password=self.pw.text())
            self.change(4);self.start_job("apply",data);self.pw.clear();self.again.clear();return
        if i==4:self.close();return
        self.change(i+1)

    def refresh(self):
        if self.proc:return
        self.disks=[];self.list.clear();self.start_job("list")

    def start_job(self,mode,request=None):
        self.mode=mode;self.raw=bytearray();self.last_error="";self.busy=True
        self.update_buttons();self.back.setEnabled(False);self.reload.setEnabled(False)
        self.notice.setText("A verificar os discos…" if mode=="list" else "")
        if mode=="apply":self.progress.setRange(0,0);self.status.setText("A verificar a confirmação…")
        self.proc=QProcess(self)
        self.proc.readyReadStandardOutput.connect(self.receive)
        self.proc.finished.connect(self.ended);self.proc.errorOccurred.connect(self.process_error)
        self.proc.setProgram("/usr/bin/sudo");self.proc.setArguments(["-n",WORKER,mode]);self.proc.start()
        if request:self.proc.write((json.dumps(request)+"\n").encode())
        self.proc.closeWriteChannel()

    def process_error(self,error):
        if error==QProcess.ProcessError.FailedToStart:
            self.last_error="O serviço de instalação não está disponível nesta sessão.";self.ended(1,None)

    def receive(self):
        if not self.proc:return
        self.raw.extend(bytes(self.proc.readAllStandardOutput()))
        while b"\n" in self.raw:
            line,_,self.raw=self.raw.partition(b"\n")
            try: msg=json.loads(line)
            except ValueError:continue
            if isinstance(msg,list) and self.mode=="list":self.disks=msg
            elif isinstance(msg,dict) and msg.get("error"):self.last_error=msg["error"]
            elif isinstance(msg,dict) and msg.get("stage"):self.noteStage(msg["stage"])

    def ended(self,code,_status):
        if not self.proc:return
        self.receive();self.proc.deleteLater();self.proc=None;self.busy=False
        if self.mode=="list":
            if code:self.notice.setText(self.last_error or "O instalador só está disponível na sessão Live.")
            else:
                for d in self.disks:
                    item=QListWidgetItem(icon("install",True),f"{d['device']}\n{d['bytes']/1024**3:.1f} GiB")
                    item.setData(Qt.ItemDataRole.UserRole,dict(d))
                    desc=f"{d['device']} · {d['model']} · {d['bytes']/1024**3:.1f} GiB · ID: {d.get('id','')}"
                    item.setData(Qt.ItemDataRole.AccessibleTextRole,desc);item.setToolTip(desc)
                    item.setTextAlignment(Qt.AlignmentFlag.AlignCenter);self.list.addItem(item)
                self.list.setCurrentRow(-1)
                self.notice.setText("Seleciona um destino para continuar." if self.disks else "Nenhum destino seguro. Liga uma cópia nova do Vetra-Instalar.vdi e volta a procurar.")
        else:
            self.progress.setRange(0,1);self.progress.setValue(int(code==0))
            self.runTitle.setText("O Vetra está instalado" if code==0 else "A instalação não terminou")
            self.runLead.setText("O disco virtual está pronto a arrancar." if code==0 else "Não arranques pelo disco de destino.")
            if code==0:self.noteStage(PHASES[-1])
            self.status.setText("Concluído. Desliga a VM, retira a ISO e arranca pelo disco instalado." if code==0
                else (self.last_error or "A instalação não terminou.")+" Não arranques por este disco. Usa uma cópia nova do disco de instalação para tentar de novo.")
        self.back.setEnabled(True);self.reload.setEnabled(True);self.update_buttons()

def main():
    app=QApplication(sys.argv);app.setStyle("Fusion");theme.apply(app,STYLE)
    win=Installer();win.show();return app.exec()
if __name__=="__main__":sys.exit(main())
