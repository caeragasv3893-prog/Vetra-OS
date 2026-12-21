"""Vetra panel and desktop surfaces."""
import os
import subprocess as sp
import sys
import time
from pathlib import Path
from functools import partial
from datetime import datetime
from art import icon
from window import rounded
from PyQt6.QtGui import QPixmap,QPainter,QColor
from Xlib import X, XK, Xatom, display, error
from PyQt6.QtCore import Qt, QTimer, QSize, QSocketNotifier, QPoint
from PyQt6.QtGui import QIcon,QPen,QLinearGradient
from PyQt6.QtCore import QRectF
from motion import glide,tween
from PyQt6.QtWidgets import (QApplication, QWidget, QLabel, QPushButton, QToolButton,
    QLineEdit, QSlider, QFrame, QHBoxLayout, QVBoxLayout, QGridLayout, QCalendarWidget)
from desktop import Desktop
from overview import Scene,LaunchItem,TITLES,normalize,wallpaper
from PyQt6.QtCore import QEvent
from data import STATE,prefs,modify,read_json,write_json
import theme

HOME = Path.home()
RUNTIME = Path(os.environ["XDG_RUNTIME_DIR"])
APP = QApplication(sys.argv)
APP.setQuitOnLastWindowClosed(False)
APP.setStyle("Fusion")

START = "/usr/share/icons/hicolor/scalable/apps/vetra.svg"
NAMES = {"files":"Ficheiros", "web":"Navegador","mail":"Correio","writer":"Escrever","tables":"Tabelas","slides":"Slides",
         "notes":"Notas","store":"Loja","settings":"Definições","terminal":"Terminal","calc":"Calculadora","media":"Multimédia",
         "photos":"Imagens","agenda":"Calendário","capture":"Captura","voice":"Gravador","pdf":"PDF","archive":"Arquivo",
         "monitor":"Monitor","devices":"Dispositivos","display":"Ecrã","personal":"Personalizar","backup":"Cópias","remote":"Remoto",
         "trash":"Reciclagem","events":"Avisos","history":"Histórico","tasks":"Tarefas","updates":"Atualizações"}
APPS = [(label,name,["vetra",name]) for name,label in NAMES.items()]
PINNED = [0,1,6,12,11,9,8]
CSS = """
QWidget { font: 10pt "Noto Sans"; color: #202630; }
QFrame#sheet { background: #f6f7fa; border: 1px solid #cdd1d9; border-radius: 20px; }
QToolButton,QPushButton { background: transparent; padding: 5px; border: 0; border-radius: 9px; }
QToolButton:hover,QPushButton:hover { background: #e4e8f1; }
QToolButton:pressed,QPushButton:pressed { background: #d3ddf2; }
QLabel#heading { font-size: 10pt; font-weight: 600; }
QLabel#hint { color: #526078; font-size: 9pt; }
QLineEdit { background: white; border: 1px solid #d3d8e2; border-radius: 19px; padding: 8px 17px; }
QLineEdit:focus { border-color: #476fd7; }
QSlider::groove:horizontal { height: 5px; background: #ccd2db; border-radius:2px; }
QSlider::sub-page:horizontal { background: #3864d6; border-radius:2px; }
QSlider::handle:horizontal { background:white; border:1px solid #b4bcc9; width:17px; margin:-7px 0; border-radius:9px; }
"""
theme.apply(APP,CSS)
D = display.Display()
ROOT = D.screen().root
def atom(name):
    return D.intern_atom(name)

def read(*cmd):
    try:
        return sp.check_output(cmd, text=True, timeout=1, stderr=sp.DEVNULL).strip()
    except (OSError, sp.SubprocessError):
        return ""

def run(*cmd):
    sp.Popen(cmd, start_new_session=True, stdout=sp.DEVNULL, stderr=sp.DEVNULL)

def button(name, tip, fn, size=24):
    b = QToolButton()
    b.setToolTip(tip)
    b.setIcon(icon(name,name in NAMES and size>=28))
    b.setIconSize(QSize(size,size))
    b.clicked.connect(lambda: fn())
    b.setFocusPolicy(Qt.FocusPolicy.NoFocus)
    return b

def label(text, style="heading"):
    l = QLabel(text)
    l.setObjectName(style)
    return l

