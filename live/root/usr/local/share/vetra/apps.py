"""Vetra application entry points. One independent process per window."""
import sys
import os
import re
import mimetypes
import subprocess as sp
from pathlib import Path
from PyQt6.QtCore import Qt, QUrl, QTimer, QSize, QProcess, QSaveFile, QIODevice
from PyQt6.QtGui import QPixmap, QShortcut, QKeySequence, QFont, QDesktopServices
from PyQt6.QtWidgets import (QApplication,QWidget,QLabel,QLineEdit,QPushButton,QSlider,
    QVBoxLayout,QHBoxLayout,QGridLayout,QPlainTextEdit,QFileDialog,QMessageBox,
    QTableWidget,QTableWidgetItem,QHeaderView,QListWidget,QComboBox,QStackedWidget,
    QScrollArea,QAbstractItemView)
import theme
import data
from art import icon
from window import Window, STYLE

HOME=Path.home()
RUNTIME=Path(os.environ["XDG_RUNTIME_DIR"])
name,*args=sys.argv[1:]
if name=="open" and args:
    what=mimetypes.guess_type(args[0])[0] or ""
    supported={".docx":"writer",".xlsx":"tables",".pptx":"slides",".zip":"archive"}
    if Path(args[0]).suffix.lower() in supported: name=supported[Path(args[0]).suffix.lower()]
    elif what.startswith("image/"): name="photos"
    elif what.startswith(("audio/","video/")): name="media"
    elif what=="application/pdf": name="pdf"
    elif what.startswith("text/") or what in ("","application/json","application/xml"): name="notes"
    else: name="unsupported"
if name=="web":
    from PyQt6.QtWebEngineWidgets import QWebEngineView
    from PyQt6.QtWebEngineCore import QWebEngineProfile
titles={"notes":"Notas","web":"Navegador","photos":"Imagens","media":"Multimédia",
        "pdf":"Documentos","monitor":"Monitor","settings":"Definições","display":"Ecrã",
        "terminal":"Terminal","calc":"Calculadora","updates":"Atualizações","unsupported":"Ficheiros"}
extra_titles={"writer":"Escrever","tables":"Tabelas","slides":"Slides","events":"Notificações",
 "mail":"Correio","remote":"Remoto","agenda":"Calendário","capture":"Captura","voice":"Gravador",
 "history":"Histórico","personal":"Personalizar","tasks":"Tarefas","archive":"Arquivo",
 "backup":"Cópias","store":"Loja","trash":"Reciclagem","devices":"Dispositivos"}
titles.update(extra_titles)
if args and name in ("notes","photos","media","pdf","archive"): data.remember(Path(args[0]),name)
app=QApplication(["vetra-"+name])
app.setApplicationName("vetra-"+name)
app.setDesktopFileName("org.vetra."+name)
app.setStyle("Fusion")
theme.apply(app,STYLE)
sizes={"calc":(380,490),"web":(1080,720),"notes":(720,550),"photos":(910,630),
       "terminal":(805,510),"pdf":(890,675),"settings":(880,570)}
win=Window(titles[name],name,*sizes.get(name,(820,555)))
page=QWidget()
win.content(page)
column=QVBoxLayout(page)
column.setContentsMargins(15,9,15,14)
column.setSpacing(10)

def label(text,style="muted"):
    item=QLabel(text)
    item.setTextFormat(Qt.TextFormat.PlainText)
    item.setObjectName(style)
    item.setWordWrap(True)
    return item

def row(parent=column):
    h=QHBoxLayout()
    parent.addLayout(h)
    return h

def button(text,action,image=None,primary=False):
    b=QPushButton(text)
    if image: b.setIcon(icon(image))
    if primary: b.setObjectName("primary")
    b.clicked.connect(lambda:action())
    return b

def shortcut(key,action):
    QShortcut(QKeySequence(key),win,activated=action)

def run(*cmd):
    try:
        return sp.check_output(cmd,text=True,timeout=4,stderr=sp.STDOUT).strip()
    except (OSError,sp.SubprocessError) as err:
        return getattr(err,"output",None) or str(err)

