"""Settings workspace. Pages are loaded on demand, without blocking the Qt loop."""
import json
import os
from pathlib import Path
import select
import subprocess as sp
import sys
import time
from PyQt6.QtCore import Qt, QProcess, QTimer, QSize, QSignalBlocker, QRectF
from PyQt6.QtGui import QPixmap, QPainter, QColor, QPen
from PyQt6.QtWidgets import (QWidget,QFrame,QVBoxLayout,QHBoxLayout,QLabel,QPushButton,QListWidget,
    QListWidgetItem,QScrollArea,QStackedWidget,QComboBox,QSlider,QCheckBox,QFileDialog,QInputDialog,
    QLineEdit,QMessageBox,QApplication,QSizePolicy)
from native_chrome import SIDE_WIDTH
from hardware_visual import Preview, NavItem, ValuePicker, colors as settings_colors
from art import icon
import data

HELPER=str(Path(__file__).with_name("hardware.py"))

def text(s,style="muted"):
    w=QLabel(s);w.setWordWrap(True);w.setTextFormat(Qt.TextFormat.PlainText);w.setObjectName(style);return w

def btn(s,fn,primary=False):
    from finder_controls import GlassButton
    w=GlassButton(s);w.setProperty("glassAction",True);w.setCursor(Qt.CursorShape.PointingHandCursor)
    if primary:
        w.setObjectName("primary")
        w.setStyleSheet("QPushButton#primary:disabled {background:palette(alternate-base);color:palette(placeholder-text);}")
    w.clicked.connect(lambda:fn())
    return w

class Agent:
    def __init__(self,parent):
        self.parent=parent;self.jobs=set()
    def send(self,key,payload,callback):
        proc=QProcess(self.parent);self.jobs.add(proc)
        timer=QTimer(proc);timer.setSingleShot(True)
        def finish(*_):
            if proc not in self.jobs:return
            self.jobs.remove(proc);timer.stop()
            try: result=json.loads(bytes(proc.readAllStandardOutput()))
            except (ValueError,TypeError):result={"ok":False,"error":"O serviço não respondeu."}
            proc.deleteLater();callback(result)
        proc.finished.connect(finish)
        proc.errorOccurred.connect(lambda e:finish() if e==QProcess.ProcessError.FailedToStart else None)
        timer.timeout.connect(proc.kill);timer.start(45000 if key=="connect" else 25000 if key in ("bt-scan","bt-link") else 14000)
        proc.start(sys.executable,[HELPER,key])
        proc.write(json.dumps(payload).encode());proc.closeWriteChannel()

titles=[("display","Ecrã","display"),("wall","Personalização","photos"),("sound","Som","audio"),
        ("net","Rede","net"),("bluetooth","Bluetooth","devices"),("energy","Energia","power"),
        ("access","Acessibilidade","user"),("system","Sistema","settings")]

class Page(QWidget):
    def __init__(self,title,summary):
        super().__init__()
        self.setObjectName("settingsPage")
        self.b=QVBoxLayout(self);self.b.setContentsMargins(20,8,16,12);self.b.setSpacing(9)
        self.titleLabel=text(title,"settingsTitle");self.header=QHBoxLayout();self.header.setSpacing(8);self.header.addStretch();self.header.addWidget(self.titleLabel);self.b.addLayout(self.header)
        self.lead=text(summary,"settingsLead");self.b.addWidget(self.lead)
        self.controls=QFrame();self.controls.setObjectName("settingsGroup")
        self.body=QVBoxLayout(self.controls);self.body.setContentsMargins(12,6,12,6);self.body.setSpacing(6)
        self.b.addWidget(self.controls)
        self.msg=text("","hint");self.b.addWidget(self.msg);self.b.addStretch()
        self.reader=None;self.handler=None;self.serial=0;self.mutating=False
    def add(self,w):self.body.addWidget(w);return w
    def actions(self,*items):
        r=QHBoxLayout();r.setSpacing(8)
        for i in items:r.addWidget(i)
        r.addStretch();self.body.addLayout(r)
    def line(self,title,widget):
        r=QHBoxLayout();r.setSpacing(14)
        lab=text(title,"heading");lab.setBuddy(widget)
        if not widget.accessibleName():widget.setAccessibleName(title)
        lab.setFixedWidth(102);r.addWidget(lab);r.addWidget(widget,1);self.body.addLayout(r)
    def bind(self,key,fn):
        self.reader=key;self.handler=fn
    def refresh(self,io,read=None,payload=None):
        if not self.reader or self.mutating:return
        self.serial+=1;n=self.serial
        self.msg.setText("A procurar equipamentos próximos…" if read=="bt-scan" else "A procurar dispositivos…" if not self.property("seen") else "A atualizar…")
        self.controls.setDisabled(True)
        def finish(v):
            if n!=self.serial:return
            self.setProperty("seen",True)
            self.controls.setEnabled(True);self.msg.setText("" if v["ok"] else v["error"])
            self.handler(v["data"] if v["ok"] else None)
        io.send(read or self.reader,payload or {},finish)
    def act(self,io,key,p,success=None):
        if self.mutating:return
        self.serial+=1;self.mutating=True;self.controls.setDisabled(True)
        self.msg.setText("A ligar à rede…" if key=="connect" else "A aplicar…")
        def done(v):
            self.mutating=False;self.controls.setEnabled(True)
            if v.get("ok"):self.refresh(io)
            else:
                self.msg.setText(v.get("error","O pedido não foi concluído."))
                # Revert optimistic widgets and re-read actual state without hiding the failure.
                err=self.msg.text()
                n=self.serial
                def checked(result):
                    if n!=self.serial:return
                    self.handler(result.get("data") if result.get("ok") else None)
                    self.msg.setText(err)
                self.controls.setEnabled(False)
                def checked_done(result):
                    if n!=self.serial:return
                    self.controls.setEnabled(True);checked(result)
                io.send(self.reader,{},checked_done)
            if success:success(v.get("ok",False))
        io.send(key,p,done)