class Sheet(QWidget):
    def __init__(self):
        super().__init__(None, Qt.WindowType.Popup | Qt.WindowType.FramelessWindowHint)
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground, False)
        self.setObjectName("floating")
        frame = QFrame()
        frame.setObjectName("sheet")
        outer = QVBoxLayout(self)
        outer.setContentsMargins(0,0,0,0)
        outer.addWidget(frame)
        self.body = QVBoxLayout(frame)
        self.body.setContentsMargins(22,20,22,17)
        self.body.setSpacing(12)
        self.setAttribute(Qt.WidgetAttribute.WA_OpaquePaintEvent)

    def paintEvent(self,e):
        # Tint the cached wallpaper only. Never copy other windows or user data.
        p=QPainter(self)
        p.setRenderHints(QPainter.RenderHint.SmoothPixmapTransform | QPainter.RenderHint.Antialiasing)
        r=QRectF(self.rect()).adjusted(.7,.7,-.7,-.7)
        bg=QColor(theme.colors()[0])
        p.fillRect(self.rect(),bg)
        if prefs().get("theme")!="Contraste":
            p.setOpacity(.2 if bg.lightness()<128 else .085)
            pix=desk.image
            p.drawPixmap((desk.width()-pix.width())//2-self.x(),
                         (desk.height()-pix.height())//2-self.y(),
                         pix.width(),pix.height(),desk.soft)
        p.setOpacity(1.)
        p.setPen(QPen(QColor(255,255,255,42 if bg.lightness()<128 else 160),1.2))
        p.drawRoundedRect(r,23,23)
        p.end()

    def launch(self, cmd):
        self.hide()
        run(*cmd)

    def present(self, rect, middle=False):
        self.adjustSize()
        rounded(self,24)
        x = rect.center().x()-self.width()//2 if middle else rect.right()-self.width()-10
        y=min(rect.center().y()-self.height()//2,rect.bottom()-self.height()-102) if middle else rect.top()+50
        target=QPoint(max(rect.x(),x),max(rect.y(),min(y,rect.bottom()-self.height()-4)))
        start=target+QPoint(0,18 if middle else -9)
        self.move(target if APP.still else start)
        self.show()
        self.activateWindow()
        glide(self,start,target)

class Launcher(Sheet):
    def __init__(self):
        QWidget.__init__(self,None,Qt.WindowType.Popup|Qt.WindowType.FramelessWindowHint)
        self.setAttribute(Qt.WidgetAttribute.WA_OpaquePaintEvent)
        self.cursorIndex=-1
        self.result=[]
        self.mode=0
        self.page=0
        self.brand=QLabel(self)
        self.brand.setPixmap(icon(START).pixmap(26,26))
        self.title=label("Visão geral")
        self.title.setParent(self)
        self.title.setStyleSheet("font-weight:600;font-size:12pt;")
        self.tools=[]
        for art,tip,fn in [("personal","Personalizar",lambda:self.launch(["vetra","personal"])),
                           ("settings","Definições",lambda:self.launch(["vetra","settings"])),
                           ("updates","Reiniciar",lambda:self.power("reboot")),
                           ("power","Desligar",lambda:self.power("poweroff")),
                           ("close","Fechar   Esc",self.hide)]:
            b=button(art,tip,fn,20)
            b.setParent(self)
            self.tools.append(b)
        self.canvas=QWidget(self)
        self.canvas.setObjectName("overview")
        self.search=QLineEdit(self.canvas)
        self.search.setObjectName("omni")
        self.search.setClearButtonEnabled(True)
        self.search.addAction(icon("search"),QLineEdit.ActionPosition.LeadingPosition)
        self.search.setPlaceholderText("Pesquisar aplicações, ficheiros e janelas")
        self.search.textChanged.connect(self.filter)
        self.search.returnPressed.connect(self.enter)
        self.search.installEventFilter(self)
        self.scenes=[Scene(i,self) for i in range(3)]
        self.tabs=[]
        for n,t in enumerate(("Fixadas","Todas","Recentes","Janelas")):
            b=QPushButton(t,self.canvas)
            b.setObjectName("shelf")
            b.setFocusPolicy(Qt.FocusPolicy.NoFocus)
            b.setCheckable(True)
            b.clicked.connect(lambda _,i=n:self.category(i))
            self.tabs.append(b)
        self.back=button("back","Anterior",lambda:self.flip(-1),18)
        self.more=button("next","Seguinte",lambda:self.flip(1),18)
        self.pages=QLabel(self.canvas)
        self.pages.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.back.setParent(self.canvas)
        self.more.setParent(self.canvas)
        self.buttons=[LaunchItem(i,self) for i in range(12)]
        self.empty=QLabel(self.canvas)
        self.empty.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.hint=QLabel(self)
        self.hint.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.hint.setObjectName("section")
        self.hint.setText("Arrasta uma aplicação para um ambiente    ·    Ctrl + 1, 2 ou 3 para mudar")
        self.ghost=QLabel(self)
        self.ghost.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents)
        self.ghost.hide()
        self.timer=QTimer(self)
        self.timer.timeout.connect(self.windows)

    def arrange(self):
        w,h=self.width(),self.height()
        wide=min(1110,int(w*.88),int(h*1.41))
        small=h<720
        height=min(750,h-(100 if small else 158))
        margin=20 if small else 35
        self.brand.setGeometry(margin,17,28,27)
        self.title.setGeometry(margin+40,16,185,29)
        for i,b in enumerate(reversed(self.tools)):
            b.setGeometry(w-margin-38-i*44,10,38,38)
        self.hint.setGeometry(0,h-(40 if small else 62),w,28)
        self.origin=QPoint((w-wide)//2,(h-height)//2+(8 if small else 0))
        self.canvas.setGeometry(self.origin.x(),self.origin.y(),wide,height)
        sw=min(720,wide-60)
        sh=48 if small else 60
        self.search.setGeometry((wide-sw)//2,0,sw,sh)
        gap=max(13,round(height*.055))
        sy=sh+gap
        ch=min(int(wide*.169),int(height*.298))
        for i,b in enumerate(self.scenes):
            b.setParent(self.canvas)
            b.setGeometry(i*(wide//3)+5,sy,wide//3-10,ch)
            b.show()
        mid=sy+ch+gap
        start=7
        for b in self.tabs:
            width=b.fontMetrics().horizontalAdvance(b.text())+36
            b.setGeometry(start,mid,width,35)
            start+=width+4
        self.back.setGeometry(wide-132,mid,35,35)
        self.pages.setGeometry(wide-96,mid,56,35)
        self.more.setGeometry(wide-43,mid,35,35)
        top=mid+35+gap//2
        bh=(height-top)//2
        for i,b in enumerate(self.buttons):
            b.setParent(self.canvas)
            b.setGeometry(i%6*(wide//6)+3,top+i//6*bh,wide//6-6,bh-3)
            b.show()
        self.empty.setGeometry(0,top,wide,2*bh)

    def paintEvent(self,event):
        p=QPainter(self)
        p.drawPixmap(0,0,self.backdrop)
        p.end()

    def windows(self):
        items=[]
        groups=[[],[],[]]
        prop=ROOT.get_full_property(atom("_NET_CLIENT_LIST_STACKING"),Xatom.WINDOW)
        if prop is not None:
            for wid in reversed(prop.value):
                try:
                    win=D.create_resource_object("window",int(wid))
                    loc=win.get_full_property(atom("_NET_WM_DESKTOP"),Xatom.CARDINAL)
                    if loc is None or loc.value[0]>=3: continue
                    key=(win.get_wm_class() or ("",))[-1].lower().split(".")[-1].removeprefix("vetra-")
                    raw=win.get_full_property(atom("_NET_WM_NAME"),X.AnyPropertyType)
                    text=bytes(raw.value).decode("utf8","replace") if raw else NAMES.get(key,key)
                    if not text or key=="shell": continue
                    groups[loc.value[0]].append(key)
                    items.append((text,key,["wmctrl","-ia",hex(wid)]))
                except (error.XError,UnicodeError,IndexError): continue
        self.openWindows=items
        for i,b in enumerate(self.scenes): b.sync(desk.cfg,groups[i],i==desk.space)
        if (self.mode==3 or self.search.text()) and not self.ghost.isVisible(): self.fill()

    def present(self,rect):
        self.setGeometry(rect)
        self.arrange()
        self.brand.setPixmap(icon(START).pixmap(26,26))
        self.shortcuts=[]
        for f,key in read_json(STATE/"recent.json",[]):
            if Path(f).is_file():
                self.shortcuts.append((Path(f).name,key,["vetra","open",f]))
        self.shortcuts.extend([(p,"files",["vetra","files",str(HOME/p)]) for p in ["Documentos","Transferências","Imagens","Vídeos"]])
        self.windows()
        self.search.actions()[0].setIcon(icon("search"))
        self.category(0)
        self.backdrop=QPixmap(self.size())
        p=QPainter(self.backdrop)
        p.setRenderHint(QPainter.RenderHint.SmoothPixmapTransform)
        p.drawPixmap((self.width()-desk.image.width())//2,(self.height()-desk.image.height())//2,desk.image.width(),desk.image.height(),desk.soft)
        dark=QColor(theme.colors()[0]).lightness()<128
        p.fillRect(self.rect(),QColor(7,8,15,173) if dark else QColor(247,248,255,191))
        p.end()
        self.show()
        self.raise_()
        self.activateWindow()
        self.search.setFocus()
        self.timer.start(1200)
        glide(self.canvas,self.origin+QPoint(0,26),self.origin,310)

    def hideEvent(self,event):
        self.timer.stop()
        self.ghost.hide()
        for b in self.scenes: b.target=False
        for b in self.buttons:
            b.start=None
            b.dragging=False
            b.setDown(False)
        QWidget.hideEvent(self,event)

    def drag(self,item,pos):
        self.ghost.setPixmap(item.icon().pixmap(52,52))
        self.ghost.setGeometry(self.mapFromGlobal(pos).x()-26,self.mapFromGlobal(pos).y()-26,52,52)
        self.ghost.show()
        self.ghost.raise_()
        for b in self.scenes:
            b.target=item.index<len(self.result) and self.result[item.index][2][0]=="vetra" and b.rect().contains(b.mapFromGlobal(pos))
            b.update()

    def drop(self,item,pos):
        self.ghost.hide()
        for b in self.scenes:
            b.target=False
            b.update()
        for b in self.scenes:
            if b.rect().contains(b.mapFromGlobal(pos)) and item.index<len(self.result):
                cmd=self.result[item.index][2]
                if cmd[0]=="vetra": self.switch(b.index,cmd)
                break

    def switch(self,n,cmd=None):
        self.hide()
        run("wmctrl","-s",str(n))
        if cmd:
            def after(attempt=0):
                prop=ROOT.get_full_property(atom("_NET_CURRENT_DESKTOP"),Xatom.CARDINAL)
                if prop is not None and prop.value[0]==n: run(*cmd)
                elif attempt<30: QTimer.singleShot(30,lambda:after(attempt+1))
                else:
                    from data import notify
                    notify("Não foi possível mudar de ambiente.")
            after()

    def category(self,i):
        self.mode=i
        self.search.clear()
        self.filter("")
        self.search.setFocus()

    def filter(self,text):
        self.page=0
        self.cursorIndex=-1
        self.fill()

    def flip(self,step):
        self.page=(self.page+step)%self.total
        self.cursorIndex=-1
        self.fill()

    def fill(self):
        if not hasattr(self,"openWindows"): return
        query=normalize(self.search.text().strip())
        for n,b in enumerate(self.tabs): b.setChecked(not query and n==self.mode)
        if query:
            items=[a for a in self.openWindows+APPS+self.shortcuts if query in normalize(a[0]) or query in a[1]]
            items.append(("Pesquisar ficheiros","search",["vetra","files","--search",self.search.text()]))
        elif self.mode==0:
            items=[(NAMES[k],k,["vetra",k]) for k in prefs().get("pins",list(NAMES)[:12]) if k in NAMES]
        elif self.mode==1: items=sorted(APPS,key=lambda a:normalize(a[0]))
        elif self.mode==2: items=self.shortcuts
        else: items=self.openWindows
        self.total=max(1,(len(items)+11)//12)
        self.page=min(self.page,self.total-1)
        self.pages.setText(f"{self.page+1} / {self.total}")
        for w in (self.pages,self.back,self.more): w.setVisible(self.total>1)
        self.result=items[self.page*12:self.page*12+12]
        self.empty.setVisible(not self.result)
        self.empty.setText("Sem janelas abertas" if self.mode==3 else "Sem resultados")
        if self.cursorIndex>=len(self.result): self.cursorIndex=-1
        for i,b in enumerate(self.buttons):
            b.setEnabled(i<len(self.result))
            if b.isEnabled():
                title,key,cmd=self.result[i]
                b.setIcon(icon(key,True))
                b.setText(title)
                b.setToolTip(title)
            b.update()

    def eventFilter(self,obj,e):
        if e.type()==QEvent.Type.KeyPress:
            key=e.key()
            if key==Qt.Key.Key_Escape:
                if self.search.text(): self.search.clear()
                else: self.hide()
                return True
            if e.modifiers()&Qt.KeyboardModifier.ControlModifier and Qt.Key.Key_1<=key<=Qt.Key.Key_3:
                self.switch(key-Qt.Key.Key_1)
                return True
            if key in (Qt.Key.Key_PageDown,Qt.Key.Key_PageUp):
                self.flip(1 if key==Qt.Key.Key_PageDown else -1)
                return True
            steps={Qt.Key.Key_Down:6,Qt.Key.Key_Up:-6,Qt.Key.Key_Left:-1,Qt.Key.Key_Right:1}
            if key in steps and self.result:
                if self.cursorIndex==-1 and self.search.text() and abs(steps[key])==1: return False
                self.cursorIndex=0 if self.cursorIndex==-1 else (self.cursorIndex+steps[key])%len(self.result)
                for b in self.buttons: b.update()
                return True
        return super().eventFilter(obj,e)

    def mousePressEvent(self,e):
        if e.button()==Qt.MouseButton.LeftButton:
            self.hide()
    def enter(self): self.select(max(0,self.cursorIndex))
    def select(self,i):
        if i<len(self.result): self.launch(self.result[i][2])

    def power(self,action):
        from PyQt6.QtWidgets import QMessageBox
        self.hide()
        verb="Reiniciar" if action=="reboot" else "Desligar"
        question=QMessageBox(QMessageBox.Icon.Question,verb,
            verb+" o Vetra? Os dados sem cópia persistente vão perder-se.")
        yes=question.addButton(verb,QMessageBox.ButtonRole.AcceptRole)
        cancel=question.addButton("Cancelar",QMessageBox.ButtonRole.RejectRole)
        question.setDefaultButton(cancel)
        question.exec()
        if question.clickedButton()==yes:
            run("systemctl",action)

    def options(self,i,pos):
        from PyQt6.QtWidgets import QMenu
        if i>=len(self.result): return
        title,name,cmd=self.result[i]
        if cmd[:2]!=["vetra",name] or len(cmd)!=2 or name not in NAMES: return
        m=QMenu(self)
        links=prefs().get("links",["computer","trash","web","notes"])
        m.addAction("Abrir",lambda:self.launch(cmd))
        if name not in links: m.addAction("Adicionar ao ambiente",lambda:modify(links=links+[name]))
        pins=prefs().get("pins",list(NAMES)[:12])
        if name not in pins:
            def pin():
                modify(pins=[name]+pins[:11])
                self.filter("")
            m.addAction("Fixar em primeiro",pin)
        m.exec(self.buttons[i].mapToGlobal(pos))
        m.deleteLater()

class Fader(QSlider):
    """Direct manipulation of volume and brightness with an embedded readout."""
    def __init__(self,kind):
        super().__init__(Qt.Orientation.Vertical)
        self.kind=kind
        self.setFixedSize(72,194)
        self.setCursor(Qt.CursorShape.SizeVerCursor)
        self.setAccessibleName("Brilho" if kind=="sun" else "Volume")

    def moveTo(self,y):
        amount=max(0.,min(1.,1-y/self.height()))
        self.setValue(round(self.minimum()+(self.maximum()-self.minimum())*amount))

    def mousePressEvent(self,e):
        if e.button()==Qt.MouseButton.LeftButton:
            self.moveTo(e.position().y())
            self.setSliderDown(True)
    def mouseMoveEvent(self,e):
        if self.isSliderDown(): self.moveTo(e.position().y())
    def mouseReleaseEvent(self,e):
        self.setSliderDown(False)

    def paintEvent(self,e):
        from art import cached_icon
        from PyQt6.QtGui import QPainterPath,QFont
        bg,base,fg,hover,tint,ac,muted=theme.colors()
        p=QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        r=QRectF(self.rect()).adjusted(1,1,-1,-1)
        clip=QPainterPath()
        clip.addRoundedRect(r,28,28)
        p.setClipPath(clip)
        p.fillRect(r,QColor(hover if self.underMouse() else base))
        amount=(self.value()-self.minimum())/max(1,self.maximum()-self.minimum())
        edge=round(self.height()*(1-amount))
        dark=QColor(bg).lightness()<128
        color=("#e1e6fd" if self.kind=="sun" else "#a5c7ff") if dark else ("#344478" if self.kind=="sun" else "#315eb4")
        p.setFont(QFont("Noto Sans",10,QFont.Weight.DemiBold))
        def marks(ink):
            p.setPen(QColor(ink))
            p.drawText(QRectF(0,14,self.width(),29),Qt.AlignmentFlag.AlignCenter,f"{self.value()}%" if self.isEnabled() else "—")
            p.drawPixmap((self.width()-24)//2,self.height()-45,cached_icon(self.kind,False,ink).pixmap(24,24))
        marks(fg if self.isEnabled() else muted)
        if self.isEnabled():
            p.setClipRect(0,edge,self.width(),self.height(),Qt.ClipOperation.IntersectClip)
            p.fillRect(r,QColor(color))
            marks(bg)
        p.end()

class Quick(Sheet):
    def __init__(self):
        super().__init__()
        self.setFixedWidth(398)
        self.body.setSpacing(17)
        head=QHBoxLayout()
        title=label("Controlos")
        title.setStyleSheet("font-size:15pt;font-weight:600;")
        head.addWidget(title)
        head.addStretch()
        head.addWidget(button("personal","Personalizar",lambda:self.launch(["vetra","personal"]),19))
        head.addWidget(button("settings","Definições",lambda:self.launch(["vetra","settings"]),20))
        head.addWidget(button("close","Fechar",self.close,17))
        self.body.addLayout(head)
        content=QHBoxLayout()
        content.setSpacing(11)
        left=QVBoxLayout()
        left.setSpacing(4)
        self.tiles={}
        self.status=label("","hint")
        self.network=QPushButton()
        self.network.setIconSize(QSize(21,21))
        self.network.setFixedSize(186,47)
        self.network.setStyleSheet("text-align:left;padding:9px;font-weight:500;")
        self.network.clicked.connect(lambda:self.action("net"))
        left.addWidget(self.network)
        self.tiles["net"]=self.network
        line=QFrame()
        line.setObjectName("hairline")
        line.setFixedHeight(1)
        left.addWidget(line)
        for key,text,image in [("quiet","Silêncio","events"),("night","Luz noturna","theme"),("dark","Modo escuro","contrast")]:
            b=QPushButton(icon(image),"  "+text)
            b.setIconSize(QSize(18,18))
            b.setCheckable(True)
            b.clicked.connect(lambda _,k=key:self.action(k))
            b.setFixedSize(186,42)
            b.setObjectName("quickSwitch")
            self.tiles[key]=b
            left.addWidget(b)
        left.addStretch()
        self.light=Fader("sun")
        self.light.setRange(28,100)
        self.light.setValue(100)
        self.light.valueChanged.connect(self.brightness)
        self.vol=Fader("audio")
        self.vol.setRange(0,100)
        self.vol.valueChanged.connect(lambda v:run("pactl","set-sink-volume","@DEFAULT_SINK@",f"{v}%"))
        content.addLayout(left)
        content.addStretch()
        content.addWidget(self.light)
        content.addWidget(self.vol)
        self.body.addLayout(content)
        footer=QHBoxLayout()
        for key,text,image in [("display","Ecrã","display"),("sound","Som","audio")]:
            b=QPushButton(icon(image),"  "+text)
            b.setFixedHeight(34)
            b.clicked.connect(lambda _,k=key:self.action(k))
            footer.addWidget(b)
            self.tiles[key]=b
        footer.addStretch()
        footer.addWidget(button("sun","Repor brilho",lambda:self.light.setValue(100),18))
        self.mute=button("audio","Silenciar ou ativar som",self.toggleMute,19)
        footer.addWidget(self.mute)
        self.body.addLayout(footer)

    def toggleMute(self):
        run("pactl","set-sink-mute","@DEFAULT_SINK@","toggle")
        QTimer.singleShot(170,self.refreshMute)

    def refreshMute(self):
        muted=read("env","LC_ALL=C","pactl","get-sink-mute","@DEFAULT_SINK@").endswith("yes")
        self.vol.kind="mute" if muted else "audio"
        self.mute.setIcon(icon(self.vol.kind))
        self.vol.update()

    def brightness(self,value):
        if self.output:
            run("xrandr","--output",self.output,"--brightness",str(value/100))

    def action(self,key):
        cfg=prefs()
        if key in ("net","sound","display"): self.launch(["vetra","settings",key])
        elif key=="dark": modify(theme="Pérola" if cfg.get("theme","Noite") in ("Noite","Ameixa","Contraste") else "Noite")
        else: modify(**{key:not cfg.get(key)})
        if key=="dark":
            desk.refresh()
            APP.refresh_theme()
        self.paint_tiles()

    def paint_tiles(self):
        cfg=prefs()
        bg,base,fg,hover,tint,ac,muted=theme.colors(cfg)
        flags={"quiet":cfg.get("quiet"),"night":cfg.get("night"),"dark":cfg.get("theme","Noite") in ("Noite","Ameixa","Contraste"),
               "net":self.status.text()!="Sem ligação à rede","sound":self.vol.isEnabled()}
        for name in ("dark","night","quiet"):
            self.tiles[name].setChecked(bool(flags[name]))
            from art import cached_icon
            self.tiles[name].setIcon(cached_icon({"dark":"contrast","night":"theme","quiet":"events"}[name],False,bg if flags[name] else fg))
        self.network.setIcon(icon("net" if flags["net"] else "offline"))
        title=self.status.text() if flags["net"] else "Sem ligação"
        self.network.setText("  "+self.network.fontMetrics().elidedText(title,Qt.TextElideMode.ElideRight,124))
        self.network.setToolTip(self.status.text())
        self.refreshMute()
        self.update()

    def present(self,rect):
        self.output=next((line.split()[0] for line in read("xrandr","--query").splitlines() if " connected " in line),"")
        self.light.setEnabled(bool(self.output))
        self.light.setToolTip("Brilho por software · depende do adaptador gráfico")
        level=read("pactl","get-sink-volume","@DEFAULT_SINK@")
        vol=next((int(s[:-1]) for s in level.split() if s.endswith("%") and s[:-1].isdigit()),None)
        self.vol.setEnabled(vol is not None)
        self.mute.setEnabled(vol is not None)
        self.vol.setToolTip("Volume" if vol is not None else "Sem dispositivo de som")
        self.vol.blockSignals(True)
        self.vol.setValue(vol or 0)
        self.vol.blockSignals(False)
        network=read("nmcli","-t","-f","NAME","connection","show","--active").splitlines()
        self.status.setText(next((n for n in network if n!="lo"),"Sem ligação à rede"))
        self.paint_tiles()
        super().present(rect)

FLAGS=(Qt.WindowType.FramelessWindowHint | Qt.WindowType.BypassWindowManagerHint |
       Qt.WindowType.WindowStaysOnTopHint | Qt.WindowType.Tool | Qt.WindowType.WindowDoesNotAcceptFocus)

class Island(QWidget):
    def __init__(self, height=40):
        super().__init__(None,FLAGS)
        self.setAttribute(Qt.WidgetAttribute.WA_ShowWithoutActivating)
        self.setFixedHeight(height)
        self.setAttribute(Qt.WidgetAttribute.WA_OpaquePaintEvent)
        self.row=QHBoxLayout(self)
        self.row.setSpacing(2)
        self.row.setContentsMargins(9,0,9,0)

    def paintEvent(self,event):
        p=QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        dark=QColor(theme.colors(desk.cfg)[0]).lightness()<128
        # The X11 shell has no compositor. Sample the same crop and transition
        # as the desktop to keep the menu seamless and the dock softly frosted.
        def layer(image,opacity):
            if image is None or opacity<=0: return
            x=(desk.width()-image.width())//2-self.x()
            y=(desk.height()-image.height())//2-self.y()
            p.setOpacity(opacity)
            p.drawPixmap(x,y,image)
        layer(desk.image,1)
        layer(desk.previous,1-desk.mix)
        p.setOpacity(1.)
        if self.height()>40:
            p.setRenderHint(QPainter.RenderHint.SmoothPixmapTransform)
            p.drawPixmap((desk.width()-desk.image.width())//2-self.x(),
                         (desk.height()-desk.image.height())//2-self.y(),
                         desk.image.width(),desk.image.height(),desk.soft)
            p.fillRect(self.rect(),QColor(8,8,18,70))
            p.setOpacity(1.)
        if self.height()>40:
            shade=QColor(33,34,40,154) if dark else QColor(247,249,250,222)
            p.fillRect(self.rect(),shade)
            r=QRectF(self.rect()).adjusted(.7,.7,-.7,-.7)
            p.setPen(QPen(QColor(255,255,255,53 if dark else 170),1.2))
            p.drawRoundedRect(r,23,23)
        elif Path(desk.last).name not in ("Seda.jpg","Giz.jpg","Eclipse.jpg","Luz.jpg"):
            p.fillRect(self.rect(),QColor(18,21,26,190) if dark else QColor(251,251,253,202))
        elif desk.cfg.get("night"):
            p.fillRect(self.rect(),QColor(255,136,35,42))
        p.end()

    def resizeEvent(self,e):
        if self.height()>40: rounded(self,24)
        elif Path(desk.last).name not in ("Seda.jpg","Giz.jpg","Eclipse.jpg","Luz.jpg"): rounded(self,16)

class Space(QPushButton):
    """Expand only the active workspace, retaining a stable hit area for the others."""
    def __init__(self,n):
        super().__init__()
        self.setFixedSize(30,30)
        self.setAccessibleName(TITLES[n])
        self.number=n
        self.amount=0.
        self.setCursor(Qt.CursorShape.PointingHandCursor)
    def mark(self,active):
        old=self.amount
        def step(t):
            self.amount=old+(float(active)-old)*t
            self.setFixedWidth(30+round(73*self.amount))
            self.update()
        tween(self,"_marker",255,step)
    def paintEvent(self,e):
        p=QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        c=self.palette().windowText().color()
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(c)
        p.setOpacity(.16 if self.underMouse() else .12*self.amount)
        p.drawRoundedRect(self.rect(),15,15)
        p.setOpacity(.66+self.amount*.34)
        if self.amount>.78:
            p.drawEllipse(13,12,6,6)
            p.setPen(c)
            p.drawText(self.rect().adjusted(13,0,0,0),Qt.AlignmentFlag.AlignCenter,TITLES[self.number])
        else:
            p.setPen(c)
            p.drawText(self.rect(),Qt.AlignmentFlag.AlignCenter,str(self.number+1))
        p.end()

class DockItem(QToolButton):
    def __init__(self,key,title,fn):
        super().__init__()
        self.setToolTip(title)
        self.setAccessibleName(title)
        self.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        self.clicked.connect(lambda:fn())
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        self.key=key
        self.pic=icon(key,True)
        self.lift=0.
        self.setFixedSize(61,68)
        self.aim=0.

    def hoverTo(self,value):
        if self.aim==value: return
        self.aim=value
        start=self.lift
        def step(t):
            self.lift=start+(value-start)*t
            self.update()
        tween(self,"_lift",165,step)

    def enterEvent(self,e):
        super().enterEvent(e)
        self.parentWidget().hover(self)

    def leaveEvent(self,e):
        super().leaveEvent(e)
        self.parentWidget().hover(None)

    def paintEvent(self,event):
        p=QPainter(self)
        p.setRenderHints(QPainter.RenderHint.Antialiasing | QPainter.RenderHint.SmoothPixmapTransform)
        size=min(self.width()-3,round(47+6*self.lift)-(4 if self.isDown() else 0))
        x=(self.width()-size)//2
        y=(self.height()-size)//2-1-round(3*self.lift)
        pic=icon(self.key,True) if self.key=="grid" else self.pic
        p.drawPixmap(x,y,size,size,pic.pixmap(size,size))
        if self.property("opened"):
            w=15 if self.property("active") else 4
            p.setPen(Qt.PenStyle.NoPen)
            p.setBrush(self.palette().windowText())
            p.drawRoundedRect((self.width()-w)//2,62,w,3,1,1)
        p.end()

class Panel(Island):
    def __init__(self):
        super().__init__(74)
        self.launcher=Launcher()
        self.quick=Quick()
        self.calendar=Sheet()
        self.calendar.body.addWidget(QCalendarWidget())
        self.calendar.body.addWidget(button("agenda","Abrir calendário",lambda:self.calendar.launch(["vetra","agenda"]),22))
        self.brand=Island()
        logo=QPushButton(icon(START)," Vetra")
        logo.setIconSize(QSize(24,24))
        logo.setStyleSheet("font-weight:600;font-size:11pt;padding:2px 6px;")
        logo.clicked.connect(lambda:self.toggle(self.launcher))
        self.brand.row.addWidget(logo)
        self.brand.row.addSpacing(8)
        self.spaces=[]
        self.workspace=None
        for n in range(3):
            b=Space(n)
            b.setToolTip(f"{TITLES[n]}  ·  Super + {n+1}")
            b.clicked.connect(lambda _,i=n:run("wmctrl","-s",str(i)))
            self.brand.row.addWidget(b)
            self.spaces.append(b)
        self.row.addWidget(DockItem("grid","Visão geral   Ctrl + Esc",lambda:self.toggle(self.launcher)))
        self.row.addWidget(DockItem("tasks","Vista de tarefas",lambda:run("vetra","tasks")))
        sep=QFrame()
        sep.setFixedSize(1,26)
        sep.setStyleSheet("background:rgba(143,140,170,100);")
        self.row.addWidget(sep)
        self.row.addSpacing(3)
        self.pins={}
        for i in PINNED:
            name,image,cmd=APPS[i]
            b=DockItem(image,name,partial(self.activate,i))
            self.pins[i]=b
            self.row.addWidget(b)
        self.extra={}
        self.tray=Island()
        tray=self.tray.row
        tray.addWidget(button("events","Notificações",lambda:run("vetra","events"),17))
        self.network=button("network-wired","Rede e som",lambda:self.toggle(self.quick),17)
        tray.addWidget(self.network)
        self.next_status=0
        tray.addWidget(button("audio-volume-high","Controlos rápidos",lambda:self.toggle(self.quick),18))
        self.clock=QPushButton()
        self.clock.clicked.connect(lambda:self.toggle(self.calendar))
        self.clock.setFixedWidth(136)
        self.clock.setStyleSheet("font-weight:500;")
        tray.addWidget(self.clock)
        desk.surfaces=[self,self.brand,self.tray]
        self.groups={}
        self.tick()
        self.win=D.create_resource_object("window",int(self.winId()))
        for surface in (self,self.brand,self.tray):
            window=D.create_resource_object("window",int(surface.winId()))
            window.change_property(atom("_NET_WM_WINDOW_TYPE"),Xatom.ATOM,32,[atom("_NET_WM_WINDOW_TYPE_DOCK")])
        self.position()
        self.brand.show()
        self.tray.show()
        APP.primaryScreen().geometryChanged.connect(self.position)
        self.watch=QTimer(self)
        self.watch.timeout.connect(self.tick)
        self.watch.start(320)
        key=D.keysym_to_keycode(XK.XK_Escape)
        for flags in (0,X.LockMask,X.Mod2Mask,X.LockMask|X.Mod2Mask):
            ROOT.grab_key(key,X.ControlMask|flags,False,X.GrabModeAsync,X.GrabModeAsync,
                          onerror=lambda *args:True)
        D.sync()
        self.notifier=QSocketNotifier(D.fileno(),QSocketNotifier.Type.Read,self)
        self.notifier.activated.connect(self.hotkey)

    def hotkey(self):
        while D.pending_events():
            if D.next_event().type==X.KeyPress:
                self.toggle(self.launcher)

    def toggle(self,sheet):
        if sheet.isVisible():
            sheet.close()
        else:
            sheet.present(APP.primaryScreen().geometry())

    def position(self,*_):
        r=APP.primaryScreen().geometry()
        self.win.change_property(atom("_NET_WM_STRUT"),Xatom.CARDINAL,32,[0,0,48,100])
        D.flush()
        self.align()

    def align(self):
        r=APP.primaryScreen().geometry()
        self.tray.adjustSize()
        self.brand.adjustSize()
        self.brand.move(r.left()+6,r.top()+3)
        self.tray.move(r.right()-self.tray.width()-5,r.top()+3)
        count=2+len(self.pins)+len(self.extra)
        size=min(61,max(26,(r.width()-64)//count-2))
        for b in self.findChildren(DockItem):
            if b.width()!=size: b.setFixedWidth(size)
        self.row.activate()
        width=self.row.sizeHint().width()
        if width!=self.width(): self.setFixedWidth(width)
        x=r.left()+16 if prefs().get("align")=="left" else r.center().x()-self.width()//2
        if not hasattr(self,"_glide") or self._glide is None or not self._glide.state().value:
            self.move(x,r.bottom()-self.height()-14)

    def hover(self,item):
        items=[self.row.itemAt(i).widget() for i in range(self.row.count())]
        icons=[w for w in items if isinstance(w,DockItem)]
        index=icons.index(item) if item in icons else -3
        for i,b in enumerate(icons):
            b.hoverTo(1. if i==index else .35 if abs(i-index)==1 else 0.)

    def activate(self,i):
        windows=self.groups.get(i,[])
        if not windows:
            if i in PINNED:
                run(*APPS[i][2])
            return
        if self.active in windows and len(windows)==1:
            run("xdotool","windowminimize",str(self.active))
        else:
            n=(windows.index(self.active)+1)%len(windows) if self.active in windows else 0
            run("wmctrl","-ia",hex(windows[n]))

    def link_up(self,path):
        try: return path.read_text().strip()=="up"
        except OSError: return False

    def tick(self):
        self.hotkey()
        shadows=[]
        if time.monotonic()>=self.next_status:
            self.next_status=time.monotonic()+3
            interfaces=[p.parent.name for p in Path("/sys/class/net").glob("*/operstate") if p.parent.name!="lo" and self.link_up(p)]
            self.network.setIcon(icon("net" if interfaces else "offline"))
            self.network.setToolTip(", ".join(interfaces) or "Sem ligação à rede")
        now=datetime.now()
        month="jan fev mar abr mai jun jul ago set out nov dez".split()[now.month-1]
        self.clock.setText(f"{now.day} {month}     {now:%H:%M}")
        prop=ROOT.get_full_property(atom("_NET_CURRENT_DESKTOP"),Xatom.CARDINAL)
        current=prop.value[0] if prop is not None and len(prop.value) else 0
        if current!=self.workspace:
            self.workspace=current
            if current in (0,1,2) and desk.space!=current:
                desk.space=current
                desk.refresh()
            for n,b in enumerate(self.spaces):
                b.mark(n==current)
        self.groups={}
        prop=ROOT.get_full_property(atom("_NET_ACTIVE_WINDOW"),Xatom.WINDOW)
        self.active=prop.value[0] if prop is not None and len(prop.value) else 0
        prop=ROOT.get_full_property(atom("_NET_CLIENT_LIST"),Xatom.WINDOW)
        if prop is not None:
            for wid in prop.value:
                window=D.create_resource_object("window",wid)
                try:
                    if window.get_attributes().map_state==X.IsViewable:
                        g=window.get_geometry()
                        shadows.append((g.x,g.y,g.width,g.height))
                    kind=window.get_full_property(atom("_NET_WM_WINDOW_TYPE"),Xatom.ATOM)
                    if kind is not None and atom("_NET_WM_WINDOW_TYPE_NORMAL") not in kind.value:
                        continue
                    state=window.get_full_property(atom("_NET_WM_STATE"),Xatom.ATOM)
                    if state and atom("_NET_WM_STATE_SKIP_TASKBAR") in state.value:
                        continue
                    cls=(window.get_wm_class() or ("",))[-1].lower().split(".")[-1]
                except (error.XError,UnicodeError):
                    continue
                if not cls or cls=="shell": continue
                name=cls.removeprefix("vetra-")
                i=next((k for k in PINNED if APPS[k][1]==name),name)
                self.groups.setdefault(i,[]).append(wid)
        if shadows!=desk.shadows:
            desk.shadows=shadows
            desk.update()
        for i,b in list(self.extra.items()):
            if i not in self.groups:
                self.row.removeWidget(b)
                b.deleteLater()
                del self.extra[i]
        for i in self.groups:
            if i not in self.pins and i not in self.extra:
                b=DockItem(i,NAMES.get(i,i),partial(self.activate,i))
                self.extra[i]=b
                self.row.addWidget(b)
        for i,b in {**self.pins,**self.extra}.items():
            for name,val in (("opened",i in self.groups),("active",self.active in self.groups.get(i,[]))):
                if b.property(name)!=val:
                    b.setProperty(name,val)
                    b.style().unpolish(b)
                    b.style().polish(b)
                    b.update()
        self.align()

if __name__=="__main__":
    desk=Desktop(NAMES)
    desk.show()
    desk.lower()
    panel=Panel()
    panel.show()
    panel.raise_()
    glide(panel,panel.pos()+QPoint(0,68),panel.pos(),305)
    QTimer.singleShot(900,lambda:(RUNTIME/"vetra-ready").touch())
    sys.exit(APP.exec())