def warn(msg):
    QMessageBox.warning(win,titles[name],str(msg))

def notes():
    from PyQt6.QtGui import QTextCursor, QTextDocument

    dest=Path(args[0]) if args else HOME/"Documentos"
    path=None
    signature=None
    bom=False
    newline="\n"

    def file_id(target):
        try:
            st=target.stat()
        except FileNotFoundError:
            return None
        return st.st_dev,st.st_ino,st.st_size,st.st_mtime_ns

    bar=row()
    edit=QPlainTextEdit()
    edit.setObjectName("notePaper")
    edit.setAccessibleName("Texto da nota")
    edit.setPlaceholderText("Escreve aqui…")
    edit.setTabStopDistance(36)
    findbar=QWidget()
    findbar.setObjectName("noteFind")
    fh=QHBoxLayout(findbar)
    fh.setContentsMargins(2,0,2,0)
    fh.setSpacing(4)
    find=QLineEdit()
    find.setPlaceholderText("Procurar nesta nota")
    find.setAccessibleName("Procurar nesta nota")
    find.addAction(icon("search"),QLineEdit.ActionPosition.LeadingPosition)
    fh.addWidget(find,1)
    feedback=label("","hint")
    fh.addWidget(feedback)
    column.addWidget(findbar)
    findbar.hide()
    column.addWidget(edit,1)
    foot=row()
    cursor_status=label("","hint")
    status=label("","hint")
    foot.addWidget(cursor_status)
    foot.addStretch()
    foot.addWidget(status)

    def title():
        filename=path.name if path else "Sem título"
        win.caption.title.setText(filename+("  •" if edit.document().isModified() else ""))
        win.setWindowTitle("Notas · "+filename)

    def count_words():
        words=len(edit.toPlainText().split())
        status.setText(f"{words} palavra" if words==1 else f"{words} palavras")

    counter=QTimer(win)
    counter.setSingleShot(True)
    counter.setInterval(180)
    counter.timeout.connect(count_words)

    def position():
        c=edit.textCursor()
        cursor_status.setText(f"Linha {c.blockNumber()+1}  ·  Coluna {c.positionInBlock()+1}")

    def begin_find():
        selection=edit.textCursor().selectedText()
        findbar.show()
        if selection and len(selection)<=160 and "\u2029" not in selection: find.setText(selection)
        find.setFocus()
        find.selectAll()

    def end_find():
        findbar.hide()
        feedback.clear()
        edit.setFocus()

    def seek(back=False,reset=False):
        if not findbar.isVisible():
            begin_find()
            return
        text=find.text()
        if not text:
            feedback.clear()
            return
        cursor=edit.textCursor()
        cursor.setPosition(cursor.selectionStart() if back or reset else cursor.selectionEnd())
        flags=QTextDocument.FindFlag.FindBackward if back else QTextDocument.FindFlag(0)
        match=edit.document().find(text,cursor,flags)
        wrapped=False
        if match.isNull():
            cursor.movePosition(QTextCursor.MoveOperation.End if back else QTextCursor.MoveOperation.Start)
            match=edit.document().find(text,cursor,flags)
            wrapped=not match.isNull()
        if match.isNull():
            feedback.setText("Sem resultados")
            return
        edit.setTextCursor(match)
        edit.ensureCursorVisible()
        feedback.setText(("Voltou ao fim" if back else "Voltou ao início") if wrapped else "")

    def small(text,role,action):
        item=button("",action,role)
        item.setAccessibleName(text)
        item.setToolTip(text)
        item.setObjectName("noteTool")
        item.setFixedSize(34,34)
        return item

    fh.addWidget(small("Anterior · Shift+F3","back",lambda:seek(True)))
    fh.addWidget(small("Seguinte · F3","next",seek))
    fh.addWidget(small("Fechar pesquisa · Esc","close",end_find))
    find.returnPressed.connect(seek)
    find.textEdited.connect(lambda _:seek(reset=True))
    escape=QShortcut(QKeySequence("Esc"),findbar,activated=end_find)
    escape.setContext(Qt.ShortcutContext.WidgetWithChildrenShortcut)
    shortcut("Ctrl+F",begin_find)
    shortcut("F3",seek)
    shortcut("Shift+F3",lambda:seek(True))

    def save(ask=False):
        nonlocal path,signature
        chosen=path
        if ask or not chosen:
            file,_=QFileDialog.getSaveFileName(win,"Guardar nota",str(path or dest/"Nota.txt"),"Texto (*.txt);;Todos (*)")
            if not file: return False
            chosen=Path(file)
        try:
            if chosen==path and file_id(chosen)!=signature:
                q=QMessageBox(QMessageBox.Icon.Warning,"Notas","O ficheiro mudou fora do Vetra. Substituir pelo texto desta janela?",parent=win)
                yes=q.addButton("Substituir",QMessageBox.ButtonRole.DestructiveRole)
                no=q.addButton("Cancelar",QMessageBox.ButtonRole.RejectRole)
                q.setDefaultButton(no)
                q.exec()
                if q.clickedButton()!=yes: return False
            if chosen.exists(): data.preserve(chosen)
            payload=(b"\xef\xbb\xbf" if bom else b"")+edit.toPlainText().replace("\n",newline).encode("utf-8")
            out=QSaveFile(str(chosen))
            if not out.open(QIODevice.OpenModeFlag.WriteOnly) or out.write(payload)!=len(payload) or not out.commit():
                warn(out.errorString())
                return False
            path=chosen
            signature=file_id(chosen)
        except (ValueError,OSError) as exc:
            warn(exc)
            return False
        edit.document().setModified(False)
        title()
        try: data.remember(path,"notes")
        except OSError: pass  # The document itself has already been saved.
        return True

    def allow():
        if not edit.document().isModified(): return True
        q=QMessageBox(QMessageBox.Icon.Question,"Notas","Guardar as alterações?",parent=win)
        yes=q.addButton("Guardar",QMessageBox.ButtonRole.AcceptRole)
        discard=q.addButton("Descartar",QMessageBox.ButtonRole.DestructiveRole)
        q.addButton("Cancelar",QMessageBox.ButtonRole.RejectRole)
        q.exec()
        return q.clickedButton()==discard or (q.clickedButton()==yes and save())

    def load(file=None):
        nonlocal path,signature,bom,newline
        if not allow(): return
        if not file: file=QFileDialog.getOpenFileName(win,"Abrir texto",str(HOME))[0]
        if not file: return
        try:
            target=Path(file)
            if not target.is_file(): raise ValueError("Não é um ficheiro normal.")
            with target.open("rb") as stream:
                st=os.fstat(stream.fileno())
                raw=stream.read(8*1024*1024+1)
            if len(raw)>8*1024*1024: raise ValueError("O ficheiro excede 8 MB.")
            text=raw.decode("utf-8-sig")
            if "\x00" in text: raise ValueError("Este ficheiro não é de texto.")
            path=target
            signature=(st.st_dev,st.st_ino,st.st_size,st.st_mtime_ns)
            bom=raw.startswith(b"\xef\xbb\xbf")
            newline="\r\n" if "\r\n" in text and "\n" not in text.replace("\r\n","") else "\n"
            edit.setPlainText(text)
            edit.document().setModified(False)
            title()
            try: data.remember(path,"notes")
            except OSError: pass
        except (ValueError,OSError) as exc: warn(exc)

    win.on_close=allow
    bar.addWidget(button("Abrir",load,"folder"))
    bar.addWidget(small("Procurar · Ctrl+F","search",begin_find))
    bar.addStretch()
    bar.addWidget(button("Guardar como",lambda:save(True)))
    bar.addWidget(button("Guardar",save,primary=True))
    shortcut("Ctrl+S",save)
    shortcut("Ctrl+Shift+S",lambda:save(True))
    shortcut("Ctrl+O",load)
    edit.textChanged.connect(counter.start)
    edit.document().modificationChanged.connect(lambda _:title())
    edit.cursorPositionChanged.connect(position)
    if not dest.is_dir():
        source=dest
        dest=source.parent
        load(source)
    count_words()
    position()
    title()
    edit.setFocus()

