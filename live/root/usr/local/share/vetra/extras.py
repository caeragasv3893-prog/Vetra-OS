"""Tools for the Vetra desktop. Loaded in their own application processes."""
import os,subprocess as sp,sys,shutil,json,zipfile,datetime as dt
from pathlib import Path
from PyQt6.QtCore import Qt,QDate,QTimer,QProcess,QSize,QUrl,QSignalBlocker
from PyQt6.QtGui import QPixmap,QShortcut,QKeySequence
from PyQt6.QtWidgets import (QApplication,QWidget,QLabel,QLineEdit,QPushButton,QSlider,QVBoxLayout,QHBoxLayout,QGridLayout,QPlainTextEdit,
    QFileDialog,QMessageBox,QTableWidget,QTableWidgetItem,QHeaderView,QListWidget,QListWidgetItem,QComboBox,QStackedWidget,
    QScrollArea,QAbstractItemView,QCheckBox,QInputDialog,QTextEdit,QFontComboBox,QSpinBox,QTabWidget)
from __main__ import win,app,name,args,column,button,label,row,warn,run,shortcut
from art import icon
from data import HOME,STATE,DESK,TRASH,HISTORY,prefs,modify,read_json,write_json,notify,safely,restore,recycled,unique,pack,unpack,preserve
from theme import THEMES,ACCENTS

def cards(group=column):
    nav=QListWidget()
    nav.setFixedWidth(186)
    nav.setObjectName("sidebar")
    nav.setIconSize(QSize(18,18))
    stack=QStackedWidget()
    h=row(group)
    h.addWidget(nav)
    h.addWidget(stack,1)
    def section(title,key):
        nav.addItem(QListWidgetItem(icon(key),"  "+title))
        page=QWidget()
        panel=QVBoxLayout(page)
        panel.setContentsMargins(23,6,8,8)
        panel.setSpacing(9)
        panel.addWidget(label(title,"title"))
        stack.addWidget(page)
        return panel
    nav.currentRowChanged.connect(stack.setCurrentIndex)
    return nav,section

class PreferenceSwitch(QCheckBox):
    def __init__(self,title,key,default):
        super().__init__(title)
        self.pref_key,self.pref_default=key,default
        self.setFixedHeight(34)
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        self.setChecked(bool(prefs().get(key,default)))
        self.position=float(self.isChecked())
        self.toggled.connect(lambda v:modify(**{key:v}))
        self.toggled.connect(self.slide)

    def sync_pref(self,cfg):
        current=bool(cfg.get(self.pref_key,self.pref_default))
        if self.isChecked()!=current:
            if hasattr(self,"_switch") and self._switch is not None:self._switch.stop()
            with QSignalBlocker(self):self.setChecked(current)
            self.position=float(current);self.update()

    def hitButton(self,pos):
        return self.rect().contains(pos)

    def slide(self,on):
        from motion import tween
        start=self.position
        def step(t):
            self.position=start+(float(on)-start)*t
            self.update()
        tween(self,"_switch",170,step)

    def paintEvent(self,e):
        from PyQt6.QtGui import QPainter,QColor
        import theme
        bg,base,fg,hover,tint,ac,muted=theme.colors()
        p=QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        if self.underMouse() or self.hasFocus():
            p.setPen(Qt.PenStyle.NoPen)
            p.setBrush(QColor(hover))
            p.drawRoundedRect(self.rect(),9,9)
        p.setPen(QColor(fg))
        p.drawText(self.rect().adjusted(7,0,-55,0),Qt.AlignmentFlag.AlignVCenter,self.text())
        p.setPen(Qt.PenStyle.NoPen)
        x=self.width()-47
        p.setBrush(QColor(ac if self.isChecked() else ("#52545b" if QColor(bg).lightness()<128 else "#aaafb7")))
        p.drawRoundedRect(x,6,38,22,11,11)
        p.setBrush(QColor("#ffffff"))
        p.drawEllipse(x+3+round(16*self.position),9,16,16)
        p.end()

def toggle(box,title,key,default):
    box.addWidget(PreferenceSwitch(title,key,default))