def combo_set(widget,entries,selected=None):
    with QSignalBlocker(widget):
        widget.clear()
        for title,item in entries:widget.addItem(title,item)
        idx=widget.findData(selected)
        if idx>=0:widget.setCurrentIndex(idx)
        widget.setEnabled(bool(entries))

def scale(ui,low,high,oncommit):
    """Update value while dragging, commit on release or after keyboard settles."""
    s=QSlider(Qt.Orientation.Horizontal);s.setRange(low,high);s.setMinimumWidth(75)
    percentage=text("—","heading");percentage.setAlignment(Qt.AlignmentFlag.AlignRight|Qt.AlignmentFlag.AlignVCenter)
    wrapper=QWidget();r=QHBoxLayout(wrapper);r.setContentsMargins(0,0,0,0);r.setSpacing(8);r.addWidget(s,1);r.addWidget(percentage)
    hold=QTimer(s);hold.setInterval(260);hold.setSingleShot(True);hold.timeout.connect(lambda:oncommit(s.value()))
    def changed(v):
        percentage.setText(f"{v}%")
        if not s.isSliderDown():hold.start()
    s.valueChanged.connect(changed);s.sliderReleased.connect(lambda:hold.start(40))
    def set_value(v):
        hold.stop()
        with QSignalBlocker(s):
            s.setEnabled(v is not None)
            if v is not None:s.setValue(v)
        percentage.setText("—" if v is None else f"{v}%")
    ui.line("Brilho" if low==5 else "Volume",wrapper);s.setAccessibleName("Brilho" if low==5 else "Volume")
    return set_value

class SettingSwitch(QCheckBox):
    """Native accessible check state, with a large row target and separate description."""
    def __init__(self,title,description):
        super().__init__(title)
        self.description=description
        self.setAccessibleName(title);self.setAccessibleDescription(description)
        self.setMinimumHeight(48);self.setCursor(Qt.CursorShape.PointingHandCursor)
        self.setSizePolicy(QSizePolicy.Policy.Expanding,QSizePolicy.Policy.Fixed)

    def hitButton(self,point):return self.rect().contains(point)

    def paintEvent(self,event):
        import theme
        bg,base,fg,hover,tint,_,muted=theme.colors()
        p=QPainter(self);p.setRenderHint(QPainter.RenderHint.Antialiasing)
        r=QRectF(self.rect()).adjusted(1.0,1.0,-1.0,-1.0)
        if self.hasFocus() or self.underMouse():
            p.setPen(QPen(QColor(fg),1.5) if self.hasFocus() and self.window().testAttribute(Qt.WidgetAttribute.WA_KeyboardFocusChange) else Qt.PenStyle.NoPen)
            p.setBrush(QColor(hover));p.drawRoundedRect(r,8,8)
        # Row spacing and the switch convey the group; no ruled stack of settings.
        large=bool(data.prefs().get("large"));f=p.font();f.setPixelSize(16 if large else 14);f.setWeight(f.Weight.Normal);p.setFont(f);p.setPen(QColor(fg))
        p.drawText(r.adjusted(6,1,-57,-22),Qt.AlignmentFlag.AlignVCenter,
                   p.fontMetrics().elidedText(self.text(),Qt.TextElideMode.ElideRight,max(1,int(r.width()-72))))
        f.setWeight(f.Weight.Normal);f.setPixelSize(14 if large else 12);p.setFont(f);p.setPen(QColor(muted))
        p.drawText(r.adjusted(6,21,-57,-3),Qt.AlignmentFlag.AlignVCenter,
                   p.fontMetrics().elidedText(self.description,Qt.TextElideMode.ElideRight,max(1,int(r.width()-72))))
        tr=QRectF(r.right()-45,r.center().y()-8.5,31,17)
        from PyQt6.QtGui import QLinearGradient
        from surface_optics import curve,light
        if self.isChecked():track=QColor(theme.colors()[5])
        else:track=QColor("#535358" if QColor(bg).lightness()<128 else "#d7d7da")
        grad=QLinearGradient(tr.topLeft(),tr.bottomLeft());grad.setColorAt(0,track.darker(107));grad.setColorAt(1,track.lighter(105))
        p.fillPath(curve(tr,8.5),grad);p.strokePath(curve(tr,8.5),QPen(light(fg,180 if bg=="#000000" else 0),.65))
        thumb=QRectF(tr.x()+(15.5 if self.isChecked() else 2),tr.y()+1.8,13.4,13.4)
        p.setPen(Qt.PenStyle.NoPen);p.setBrush(light("#000000",30));p.drawEllipse(thumb.translated(0,.7))
        shine=QLinearGradient(thumb.topLeft(),thumb.bottomLeft());shine.setColorAt(0,QColor("#ffffff"));shine.setColorAt(1,QColor("#f4f4f5"))
        p.setBrush(shine);p.setPen(QPen(light("#ffffff",150),.6));p.drawEllipse(thumb)
        p.end()