def calc():
    from decimal import Decimal,DecimalException
    previous=label("")
    previous.setAlignment(Qt.AlignmentFlag.AlignRight)
    column.addWidget(previous)
    display=QLineEdit("0")
    display.setReadOnly(True)
    display.setAlignment(Qt.AlignmentFlag.AlignRight)
    display.setStyleSheet("font-size:23pt;padding:11px;")
    column.addWidget(display)
    grid=QGridLayout()
    column.addLayout(grid,1)
    acc=None
    op=""
    new=True
    def press(key):
        nonlocal acc,op,new
        x=display.text().replace(",",".")
        if key=="C":
            acc,op,new=None,"",True
            previous.clear()
            display.setText("0")
        elif key in "0123456789,":
            if new or x=="0": x=""
            if key=="," and "." in x: return
            if len(x)<18: display.setText((x or ("0" if key=="," else "")).replace(".",",")+key)
            new=False
        elif key=="⌫":
            if not new: display.setText(display.text()[:-1].rstrip("-") or "0")
        else:
            try:
                value=Decimal(x)
                if key in ("±","%"):
                    value=-value if key=="±" else value/100
                    new=False
                else:
                    if acc is not None and op and (not new or key=="="):
                        value={"+":lambda:acc+value,"−":lambda:acc-value,"×":lambda:acc*value,"÷":lambda:acc/value}[op]()
                    acc=value if key!="=" else None
                    op=key if key!="=" else ""
                    new=True
                    previous.setText(f"{value}  {op}" if op else "")
                display.setText(str(value.normalize() if value!=value.to_integral() else value.quantize(1)).replace(".",","))
            except DecimalException:
                press("C")
                previous.setText("Operação inválida")
    display.textChanged.connect(lambda value:win.setWindowTitle("Calculadora · "+value))
    for n,key in enumerate("C±%÷789×456−123+⌫0,="):
        b=button(key,lambda k=key:press(k),primary=key=="=")
        b.setMinimumHeight(44)
        if key.isdigit() or key==",": b.setObjectName("digit")
        b.setStyleSheet("font-size:14pt; border-radius:14px;")
        b.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        grid.addWidget(b,n//4,n%4)
    for k in "0123456789": shortcut(k,lambda key=k:press(key))
    for k,v in [("Return","="),("Enter","="),("Backspace","⌫"),("Escape","C"),(".",","),(",",","),("/","÷"),("*","×"),("+","+"),("-","−")]:
        shortcut(k.strip(),lambda key=v:press(key))

def web():
    from urllib.parse import quote_plus
    bar=row()
    view=QWebEngineView(page)
    url=QLineEdit()
    url.setPlaceholderText("Pesquisar ou introduzir um endereço")
    def navigate():
        s=url.text().strip()
        if not s: return
        dest=QUrl.fromUserInput(s) if "." in s or "://" in s else QUrl("https://duckduckgo.com/?q="+quote_plus(s))
        if dest.scheme() in ("http","https"): view.load(dest)
    for img,fn in [("back",view.back),("next",view.forward),("updates",view.reload)]:
        bar.addWidget(button("",fn,img))
    bar.addWidget(url,1)
    bar.addWidget(button("Ir",navigate,primary=True))
    url.returnPressed.connect(navigate)
    view.urlChanged.connect(lambda u:url.setText(u.toString() if u.scheme()!="data" else ""))
    view.titleChanged.connect(lambda title:win.caption.title.setText(title[:52] or "Navegador"))
    view.page().newWindowRequested.connect(lambda req:req.openIn(view.page()) if req.requestedUrl().scheme() in ("http","https") else None)
    column.addWidget(view,1)
    bg,base,fg,hover,tint,ac,muted=theme.colors()
    view.setHtml(f"""<style>body{{margin:0;background:radial-gradient(ellipse at 50% 110%,{tint},transparent 64%),{bg};
    color:{muted};font:15px 'Noto Sans',sans-serif;text-align:center;padding:30vh 0;height:40vh}}
    b{{color:{fg};font:500 48px 'Noto Sans';letter-spacing:-2px}}</style>
    <b>Vetra</b><p>Pesquisa ou abre um endereço na barra acima.</p>""")
    shortcut("Ctrl+L",lambda:(url.setFocus(),url.selectAll()))
    shortcut("Ctrl+R",view.reload)
    url.setFocus()

def viewer():
    bar=row()
    status=label("Escolhe um ficheiro para começar.")
    if name=="pdf":
        from PyQt6.QtPdf import QPdfDocument
        view=QScrollArea()
        view.setAlignment(Qt.AlignmentFlag.AlignCenter)
        paper=QLabel()
        view.setWidget(paper)
        doc=QPdfDocument(win)
        position=0
        scale=1.0
        def display_page(delta=0,ratio=1.0):
            nonlocal position,scale
            count=doc.pageCount()
            if not count: return
            position=max(0,min(count-1,position+delta))
            scale=max(.4,min(3.0,scale*ratio))
            size=doc.pagePointSize(position).toSize().scaled(
                QSize(min(3400,max(100,int((view.viewport().width()-28)*scale))),4400),
                Qt.AspectRatioMode.KeepAspectRatio)
            bitmap=doc.render(position,size)
            paper.setPixmap(QPixmap.fromImage(bitmap))
            paper.adjustSize()
            view.verticalScrollBar().setValue(0)
            status.setText(f"Página {position+1} de {count}  ·  {int(scale*100)}%")
        bar.addWidget(button("Anterior",lambda:display_page(-1),"back"))
        bar.addWidget(button("Seguinte",lambda:display_page(1),"next"))
        bar.addWidget(button("−",lambda:display_page(0,.8)))
        bar.addWidget(button("+",lambda:display_page(0,1.25)))
        shortcut("PgDown",lambda:display_page(1))
        shortcut("PgUp",lambda:display_page(-1))
        def load(path):
            nonlocal position,scale
            position,scale=0,1.0
            doc.close()
            paper.clear()
            doc.load(str(path))
            if doc.pageCount()<1:
                warn("Não foi possível abrir o PDF.")
            else:
                display_page()
                if not paper.pixmap().isNull(): win.setWindowTitle("Documentos · "+Path(path).name)
        def finish_pdf():
            doc.close()
            return True
        win.on_close=finish_pdf
    elif name=="media":
        from PyQt6.QtMultimedia import QMediaPlayer,QAudioOutput
        from PyQt6.QtMultimediaWidgets import QVideoWidget
        view=QVideoWidget(page)
        player=QMediaPlayer(view)
        audio=QAudioOutput(view)
        player.setAudioOutput(audio)
        player.setVideoOutput(view)
        track=QSlider(Qt.Orientation.Horizontal)
        track.sliderMoved.connect(player.setPosition)
        player.durationChanged.connect(lambda ms:track.setRange(0,ms))
        player.positionChanged.connect(track.setValue)
        player.errorOccurred.connect(lambda *_:status.setText(player.errorString()))
        bar.addWidget(button("Reproduzir",player.play,"play"))
        bar.addWidget(button("Pausa",player.pause,"pause"))
        bar.addWidget(track,1)
        def load(path):
            player.setSource(QUrl.fromLocalFile(str(path)))
            player.play()
    else:
        view=QScrollArea()
        picture=QLabel()
        view.setWidget(picture)
        view.setAlignment(Qt.AlignmentFlag.AlignCenter)
        source=QPixmap()
        def zoom(factor):
            if source.isNull(): return
            size=source.size().scaled(view.viewport().size(),Qt.AspectRatioMode.KeepAspectRatio) if not factor else picture.size()*factor
            if size.width()>10000 or size.height()>10000 or size.width()<1: return
            picture.setPixmap(source.scaled(size,Qt.AspectRatioMode.KeepAspectRatio,Qt.TransformationMode.SmoothTransformation))
            picture.adjustSize()
        bar.addWidget(button("−",lambda:zoom(.8)))
        bar.addWidget(button("+",lambda:zoom(1.25)))
        bar.addWidget(button("Ajustar",lambda:zoom(0)))
        def load(path):
            nonlocal source
            source=QPixmap(str(path))
            if source.isNull(): warn("Imagem não suportada.")
            else: zoom(0)
    def choose(path=None):
        if not path: path=QFileDialog.getOpenFileName(win,"Abrir",str(HOME))[0]
        if path:
            status.setText(Path(path).name)
            load(path)
    bar.addStretch()
    bar.addWidget(button("Abrir",choose,"folder",True))
    shortcut("Ctrl+O",choose)
    column.addWidget(view,1)
    column.addWidget(status)
    if args: QTimer.singleShot(100,lambda:choose(args[0]))
    elif name=="photos": QTimer.singleShot(100,lambda:choose(HOME/".local/share/vetra/lago.png"))

def settings():
    layout=row()
    nav=QListWidget()
    nav.setFixedWidth(186)
    nav.setObjectName("sidebar")
    nav.setIconSize(QSize(18,18))
    stack=QStackedWidget()
    layout.addWidget(nav)
    layout.addWidget(stack,1)
    groups=["display","wall","sound","net","system"]
    for title in ["Ecrã","Fundo","Som","Rede","Sistema"]:
        from PyQt6.QtWidgets import QListWidgetItem
        nav.addItem(QListWidgetItem(icon(["display","photos","audio","net","settings"][nav.count()])," "+title))
    def section(title):
        w=QWidget()
        stack.addWidget(w)
        box=QVBoxLayout(w)
        box.setContentsMargins(28,6,14,12)
        box.setSpacing(15)
        box.addWidget(label(title,"title"))
        return box
    box=section("Ecrã")
    output=QComboBox()
    modes=QComboBox()
    devices={}
    current={}
    target=None
    for line in run("xrandr","--query").splitlines():
        if line and not line.startswith(" "):
            target=line.split()[0] if " connected" in line else None
            if target: devices[target]=[]
        elif target and re.match(r"^\s+\d+x\d+",line):
            mode=line.split()[0]
            devices[target].append(mode)
            if "*" in line: current[target]=mode
    def select(dev):
        modes.clear()
        modes.addItems(devices.get(dev,[]))
        modes.setCurrentText(current.get(dev,""))
    output.currentTextChanged.connect(select)
    output.addItems(list(devices))
    box.addWidget(label("Monitor"))
    box.addWidget(output)
    box.addWidget(label("Resolução da máquina virtual"))
    box.addWidget(modes)
    if not devices:
        output.setPlaceholderText("Sem monitor detetado")
        modes.setPlaceholderText("Indisponível")
    def apply():
        dev=output.currentText()
        mode=modes.currentText()
        if not dev or not mode: return
        result=run("xrandr","--output",dev,"--mode",mode)
        if result: warn(result)
        else: current[dev]=mode
    actions=row(box)
    actions.addStretch()
    actions.addWidget(button("Aplicar resolução",apply,primary=True))
    box.addStretch()
    box=section("Fundo do ambiente de trabalho")
    def wall(file=None):
        if not file: file=QFileDialog.getOpenFileName(win,"Fundo",str(HOME),"Imagens (*.jpg *.png *.jpeg)")[0]
        if file and not QPixmap(str(file)).isNull():
            data.modify(wall=str(file))
    preview=QLabel()
    preview.setAlignment(Qt.AlignmentFlag.AlignLeft)
    def refresh_preview():
        cfg=data.prefs()
        standard="Eclipse.jpg" if cfg.get("theme","Noite") in ("Noite","Ameixa","Contraste") else "Luz.jpg"
        path=cfg.get("wall") or str(Path(__file__).with_name(standard))
        if path!=preview.property("wall"):
            preview.setProperty("wall",path)
            pic=QPixmap(path)
            if not pic.isNull(): preview.setPixmap(pic.scaledToHeight(170,Qt.TransformationMode.SmoothTransformation))
    refresh_preview()
    timer=QTimer(preview)
    timer.timeout.connect(refresh_preview)
    timer.start(1000)
    box.addWidget(preview)
    box.addWidget(button("Escolher imagem",wall,"photos"))
    box.addWidget(button("Galeria de fundos",lambda:sp.Popen(["vetra","personal","wall"]),"photos"))
    box.addWidget(button("Usar o fundo do tema",lambda:data.modify(wall=None),"updates"))
    box.addStretch()
    box=section("Som")
    volume=QSlider(Qt.Orientation.Horizontal)
    volume.setRange(0,100)
    percent=re.search(r"(\d+)%",run("pactl","get-sink-volume","@DEFAULT_SINK@"))
    volume.setEnabled(bool(percent))
    volume.setValue(int(percent.group(1)) if percent else 0)
    volume.valueChanged.connect(lambda v:sp.Popen(["pactl","set-sink-volume","@DEFAULT_SINK@",f"{v}%"]))
    box.addWidget(label("Volume de saída" if percent else "Sem dispositivo de saída"))
    box.addWidget(volume)
    box.addWidget(button("Silenciar ou ativar som",lambda:run("pactl","set-sink-mute","@DEFAULT_SINK@","toggle"),"audio"))
    box.addStretch()
    box=section("Rede")
    info=label("")
    def network(cmd=None):
        if cmd: run("nmcli","networking",cmd)
        info.setText(run("nmcli","device","status")+"\n\n"+run("ip","-brief","address"))
    network()
    box.addWidget(info)
    box.addWidget(button("Ativar rede",lambda:network("on"),"net"))
    box.addWidget(button("Desativar rede",lambda:network("off")))
    box.addWidget(button("Atualizar",network,"updates"))
    box.addStretch()
    storage_status="Disco pessoal ligado. A pasta pessoal é persistente." if Path("/run/vetra-persistent").exists() else "Sessão Live sem disco. Os dados perdem-se ao desligar."
    box=section("Vetra OS  0.10.0")
    box.addWidget(label(f"Linux {os.uname().release}   ·   {os.uname().machine}\nVetra WM   ·   X11\n\n{storage_status}"))
    box.addWidget(button("Monitor do sistema",lambda:sp.Popen(["vetra","monitor"]),"monitor"))
    box.addWidget(button("Atualizações",lambda:sp.Popen(["vetra","updates"]),"updates"))
    box.addStretch()
    nav.currentRowChanged.connect(stack.setCurrentIndex)
    nav.setCurrentRow(groups.index(args[0]) if args and args[0] in groups else 0)

def monitor():
    status=label("","title")
    column.addWidget(status)
    table=QTableWidget(0,4)
    table.setHorizontalHeaderLabels(["PID","Processo","CPU média","RAM"])
    table.horizontalHeader().setSectionResizeMode(1,QHeaderView.ResizeMode.Stretch)
    table.verticalHeader().hide()
    table.setEditTriggers(QAbstractItemView.EditTrigger.NoEditTriggers)
    column.addWidget(table)
    def refresh():
        values={k:int(v.split()[0]) for k,v in (l.split(":",1) for l in Path("/proc/meminfo").read_text().splitlines())}
        total=values["MemTotal"]/1048576
        used=total-values["MemAvailable"]/1048576
        status.setText(f"Memória    {used:.1f} de {total:.1f} GB")
        lines=run("ps","-eo","pid=,pcpu=,rss=,comm=","--sort=-rss").splitlines()
        table.setRowCount(len(lines))
        for i,line in enumerate(lines):
            pid,cpu,rss,cmd=line.split(None,3)
            for j,text in enumerate((pid,cmd,cpu+"%",f"{int(rss)/1024:.1f} MB")):
                table.setItem(i,j,QTableWidgetItem(text))
    timer=QTimer(table)
    timer.timeout.connect(refresh)
    timer.start(2500)
    refresh()

def terminal():
    from console import Console
    console=Console(name=="updates",args)
    column.addWidget(console)
    win.on_close=console.finish
    console.setFocus()

def unsupported():
    column.addWidget(label("Formato não suportado","title"))
    column.addWidget(label(args[0]))
    column.addStretch()

dispatch={"notes":notes,"calc":calc,"web":web,"photos":viewer,"pdf":viewer,"media":viewer,
 "monitor":monitor,"settings":settings,"display":settings,"terminal":terminal,
 "updates":terminal,"unsupported":unsupported}
if name in extra_titles:
    import extras
    extras.start()
else: dispatch[name]()
win.show()
sys.exit(app.exec())