class Swatch(QPushButton):
    """Live colour samples for the six appearance presets."""
    def __init__(self,title,palette):
        super().__init__(title)
        self.sample=palette
        self.setFixedHeight(74)
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        self.setCheckable(True)
        self.setChecked(prefs().get("theme","Pérola")==title)
        self.clicked.connect(lambda:modify(theme=title,accent=None))

    def paintEvent(self,e):
        import theme
        from PyQt6.QtGui import QPainter,QColor,QPen
        from PyQt6.QtCore import QRectF
        p=QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        bg,base,fg,hover,tint,ac,muted=self.sample
        w=self.width()
        selected=self.isChecked()
        p.setPen(QPen(QColor(theme.colors()[2] if selected or self.hasFocus() else theme.colors()[6] if self.underMouse() else theme.colors()[3]),2 if selected else 1))
        p.setBrush(QColor(base))
        p.drawRoundedRect(QRectF(1,1,w-2,72),12,12)
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(QColor(tint))
        p.drawRoundedRect(9,9,38,56,6,6)
        for i in range(3):
            p.setBrush(QColor(ac if not i else muted))
            p.drawRoundedRect(15,18+i*11,26-i*5,4,2,2)
        p.setPen(QColor(fg))
        p.drawText(56,29,self.text())
        p.setPen(Qt.PenStyle.NoPen)
        for i,c in enumerate([ac,muted,hover]):
            p.setBrush(QColor(c))
            p.drawEllipse(56+i*16,43,12,12)
        p.end()