class Workspace(QWidget):
    def __init__(self,section="",io=None):
        super().__init__()
        self.io=io or Agent(self); self.pages={};self.guard=None
        self.setObjectName("settingsStudio");self._skin=None
        main=QHBoxLayout(self);main.setContentsMargins(0,0,0,0);main.setSpacing(0)
        self.rail=QFrame();self.rail.setObjectName("settingsRail");self.rail.setFixedWidth(170)
        rail=QVBoxLayout(self.rail);rail.setContentsMargins(8,10,8,10);rail.setSpacing(7)
        self.find=QLineEdit();self.find.setObjectName("settingsFilter");self.find.setPlaceholderText("Pesquisar")
        self.find.setAccessibleName("Filtrar categorias de definições");self.find.setClearButtonEnabled(True)
        self.find.addAction(icon("search"),QLineEdit.ActionPosition.LeadingPosition);rail.addWidget(self.find)
        self.railLabel=text("Definições","railCaption");self.railLabel.hide()
        import pwd
        try:
            account=pwd.getpwuid(os.getuid());username=account.pw_gecos.split(",")[0] or account.pw_name
        except (KeyError,AttributeError):username=Path.home().name
        profile=QWidget();pr=QHBoxLayout(profile);pr.setContentsMargins(4,4,0,8);pr.setSpacing(7)
        badge=QLabel((username or "V")[0].upper());badge.setFixedSize(30,30);badge.setAlignment(Qt.AlignmentFlag.AlignCenter)
        badge.setStyleSheet("background:#5277a4;color:white;font-size:12pt;font-weight:600;border-radius:15px;")
        pr.addWidget(badge);bio=QVBoxLayout();bio.setSpacing(0);name=text(username,"heading");bio.addWidget(name)
        bio.addWidget(text("Conta local","hint"));pr.addLayout(bio);pr.addStretch();rail.addWidget(profile)
        self.profile=profile;self.history=[];self.historyPos=-1;self.inHistory=False;self.navCapsule=None
        self.nav=QListWidget();self.nav.setObjectName("settingsNav");self.nav.setItemDelegate(NavItem(self.nav))
        self.nav.setMouseTracking(True);self.nav.setAccessibleName("Categorias de definições");self.nav.setIconSize(QSize(18,18))
        self.nav.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff);rail.addWidget(self.nav,1)
        self.empty=text("Sem categorias correspondentes.","hint");rail.addWidget(self.empty);self.empty.hide()
        self.stack=QStackedWidget();main.addWidget(self.rail)
        pane=QVBoxLayout();pane.setContentsMargins(0,0,0,0);pane.setSpacing(0)
        self.compactNav=ValuePicker();self.compactNav.setAccessibleName("Categoria de definições")
        self.compactNav.setSizePolicy(QSizePolicy.Policy.Preferred,QSizePolicy.Policy.Fixed)
        pane.addWidget(self.compactNav,0,Qt.AlignmentFlag.AlignLeft);pane.addWidget(self.stack,1)
        main.addLayout(pane,1);self.compactNav.hide()
        for key,title,image in titles:
            item=QListWidgetItem(icon(image),title);item.setData(Qt.ItemDataRole.UserRole,image);item.setToolTip(title);self.nav.addItem(item)
            self.compactNav.addItem(icon(image),title)
            page=getattr(self,key)();content=QScrollArea();content.setWidgetResizable(True)
            content.setFrameShape(QFrame.Shape.NoFrame);content.setWidget(page)
            self.pages[key]=page;self.stack.addWidget(content)
            if page.reader:
                reload=btn("Atualizar",lambda page=page:page.refresh(self.io))
                reload.setText("");reload.setAccessibleName("Atualizar");reload.setObjectName("settingsRefresh")
                reload.setToolTip("Atualizar estado do dispositivo");reload.setIcon(icon("updates"));reload.setFixedSize(32,32)
                page.header.addWidget(reload,0,Qt.AlignmentFlag.AlignVCenter)
        def switch(i):
            if i<0:return
            if not self.inHistory and (not self.history or self.history[self.historyPos]!=i):
                self.history=self.history[:self.historyPos+1]+[i];self.historyPos=len(self.history)-1
            self.stack.setCurrentIndex(i);self.syncCaption()
            with QSignalBlocker(self.compactNav):self.compactNav.setCurrentIndex(i)
            self.pages[titles[i][0]].refresh(self.io)
        self.nav.currentRowChanged.connect(switch);self.compactNav.currentIndexChanged.connect(self.nav.setCurrentRow)
        keys=[i[0] for i in titles];self.nav.setCurrentRow(keys.index(section) if section in keys else 0)
        from unicodedata import normalize, combining
        from PyQt6.QtGui import QShortcut,QKeySequence
        def normalized(s):return "".join(c for c in normalize("NFD",s.casefold()) if not combining(c))
        related={"display":"resolução monitor","wall":"imagem wallpaper fundo notch ilha entalhe tamanho clique ponteiro","net":"wi-fi internet ethernet",
                 "energy":"bateria brilho energia","sound":"volume saída áudio","access":"texto contraste movimento",
                 "bluetooth":"adaptador equipamentos","system":"versão atualizações"}
        def search(value):
            v=normalized(value.strip());visible=[]
            for i,(k,title,_) in enumerate(titles):
                item=self.nav.item(i);match=v in normalized(title+" "+related[k]);item.setHidden(not match)
                if match:visible.append(i)
            self.empty.setVisible(not visible)
            if visible and self.nav.currentRow() not in visible:self.nav.setCurrentRow(visible[0])
        self.find.textChanged.connect(search)
        self.find.returnPressed.connect(self.nav.setFocus)
        QShortcut(QKeySequence("Ctrl+F"),self,activated=lambda:(self.find.setFocus(),self.find.selectAll()) if self.rail.isVisible() else self.compactNav.showPopup())
        self.sync_skin()
        skin=QTimer(self);skin.timeout.connect(self.sync_skin);skin.start(600)

    def goHistory(self,step):
        pos=self.historyPos+step
        if not 0<=pos<len(self.history):return
        self.inHistory=True;self.historyPos=pos
        try:self.nav.setCurrentRow(self.history[pos])
        finally:self.inHistory=False
    def syncCaption(self):
        owner=self.window();i=self.nav.currentRow()
        if not hasattr(owner,"caption") or i<0:return
        if self.navCapsule is None:
            from finder_controls import GlassButton,capsule,mark
            bs=[]
            for n,tip,k in (("back","Anterior",-1),("next","Seguinte",1)):
                b=GlassButton(mark("nav-back" if n=="back" else "nav-forward"),"");b.setIconSize(QSize(16,16));b.setAccessibleName(tip);b.setToolTip(tip);b.setFixedSize(28,27)
                b.clicked.connect(lambda _,step=k:self.goHistory(step));bs.append(b)
            self.navCapsule=capsule(owner.caption,bs);self.histButtons=bs
            layout=owner.caption.layout();layout.insertWidget(layout.indexOf(owner.caption.title),self.navCapsule)
        self.histButtons[0].setEnabled(self.historyPos>0);self.histButtons[1].setEnabled(self.historyPos+1<len(self.history))
        owner.caption.title.setText(titles[i][1])
        for page in self.pages.values():page.titleLabel.hide()
    def showEvent(self,event):
        super().showEvent(event);self.syncCaption()
        if not getattr(self,"_initialFocusSet",False):
            self._initialFocusSet=True;QTimer.singleShot(0,self.nav.setFocus)
    def sync_skin(self):
        import theme
        cfg=data.prefs()
        for control,key in self.access_switches.items():
            value=cfg.get("theme")=="Contraste" if key=="contrast" else bool(cfg.get(key))
            if control.isChecked()!=value:
                with QSignalBlocker(control):control.setChecked(value)
        token=(cfg.get("theme"),bool(cfg.get("large")),theme.colors(cfg))
        if self._skin==token:return
        self._skin=token;dark,fg,muted,side,stroke=settings_colors()
        large=token[1];title=18 if large else 16
        self.setStyleSheet(f"""
            QWidget#settingsPage {{background:{theme.colors(cfg)[1]};}}
            QFrame#settingsGroup {{background:{"#262629" if dark else "#f5f5f6"};border:0;border-radius:10px;}}
            QFrame#settingsRail {{background:transparent;border:0;border-radius:0;}}
            QListWidget#settingsNav {{background:transparent;border:0;outline:0;}}
            QLineEdit#settingsFilter {{background:{"rgba(255,255,255,20)" if dark else "rgba(255,255,255,102)"};color:{fg};padding:3px 6px;border:1px solid {fg if cfg.get("theme")=="Contraste" else "transparent"};border-radius:12px;}}
            QLineEdit#settingsFilter:focus {{border-color:{theme.colors(cfg)[5]};}}
            QLabel#railCaption {{color:{muted};font-size:10pt;padding:6px 8px 0;font-weight:600;}}
            QLabel#settingsTitle {{font-size:{title}pt;font-weight:500;}}
            QLabel#settingsLead {{color:{muted};font-size:{11 if large else 10}pt;}}
            QPushButton#settingsRefresh {{background:transparent;border:1px solid {fg if cfg.get("theme")=="Contraste" else "transparent"};border-radius:10px;padding:0;}}
            QPushButton#settingsRefresh:hover {{background:{theme.colors(cfg)[3]};}}
            QPushButton#settingsRefresh:focus {{border-color:{theme.colors(cfg)[5]};}}
            QFrame#settingsGroup QPushButton:disabled {{background:transparent;color:{muted};border-color:transparent;}}
            QComboBox {{padding-right:25px;}}
            QComboBox::down-arrow {{image:none;}}
            QScrollArea {{background:transparent;border:0;}}
        """)
        self.nav.viewport().update();self.update()
        for view in self.findChildren(Preview):view.update()

    def resizeEvent(self,event):
        super().resizeEvent(event)
        if not hasattr(self,"rail"):return
        small=self.width()<680
        side=max(170,min(260,round(self.width()*.297)))-3;self.rail.setFixedWidth(side)
        if hasattr(self.window(),"setSidebarExtent"):self.window().setSidebarExtent(0 if small else side)
        self.rail.setVisible(not small);self.compactNav.setVisible(small)
        for p in self.pages.values():
            p.b.setContentsMargins(3 if small else 27,7 if small else 8,4 if small else 14,12)

    def display(self):
        p=Page("Ecrã","Monitor, resolução e área de trabalho.")
        preview=Preview("display");p.add(preview)
        output=ValuePicker();modes=ValuePicker();state={}
        p.line("Monitor",output);p.line("Resolução",modes)
        def change():
            rec=state.get(output.currentData(),{})
            preview.setDisplay(output.currentData(),rec)
            combo_set(modes,[(m,m) for m in rec.get("modes",[])],rec.get("current"))
            enabled()
        def enabled():
            rec=state.get(output.currentData(),{})
            apply.setEnabled(bool(rec.get("current") and modes.currentData() and modes.currentData()!=rec.get("current") and not self.guard))
        def update(v):
            state.clear();state.update(v or {})
            combo_set(output,[(x,x) for x in state],output.currentData());change()
            if v=={}:p.msg.setText("Não foi detetado um monitor ativo.")
        def begin():
            if self.guard:return
            dev=output.currentData();mode=modes.currentData()
            if not dev or mode not in state.get(dev,{}).get("modes",[]):return
            # Not a QProcess: an independent guard must be allowed to restore on UI crash.
            try:proc=sp.Popen([sys.executable,HELPER,"display-guard",dev,mode],stdin=sp.PIPE,stdout=sp.PIPE,stderr=sp.DEVNULL,start_new_session=True)
            except OSError:p.msg.setText("Não foi possível iniciar o teste.");return
            self.guard=proc; apply.setDisabled(True);winner={"ready":False,"until":0}
            timer=QTimer(self);timer.setInterval(150)
            bar.setVisible(False);p.msg.setText("A testar resolução…");output.setEnabled(False);modes.setEnabled(False)
            def poll():
                rc=proc.poll()
                if rc is not None:
                    timer.stop();timer.deleteLater();self.guard=None;bar.hide()
                    proc.stdout.close();proc.stdin.close()
                    p.refresh(self.io)
                    outcome.setText({0:"Resolução confirmada.",2:"Resolução anterior reposta."}.get(rc,"Não foi possível verificar a alteração."))
                    return
                if not winner["ready"]:
                    if select.select([proc.stdout],[],[],0)[0] and proc.stdout.readline().strip()==b"ready":
                        winner.update(ready=True,until=time.monotonic()+15);bar.show();restore.setFocus()
                if winner["ready"]:p.msg.setText(f"Repor automaticamente em {max(0,int(winner['until']-time.monotonic())+1)} s.")
            timer.timeout.connect(poll);timer.start()
        def reply(keep):
            if self.guard and not self.guard.stdin.closed:
                try:self.guard.stdin.write(b"keep\n" if keep else b"restore\n");self.guard.stdin.flush();self.guard.stdin.close()
                except OSError:pass
                bar.hide()
        p.add(text("Tens 15 segundos para confirmar. Sem confirmação, o modo anterior é reposto.","hint"))
        apply=btn("Testar resolução",begin,True);p.actions(apply)
        bar=QWidget();r=QHBoxLayout(bar);r.setContentsMargins(0,0,0,0)
        restore=btn("Repor agora",lambda:reply(False));r.addWidget(restore);r.addWidget(btn("Manter resolução",lambda:reply(True),True))
        p.add(bar);bar.hide();outcome=p.add(text("","hint"))
        output.currentIndexChanged.connect(change);modes.currentIndexChanged.connect(enabled)
        p.bind("display",update);return p

    def net(self):
        p=Page("Rede","Consulta as interfaces e liga-te a uma rede Wi-Fi próxima.")
        summary=p.add(text("")); status=p.add(text("","heading"));radio=btn("Ativar Wi-Fi",lambda:p.act(self.io,"radio",{"on":not st.get("radio")}))
        scan=btn("Procurar redes",lambda:p.refresh(self.io,"scan"));p.actions(radio,scan)
        aps=ValuePicker();p.line("Rede Wi-Fi",aps)
        detail=p.add(text("","hint"));st={}
        modes={"open":"Aberta","owe":"Aberta protegida","sae":"WPA3 pessoal","wpa-psk":"WPA pessoal",
               "enterprise":"Empresarial","unsupported":"Não suportada"}
        def chosen():
            a=aps.currentData() or {};m=a.get("mode")
            connect.setEnabled(bool(a and not a.get("active") and m in ("open","owe","sae","wpa-psk")))
            detail.setText((modes.get(m,"")+"  ·  "+str(a["strength"])+"% de sinal") if a else "")
        def join():
            a=aps.currentData()
            if not a:return
            secret=""
            if a["mode"] in ("sae","wpa-psk"):
                dlg=QInputDialog(p);dlg.setWindowTitle("Ligar à rede Wi-Fi");dlg.setInputMode(QInputDialog.InputMode.TextInput)
                dlg.setTextEchoMode(QLineEdit.EchoMode.Password);dlg.setLabelText("Palavra-passe da rede selecionada (apenas nesta sessão):")
                dlg.setOkButtonText("Ligar");dlg.setCancelButtonText("Cancelar")
                if not dlg.exec():return
                secret=dlg.textValue();dlg.setTextValue("")
                if not secret:return
            p.act(self.io,"connect",dict(a,secret=secret))
        connect=btn("Ligar nesta sessão",join,True);p.actions(connect)
        p.add(text("A ligação é temporária. A palavra-passe não fica guardada em disco.","hint"))
        def update(v):
            st.clear();st.update(v or {});devices=st.get("devices",[]);wifi=any(d["wifi"] for d in devices)
            def state_name(code):
                return ("Ligada" if code==100 else "A ligar" if 40<=code<100 else "A desligar" if code==110
                        else "Desligada" if code==30 else "Indisponível")
            summary.setText("\n".join(f"{'Wi-Fi' if d['wifi'] else 'Ethernet'}   {d['iface']}   ·   {state_name(d['state'])}" for d in devices)
                            or "Nenhuma interface de rede disponível.")
            status.setText("Wi-Fi ligado" if wifi and st.get("radio") else "Wi-Fi desligado" if wifi else "Sem adaptador Wi-Fi")
            radio.setEnabled(wifi and bool(st.get("switchable")));radio.setText("Desativar Wi-Fi" if st.get("radio") else "Ativar Wi-Fi")
            scan.setEnabled(wifi and bool(st.get("radio")))
            rows=sorted(st.get("aps",[]),key=lambda a:(not a["active"],-a["strength"],a["ssid"]))
            seen=set();entries=[]
            for a in rows:
                key=(a["device"],a["raw"],a["mode"])
                if key not in seen:seen.add(key);entries.append((("Ligada · " if a["active"] else "")+a["ssid"],a))
            combo_set(aps,entries);chosen()
        aps.currentIndexChanged.connect(chosen);p.bind("net",update);return p

    def bluetooth(self):
        p=Page("Bluetooth","Procura equipamentos próximos e gere ligações já emparelhadas.")
        adapter=ValuePicker();p.line("Adaptador",adapter);info=p.add(text(""));st={}
        power=btn("Ativar Bluetooth",lambda:p.act(self.io,"bt-power",{"adapter":adapter.currentData(),"on":not current().get("powered")}))
        scan=btn("Procurar equipamentos",lambda:p.refresh(self.io,"bt-scan",{"adapter":adapter.currentData()}))
        p.actions(power,scan)
        device=ValuePicker();p.line("Equipamento",device)
        detail=p.add(text("","hint"))
        def link():
            d=selected()
            if d and d.get("paired") and not d.get("blocked"):
                p.act(self.io,"bt-link",{"adapter":adapter.currentData(),"device":d["path"],"on":not d["connected"]})
        link_button=btn("Ligar equipamento",link,True);p.actions(link_button)
        def selected():return next((r for r in st.get("devices",[]) if r.get("path")==device.currentData()),{})
        def current():return next((r for r in st.get("adapters",[]) if r["path"]==adapter.currentData()),{})
        def device_state():
            d=selected()
            link_button.setEnabled(bool(current().get("powered") and d.get("paired") and not d.get("blocked")))
            link_button.setText("Desligar equipamento" if d.get("connected") else "Ligar equipamento")
            detail.setText(("Equipamento bloqueado." if d.get("blocked") else
                "Equipamento emparelhado e ligado." if d.get("paired") and d.get("connected") else
                "Equipamento emparelhado." if d.get("paired") else
                "Encontrado, mas não emparelhado. O emparelhamento não está disponível nesta versão.") if d else
                ("Sem equipamentos. Usa Procurar para consultar os que estão próximos." if current().get("powered") else ""))
        def select_adapter():
            a=current();power.setEnabled(bool(a));power.setText("Desativar Bluetooth" if a.get("powered") else "Ativar Bluetooth")
            info.setText("Bluetooth ligado" if a.get("powered") else "Bluetooth desligado" if a else "Sem adaptador Bluetooth.")
            scan.setEnabled(bool(a.get("powered")))
            rows=sorted((r for r in st.get("devices",[]) if r["adapter"]==adapter.currentData()),
                        key=lambda r:(not r.get("paired"),not r["connected"],r["name"].casefold()))
            combo_set(device,[(r["name"],r["path"]) for r in rows],device.currentData())
            device_state()
        def update(v):
            st.clear();st.update(v or {});combo_set(adapter,[(a["name"],a["path"]) for a in st.get("adapters",[])],adapter.currentData());select_adapter()
        adapter.currentIndexChanged.connect(select_adapter);device.currentIndexChanged.connect(device_state);p.bind("bluetooth",update);return p

    def sound(self):
        p=Page("Som","O volume é ajustado na saída selecionada. A saída predefinida é usada por novas aplicações.")
        choices=ValuePicker();p.line("Saída",choices);state={}
        def item():return state.get(choices.currentData(),{})
        def act(key,**values):
            if item():p.act(self.io,key,dict(device=item()["name"],**values))
        volume=scale(p,0,100,lambda v:act("volume",value=v))
        mute=btn("Silenciar",lambda:act("mute",on=not item().get("mute")));default=btn("Usar por predefinição",lambda:act("default"))
        p.actions(mute,default);status=p.add(text(""))
        def select_sink():
            a=item();volume(a.get("volume"));mute.setEnabled(bool(a));mute.setText("Ativar som" if a.get("mute") else "Silenciar")
            default.setEnabled(bool(a) and not a["default"])
            status.setText(("Saída predefinida" if a.get("default") else "Saída disponível") if a else "Sem saída de áudio disponível.")
        def update(v):
            state.clear();state.update({q["name"]:q for q in v or []})
            prior=choices.currentData()
            combo_set(choices,[(q["title"],q["name"]) for q in state.values()],prior if prior in state else next((d["name"] for d in state.values() if d["default"]),None))
            select_sink()
        choices.currentIndexChanged.connect(select_sink);p.bind("sound",update);return p

    def energy(self):
        p=Page("Energia","Bateria, retroiluminação e perfis que este equipamento suporta.")
        battery=p.add(text(""));brightness=scale(p,5,100,lambda v:p.act(self.io,"brightness",{"value":v}))
        hint=p.add(text("","hint"));profiles=ValuePicker();p.line("Perfil energético",profiles)
        names={"power-saver":"Poupança","balanced":"Equilibrado","performance":"Desempenho"}
        set_prof=btn("Aplicar perfil",lambda:p.act(self.io,"profile",{"name":profiles.currentData()}));p.actions(set_prof)
        def update(v):
            v=v or {};bat=v.get("batteries",[])
            status={"Charging":"A carregar","Discharging":"Em utilização","Full":"Carregada","Not charging":"Sem carregar"}
            battery.setText("\n".join(f"{b['name']}   ·   "+(f"{b['percent']}%   ·   " if b["percent"] is not None else "")+status.get(b["status"],"Sem informação de estado") for b in bat) or "Nenhuma bateria detetada.")
            brightness(v.get("brightness"));hint.setText("Controla a retroiluminação do painel." if v.get("brightness") is not None else "Sem controlo físico de brilho neste dispositivo.")
            combo_set(profiles,[(names.get(x,x),x) for x in v.get("profiles",[])],v.get("profile"));set_prof.setEnabled(bool(v.get("profiles")))
            profiles.setPlaceholderText("Sem perfis disponíveis")
        p.bind("energy",update);return p

    def access(self):
        p=Page("Acessibilidade","Leitura, movimento e contraste.")
        self.access_switches={}
        sample=Preview("access");sample.setVisible(False);p.add(sample);p.body.setSpacing(0)
        sampleToggle=btn("Mostrar amostra de leitura",lambda:sample.setVisible(not sample.isVisible()))
        for title,key,description in (
                ("Texto maior","large","Aumenta o corpo de texto nos controlos do Vetra."),
                ("Reduzir movimento","still","Remove as transições animadas da interface."),
                ("Usar superfícies opacas","solid_surfaces","Substitui o vidro nas superfícies do ambiente.")):
            w=SettingSwitch(title,description);self.access_switches[w]=key;w.setChecked(bool(data.prefs().get(key)));w.toggled.connect(lambda on,k=key:data.modify(**{k:on}));w.toggled.connect(sample.update);p.add(w)
        contrast=SettingSwitch("Alto contraste","Aplica o tema Contraste. Desativar restaura o tema anterior.");contrast.setChecked(data.prefs().get("theme")=="Contraste");p.add(contrast)
        def switch(on):
            cfg=data.prefs();data.modify(theme="Contraste",before_contrast=cfg.get("theme","Pérola")) if on else data.modify(theme=cfg.get("before_contrast","Pérola"))
        self.access_switches[contrast]="contrast"
        contrast.toggled.connect(switch);contrast.toggled.connect(sample.update);p.actions(sampleToggle);return p

    def wall(self):
        p=Page("Personalização","Fundo e painel no topo do ecrã.")
        from notch_preferences import add_notch_options
        sync_notch=add_notch_options(p)
        from optics_provider import executable
        def sync_v6():
            cfg=data.prefs();selected=cfg.get("experimental_optics") is True
            v6.blockSignals(True);v6.setChecked(selected);v6.blockSignals(False)
            installed=executable({"experimental_optics":True}) is not None
            v6.setEnabled(installed or selected)
            sub=getattr(self,"_nativeSurface",None) or getattr(self.window(),"_nativeSurface",None)
            active=bool(sub and sub.hub.optics_v6 and sub.active)
            if not installed:msg="O módulo ótico não está instalado nesta edição."
            elif cfg.get("still") or cfg.get("solid_surfaces") or cfg.get("theme")=="Contraste":msg="Suspenso pelas definições de acessibilidade."
            elif active:msg="Ativo. Os reflexos acompanham o ponteiro."
            elif selected:msg="Pedido. Em sistemas sem GLX acelerado mantém-se o vidro normal."
            else:msg="Opcional. A refração e os reflexos requerem GLX acelerado."
            v6.description=msg;v6.setAccessibleDescription(msg);v6.setToolTip(msg);v6.update()
        v6=SettingSwitch("Vidro ótico experimental","");v6.setObjectName("vetraOpticsV6")
        v6.toggled.connect(lambda on:data.modify(experimental_optics=bool(on)))
        p.add(v6);sync_v6()
        p.add(text("Imagem de fundo","heading"))
        preview=p.add(QLabel());preview.setAlignment(Qt.AlignmentFlag.AlignLeft)
        def refresh():
            cfg=data.prefs();sync_v6();sync_notch(cfg);std="Eclipse.jpg" if cfg.get("theme","Pérola") in ("Noite","Ameixa","Contraste") else "Luz.jpg"
            path=cfg.get("wall") or str(Path(__file__).with_name(std))
            if path!=preview.property("wall"):
                preview.setProperty("wall",path);pic=QPixmap(path)
                if not pic.isNull():dpr=preview.devicePixelRatioF();thumb=pic.scaledToHeight(round(135*dpr),Qt.TransformationMode.SmoothTransformation);thumb.setDevicePixelRatio(dpr);preview.setPixmap(thumb)
        def choose():
            path=QFileDialog.getOpenFileName(self,"Fundo",str(Path.home()),"Imagens (*.jpg *.png *.jpeg)")[0]
            if path and not QPixmap(path).isNull():data.modify(wall=path);refresh()
        refresh();timer=QTimer(preview);timer.timeout.connect(lambda:refresh() if preview.isVisible() else None);timer.start(1200)
        p.actions(btn("Escolher imagem",choose),btn("Galeria de fundos",lambda:sp.Popen(["vetra","personal","wall"])))
        p.actions(btn("Usar o fundo do tema",lambda:(data.modify(wall=None),refresh())));return p

    def system(self):
        p=Page("Sistema","Sobre esta sessão Vetra.")
        try:
            import platform
            info=platform.freedesktop_os_release()
            name=info.get("PRETTY_NAME","Vetra OS") if info.get("ID")=="vetra" else "Vetra OS"
        except OSError:name="Vetra OS"
        p.add(text(name,"heading"));p.add(text(f"Linux {os.uname().release}   ·   {os.uname().machine}\nVetra WM   ·   X11"))
        if Path("/run/vetra-persistent").exists():p.add(text("O disco pessoal é persistente."))
        elif Path("/run/live/medium").exists():p.add(text("Sessão Live. As alterações podem não ser guardadas ao desligar."))
        p.actions(btn("Monitor do sistema",lambda:sp.Popen(["vetra","monitor"])),btn("Atualizações",lambda:sp.Popen(["vetra","updates"])));return p