def personal():
    nav,section=cards()
    panel=section("Aparência","theme")
    grid=QGridLayout()
    panel.addLayout(grid)
    from PyQt6.QtWidgets import QButtonGroup
    group=QButtonGroup(win)
    grid.setSpacing(9)
    for i,(title,palette) in enumerate(THEMES.items()):
        b=Swatch(title,palette)
        group.addButton(b)
        grid.addWidget(b,i//3,i%3)
    panel.addWidget(label("Cor de destaque"))
    bar=row(panel)
    for color in ACCENTS:
        b=button("",lambda c=color:modify(accent=c))
        b.setFixedSize(30,30)
        b.setToolTip(color)
        b.setStyleSheet(f"QPushButton{{background:{color};border-radius:15px;}} QPushButton:hover,QPushButton:focus{{border:2px solid palette(window-text);}}")
        bar.addWidget(b)
    bar.addStretch()
    toggle(panel,"Texto maior","large",False)
    toggle(panel,"Ampliação dos ícones da Dock","dock_magnify",True)
    toggle(panel,"Reduzir movimento","still",False)
    toggle(panel,"Reduzir transparência","solid_surfaces",False)
    toggle(panel,"Vidro de fundo ao vivo","live_glass",True)
    panel.addWidget(label("Sem compositor compatível, ou com transparência ou movimento reduzidos, o fundo fica opaco.","hint"))
    toggle(panel,"Tom quente no fundo","night",False)
    def sync_pref_controls():
        cfg=prefs()
        for control in win.findChildren(PreferenceSwitch):control.sync_pref(cfg)
        current=cfg.get("theme","Pérola")
        for swatch in group.buttons():
            if swatch.text()==current and not swatch.isChecked():swatch.setChecked(True)
    sync=QTimer(win);sync.timeout.connect(sync_pref_controls);sync.start(650)
    panel.addStretch()
    panel=section("Fundos","photos")
    from PyQt6.QtGui import QIcon
    from atlas import STYLES
    choices=[(title,Path(__file__).with_name(title+".jpg")) for title in STYLES]
    bridge=Path(__file__).parent/"greeter-art"/"tejo.svg"
    if bridge.is_file():choices.append(("Ponte",bridge))
    choices.append(("Lago",STATE/"lago.png"))
    layout=QGridLayout()
    gallery=QWidget()
    gallery.setLayout(layout)
    scroll=QScrollArea()
    scroll.setWidgetResizable(True)
    scroll.setWidget(gallery)
    scroll.setFrameShape(QScrollArea.Shape.NoFrame)
    panel.addWidget(scroll,1)
    for n,(title,path) in enumerate(choices):
        from PyQt6.QtWidgets import QToolButton
        b=QToolButton()
        b.setToolButtonStyle(Qt.ToolButtonStyle.ToolButtonTextUnderIcon)
        b.setIcon(QIcon(QPixmap(str(path)).scaledToWidth(178,Qt.TransformationMode.SmoothTransformation)))
        b.setIconSize(QSize(178,100))
        b.setText(title)
        b.setStyleSheet("QToolButton{padding:6px;border:1px solid transparent;border-radius:10px;}QToolButton:hover{border-color:#5981e1;}")
        b.clicked.connect(lambda _,p=path:modify(wall=str(p)))
        layout.addWidget(b,n//2,n%2)
    panel.addWidget(button("Escolher uma fotografia…",lambda:sp.Popen(["vetra","settings","wall"]),"photos"))
    panel.addStretch()
    panel=section("Ambiente","display")
    toggle(panel,"Mostrar ícones","visible",True)
    panel.addWidget(label("Tamanho dos ícones"))
    size=QSlider(Qt.Orientation.Horizontal)
    size.setRange(32,70)
    size.setValue(prefs().get("icons",46))
    size.valueChanged.connect(lambda value:modify(icons=value))
    panel.addWidget(size)
    panel.addWidget(button("Organizar ícones",lambda:modify(positions={}),"grid"))
    panel.addWidget(button("Escolher fundo",lambda:sp.Popen(["vetra","settings","wall"]),"photos"))
    toggle(panel,"Atalhos na margem direita","edge_modes",True)
    panel.addWidget(label("Posição das aplicações na barra"))
    align=row(panel)
    for title,key in [("Esquerda","left"),("Centro","center")]:
        align.addWidget(button(title,lambda k=key:modify(align=k),primary=True))
    panel.addStretch()
    panel=section("Widgets","monitor")
    for title,key,initial in [("Relógio","clock",False),("Desempenho","stats",False),("Calendário","calendar",False),
                              ("Notificações","alerts",True),("Não incomodar","quiet",False)]:
        toggle(panel,title,key,initial)
    panel.addStretch()
    panel=section("Atalhos","tasks")
    for text in ["Ctrl + Esc      Menu Iniciar","Super + Tab      Vista de tarefas","Alt + Tab      Alternar janelas","Super + 1, 2 ou 3      Mudar de ambiente","Super + Shift + 1, 2 ou 3      Mover a janela","Super + E      Ficheiros","Super + T      Terminal","Super + D      Mostrar o ambiente","Super + setas      Encaixar ou restaurar","Print Screen      Captura de ecrã"]:
        panel.addWidget(label(text))
    panel.addStretch()
    nav.setCurrentRow(1 if args and args[0]=="wall" else 0)

def tasks():
    from task_library import TaskLibrary
    column.addWidget(TaskLibrary(win))

def calendar():
    from strip_calendar import StripCalendar
    from PyQt6.QtCore import QLocale
    from PyQt6.QtWidgets import QFrame
    win.resize(min(980,app.primaryScreen().availableGeometry().width()-70),
               min(630,app.primaryScreen().availableGeometry().height()-60))
    layout=row()
    layout.setSpacing(16)
    cal=StripCalendar(full=True)
    layout.addWidget(cal,1)
    if args:cal.setSelectedDate(QDate.fromString(args[0],"yyyy-MM-dd"))
    panel=QFrame()
    panel.setObjectName("agendaSide")
    panel.setStyleSheet("QFrame#agendaSide{background:palette(base);border-radius:20px} QListWidget{background:transparent;padding:0;border:0} QListWidget::item{padding:9px 4px;border-radius:10px} QListWidget::item:selected{background:palette(alternate-base);color:palette(text)} QLineEdit{background:palette(window);padding:9px 11px}")
    panel.setFixedWidth(266 if win.width()>760 else 216)
    layout.addWidget(panel)
    side=QVBoxLayout(panel)
    side.setContentsMargins(15,18,15,16)
    side.setSpacing(9)
    title=label("")
    title.setStyleSheet("font-weight:600;font-size:23px")
    sub=label("")
    sub.setStyleSheet("font-size:13px;color:palette(placeholder-text)")
    side.addWidget(title)
    side.addWidget(sub)
    today=button("Hoje",cal.showToday)
    today.setStyleSheet("background:palette(alternate-base);padding:6px 12px;border-radius:13px")
    side.addWidget(today,0,Qt.AlignmentFlag.AlignLeft)
    events=QListWidget()
    events.setWordWrap(True)
    events.setAccessibleName("Compromissos do dia")
    empty=label("Dia livre")
    empty.setAlignment(Qt.AlignmentFlag.AlignCenter)
    side.addWidget(empty,1)
    side.addWidget(events,1)
    entry=QLineEdit()
    entry.setPlaceholderText("Hora e compromisso")
    entry.setMaxLength(280)
    side.addWidget(entry)
    dest=STATE/"agenda.json"
    def date():return cal.selectedDate().toString("yyyy-MM-dd")
    def update():
        d=cal.selectedDate()
        title.setText(QLocale("pt_PT").toString(d,"d 'de' MMMM"))
        lines=cal.events(d)
        sub.setText(QLocale("pt_PT").dayName(d.dayOfWeek()).capitalize()+"  ·  "+str(len(lines))+(" evento" if len(lines)==1 else " eventos"))
        events.clear()
        for value in lines:events.addItem(QListWidgetItem(icon("agenda"),value))
        empty.setVisible(not lines)
        events.setVisible(bool(lines))
        delete.setEnabled(False)
    def change(remove=False):
        agenda=read_json(dest,{})
        if not isinstance(agenda,dict):return
        lines=agenda.setdefault(date(),[])
        if not isinstance(lines,list) or not all(isinstance(s,str) for s in lines):return
        if remove:
            current=events.currentItem()
            if current is None or current.text() not in lines:return
            lines.remove(current.text())
        elif entry.text().strip():
            lines.append(entry.text().strip())
            lines.sort()
        else:return
        try:write_json(dest,agenda)
        except OSError as err:
            QMessageBox.warning(win,"Calendário",str(err))
            return
        if not remove:entry.clear()
        cal.refresh()
        update()
    cal.selectionChanged.connect(update)
    entry.returnPressed.connect(change)
    side.addWidget(button("Adicionar",change,"add",True))
    delete=button("Remover",lambda:change(True),"trash")
    side.addWidget(delete)
    events.currentRowChanged.connect(lambda i:delete.setEnabled(i>=0))
    update()

def records():
    items=QListWidget()
    items.setIconSize(QSize(28,28))
    items.setStyleSheet("QListWidget::item{padding:10px;}")
    column.addWidget(label({"trash":"Reciclagem","history":"Versões anteriores"}[name],"title"))
    column.addWidget(items)
    detail=label("")
    column.addWidget(detail)
    pairs=[]
    def refresh():
        pairs.clear()
        items.clear()
        if name=="trash": pairs.extend(recycled())
        else:
            for p in HISTORY.iterdir():
                data=read_json(p/"info.json",{})
                if data and (not args or data["path"]==args[0]):
                    pairs.append((data["time"],Path(data["path"]),p))
            pairs.sort(reverse=True)
        for stamp,original,folder in pairs:
            items.addItem(QListWidgetItem(icon(name,True),dt.datetime.fromtimestamp(stamp).strftime("  %d/%m  %H:%M   ")+str(original)))
        detail.setText("Ainda não há itens." if not items.count() else f"{items.count()} itens")
    def recover():
        if items.currentRow()<0: return
        _,p,folder=pairs[items.currentRow()]
        if name=="trash": restore(folder)
        else:
            target=unique((HOME/"Documentos")/p.name)
            shutil.copyfile(folder/"data",target)
            notify("Versão recuperada em Documentos · "+target.name)
        refresh()
    bar=row()
    bar.addWidget(button("Restaurar cópia",lambda:safely(win,recover),"history",True))
    bar.addWidget(button("Atualizar",refresh,"updates"))
    refresh()

def capture():
    is_voice=name=="voice"
    column.addWidget(label("Gravador de voz" if is_voice else "Captura de ecrã","title"))
    status=label("Escolhe quando começar.")
    column.addWidget(status)
    preview=QLabel()
    preview.setAlignment(Qt.AlignmentFlag.AlignCenter)
    column.addWidget(preview,1)
    bar=row()
    proc=QProcess(win)
    proc.setProcessChannelMode(QProcess.ProcessChannelMode.MergedChannels)
    target=None
    def output(group,ext):
        return unique(HOME/group/dt.datetime.now().strftime("Vetra %Y-%m-%d %H.%M.%S."+ext))
    def snap():
        win.hide()
        def save():
            pix=app.primaryScreen().grabWindow(0)
            path=output("Imagens","png")
            if pix.save(str(path)):
                preview.setPixmap(pix.scaled(560,300,Qt.AspectRatioMode.KeepAspectRatio,Qt.TransformationMode.SmoothTransformation))
                status.setText(str(path))
                notify("Captura guardada em Imagens")
            else: status.setText("Não foi possível guardar a captura.")
            win.show()
        QTimer.singleShot(450,save)
    def complete(code,*_):
        if code==0 and target and target.exists():
            status.setText(str(target))
            notify("Gravação guardada · "+target.name)
        else: status.setText("Não foi possível gravar. "+bytes(proc.readAll()).decode(errors="replace")[-200:])
        start.setEnabled(True)
        stop.setEnabled(False)
    def record():
        nonlocal target
        if is_voice:
            target=output("Música","wav")
            params=["-f","pulse","-i","default","-ac","1","-c:a","pcm_s16le"]
        else:
            target=output("Vídeos","mkv")
            params=["-f","x11grab","-framerate","20","-i",os.environ["DISPLAY"],"-c:v","libx264","-preset","ultrafast"]
        proc.start("ffmpeg",["-hide_banner","-loglevel","error","-n",*params,str(target)])
        status.setText("A gravar… Carrega em Parar para guardar.")
        start.setEnabled(False)
        stop.setEnabled(True)
    def finish():
        if proc.state()!=QProcess.ProcessState.NotRunning:
            proc.write(b"q\n")
            return proc.waitForFinished(4000)
        return True
    win.on_close=finish
    proc.finished.connect(complete)
    if not is_voice: bar.addWidget(button("Capturar",snap,"capture",True))
    start=button("Gravar",record,"voice",is_voice)
    stop=button("Parar",lambda:proc.write(b"q\n"))
    stop.setEnabled(False)
    bar.addWidget(start)
    bar.addWidget(stop)

def archive():
    from archives import start
    return start()

def devices():
    tabs=QTabWidget()
    column.addWidget(tabs)
    for title,cmd in [("CPU",["lscpu"]),("PCI",["lspci"]),("USB",["lsusb"]),("Discos",["lsblk","-o","NAME,SIZE,TYPE,FSTYPE,MOUNTPOINTS"]),("Rede",["ip","address"]),("Som",["pactl","info"]),("Registos",["journalctl","-b","-n","90","--no-pager"])]:
        text=QPlainTextEdit()
        text.setReadOnly(True)
        text.setPlainText(run(*cmd) or "Nenhum dispositivo detetado.")
        tabs.addTab(text,title)

def store():
    from store_window import mount
    mount(win,column,"store")

def backup():
    column.addWidget(label("Cópias de segurança","title"))
    column.addWidget(label("O restic guarda Documentos, Imagens e Ambiente de Trabalho num arquivo cifrado. Escolhe uma pasta persistente para manter as cópias depois de desligar. Guarda a palavra-passe fora da VM."))
    dest=QLineEdit()
    dest.setReadOnly(True)
    bar=row()
    bar.addWidget(dest)
    bar.addWidget(button("Escolher destino",lambda:dest.setText(QFileDialog.getExistingDirectory(win,"Destino",str(HOME))),"folder"))
    def start(action):
        if not dest.text(): return
        folder=Path(dest.text()).resolve()
        if any(folder.is_relative_to(p) for p in [DESK,HOME/"Documentos",HOME/"Imagens"]):
            warn("Escolhe um destino fora das pastas de origem.")
            return
        sp.Popen(["vetra","terminal","backup",str(folder/"VetraBackup"),action])
    column.addWidget(button("Criar cópia",lambda:start("save"),"backup",True))
    column.addWidget(button("Consultar versões",lambda:start("list"),"history"))
    column.addWidget(button("Restaurar a última numa nova pasta",lambda:start("restore"),"folder"))
    column.addStretch()

def remote():
    import re
    column.addWidget(label("Acesso remoto","title"))
    host=QLineEdit()
    host.setPlaceholderText("Nome ou endereço do teu computador")
    login=QLineEdit()
    login.setPlaceholderText("Utilizador")
    column.addWidget(host)
    column.addWidget(login)
    column.addWidget(label("Introduz a palavra-passe apenas no cliente de ligação. Confirma a identidade do destino antes de aceitar a ligação."))
    def connect(mode):
        server=host.text().strip()
        user=login.text().strip()
        if not re.fullmatch(r"[a-zA-Z0-9][a-zA-Z0-9.-]{0,252}",server) or not re.fullmatch(r"[a-zA-Z0-9_][a-zA-Z0-9_.-]{0,62}",user):
            warn("Verifica o endereço e o utilizador.")
            return
        sp.Popen(["vetra","terminal",mode,server,user])
    bar=row()
    bar.addWidget(button("SSH",lambda:connect("ssh"),"terminal",True))
    bar.addWidget(button("Ambiente remoto",lambda:connect("rdp"),"remote"))
    column.addStretch()

def mail():
    import imaplib,ssl,email,email.policy,smtplib
    from email.message import EmailMessage
    from concurrent.futures import ThreadPoolExecutor
    tabs=QTabWidget()
    column.addWidget(tabs,1)
    login,inbox,compose=QWidget(),QWidget(),QWidget()
    tabs.addTab(login,"Conta")
    tabs.addTab(inbox,"Entrada")
    tabs.addTab(compose,"Escrever")
    panel=QVBoxLayout(login)
    panel.addWidget(label("Correio","title"))
    fields=[]
    for title in ["Endereço de e-mail","Palavra-passe de aplicação","Servidor IMAP · TLS 993","Servidor SMTP · TLS 465"]:
        field=QLineEdit()
        field.setPlaceholderText(title)
        fields.append(field)
        panel.addWidget(field)
    fields[1].setEchoMode(QLineEdit.EchoMode.Password)
    panel.addWidget(label("Configuração manual. Os dados ficam só na memória desta janela. São necessárias credenciais compatíveis com IMAP e SMTP."))
    panel.addStretch()
    left=QHBoxLayout(inbox)
    items=QListWidget()
    reader=QPlainTextEdit()
    reader.setReadOnly(True)
    left.addWidget(items,2)
    left.addWidget(reader,3)
    items.currentItemChanged.connect(lambda it,_:reader.setPlainText(it.data(Qt.ItemDataRole.UserRole) if it else ""))
    form=QVBoxLayout(compose)
    to,subject,body=QLineEdit(),QLineEdit(),QPlainTextEdit()
    to.setPlaceholderText("Para")
    subject.setPlaceholderText("Assunto")
    form.addWidget(to)
    form.addWidget(subject)
    form.addWidget(body,1)
    result=label("")
    column.addWidget(result)
    pool=ThreadPoolExecutor(max_workers=1)
    timer=QTimer(win)
    def work(mode,config,letter):
        address,password,imap,smtp=config
        ctx=ssl.create_default_context()
        if mode=="send":
            msg=EmailMessage()
            msg["From"]=address
            msg["To"],msg["Subject"]=letter[:2]
            msg.set_content(letter[2])
            with smtplib.SMTP_SSL(smtp,465,timeout=12,context=ctx) as client:
                client.login(address,password)
                client.send_message(msg)
            return None
        rows=[]
        with imaplib.IMAP4_SSL(imap,993,timeout=12,ssl_context=ctx) as client:
            client.login(address,password)
            client.select("INBOX",readonly=True)
            for uid in reversed(client.search(None,"ALL")[1][0].split()[-15:]):
                typ,data=client.fetch(uid,"(BODY.PEEK[]<0.262144>)")
                if typ!="OK" or not isinstance(data[0],tuple): continue
                msg=email.message_from_bytes(data[0][1],policy=email.policy.default)
                part=msg.get_body(preferencelist=("plain",))
                rows.append((str(msg.get("Subject","Sem assunto")),str(msg.get("From",""))+"\n\n"+(part.get_content() if part else "Sem texto simples.")))
        return rows
    def start(mode):
        if timer.isActive(): return
        cfg=[f.text() for f in fields]
        if not all([cfg[0],cfg[1],cfg[2 if mode=="read" else 3]]):
            tabs.setCurrentIndex(0)
            result.setText("Preenche os dados da conta.")
            return
        if mode=="send" and (not to.text() or QMessageBox.question(win,"Correio","Enviar para "+to.text()+"?")!=QMessageBox.StandardButton.Yes): return
        job=pool.submit(work,mode,cfg,(to.text(),subject.text(),body.toPlainText()))
        result.setText("A ligar…")
        def done():
            if not job.done(): return
            timer.stop()
            timer.timeout.disconnect()
            try:
                rows=job.result()
                if rows is None:
                    result.setText("Mensagem enviada.")
                    body.clear()
                else:
                    items.clear()
                    for title,text in rows:
                        item=QListWidgetItem(title)
                        item.setData(Qt.ItemDataRole.UserRole,text)
                        items.addItem(item)
                    tabs.setCurrentIndex(1)
                    items.setCurrentRow(0)
                    result.setText(f"{len(rows)} mensagens recentes")
            except Exception:
                result.setText("Não foi possível concluir. Verifica a ligação, os servidores e o acesso à conta.")
        timer.timeout.connect(done)
        timer.start(200)
    panel.addWidget(button("Receber mensagens",lambda:start("read"),"mail",True))
    form.addWidget(button("Enviar",lambda:start("send"),"mail",True))

def start():
    if name in ("writer","tables","slides"):
        from office import office
        office()
    else:
        {"agenda":calendar,"capture":capture,"voice":capture,"history":records,
         "trash":records,"personal":personal,"tasks":tasks,"devices":devices,"store":store,
         "remote":remote,"backup":backup,"archive":archive,"mail":mail}[name]()
