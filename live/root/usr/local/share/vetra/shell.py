"""Vetra panel and desktop surfaces."""
import os
import subprocess as sp
import sys
import time
from pathlib import Path
from functools import partial,lru_cache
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
from dock import DockItem,DockPeek
from notch import Notch
from PyQt6.QtGui import QRegion,QPainterPath
from edge import VolumeEdge,ModeEdge
from daypane import setup_calendar
from PyQt6.QtWidgets import QBoxLayout
from notifications import Bell,Delivery,quiet
from notification_menu import NotificationMenu
from session_visibility import Visibility
from switcher import Switcher
from desktop import Desktop
from overview import Scene,LaunchItem,TITLES,normalize,wallpaper
from PyQt6.QtCore import QEvent
from data import STATE,prefs,modify,read_json,write_json
import theme
from material import paint_material
from glass_session import GlassSession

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
         "trash":"Reciclagem","history":"Histórico","tasks":"Tarefas","updates":"Atualizações"}
if "boot=live" in Path("/proc/cmdline").read_text().split(): NAMES["install"]="Instalar o Vetra OS"
APPS = [(label,name,["vetra",name]) for name,label in NAMES.items()]
PINNED = [0,1,6,12,11,9,8,next(i for i,app in enumerate(APPS) if app[1]=="personal")]
CSS = """
QWidget { font: 10pt "Noto Sans"; color: #202630; }
QFrame#sheet { background: #f6f7fa; border: 1px solid #cdd1d9; border-radius: 28px; }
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
@lru_cache(None)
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
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground)
        self.setObjectName("floating")
        frame = QFrame()
        frame.setObjectName("sheet")
        outer = QVBoxLayout(self)
        outer.setContentsMargins(0,0,0,0)
        outer.addWidget(frame)
        self.body = QVBoxLayout(frame)
        self.body.setContentsMargins(22,20,22,17)
        self.body.setSpacing(12)

    def paintEvent(self,event):
        p=QPainter(self)
        paint_material(p,self,desk,theme.colors(desk.cfg)[0],"sheet",24)
        p.end()

    def mousePressEvent(self,event):
        # A click on a popup's own trigger should close it, not replay and reopen.
        trigger=getattr(self,"trigger",None)
        if trigger is not None and trigger.rect().contains(trigger.mapFromGlobal(event.globalPosition().toPoint())):
            self.setAttribute(Qt.WidgetAttribute.WA_NoMouseReplay)
        super().mousePressEvent(event)

    def launch(self, cmd):
        self.hide()
        run(*cmd)

    def present(self, rect, middle=False):
        if hasattr(self,"prepare"):self.prepare()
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
        paint_material(p,self,desk,theme.colors(desk.cfg)[0],"overview")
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

from control_strip import DeviceIO, Fader, QuickRow, StripClock, StatusCluster, output_level, volume_level

class Quick(Sheet):
    def __init__(self):
        super().__init__()
        self.setAccessibleName("Controlos rápidos")
        self.setFixedWidth(382)
        self.body.setContentsMargins(18,16,18,14)
        self.body.setSpacing(11)
        self.io=DeviceIO(self)
        self.generation=0
        self.output=""
        self.muted=None
        self.net_name=""
        self.tiles={}

        def utility(symbol,title,action):
            b=button(symbol,title,action,18)
            b.setAccessibleName(title)
            b.setFixedSize(32,32)
            b.setFocusPolicy(Qt.FocusPolicy.StrongFocus)
            return b

        head=QHBoxLayout()
        title=label("Controlos rápidos")
        title.setStyleSheet("font-size:14pt;font-weight:600;")
        head.addWidget(title)
        head.addStretch()
        head.addWidget(utility("personal","Personalizar",lambda:self.launch(["vetra","personal"])))
        head.addWidget(utility("settings","Definições",lambda:self.launch(["vetra","settings"])))
        head.addWidget(utility("close","Fechar",self.close))
        self.body.addLayout(head)

        def hairline(layout):
            line=QFrame()
            line.setObjectName("hairline")
            line.setFixedHeight(1)
            layout.addWidget(line)

        hairline(self.body)
        content=QHBoxLayout()
        content.setSpacing(5)
        left=QVBoxLayout()
        left.setSpacing(1)
        self.network=QuickRow("Rede","offline",True)
        self.network.clicked.connect(lambda:self.action("net"))
        left.addWidget(self.network)
        left.addSpacing(2)
        for key,text,sym in (("quiet","Silenciar avisos","events"),("night","Tom noturno","theme"),("dark","Modo escuro","contrast")):
            b=QuickRow(text,sym)
            b.clicked.connect(lambda _,k=key:self.action(k))
            b.setToolTip({"quiet":"Suspender os avisos no ambiente de trabalho","night":"Aplicar um tom mais quente ao fundo","dark":"Alternar entre o tema claro e o escuro"}[key])
            self.tiles[key]=b
            left.addWidget(b)
        left.addStretch()
        content.addLayout(left,1)
        content.addSpacing(4)
        line=QFrame()
        line.setObjectName("hairline")
        line.setFixedWidth(1)
        content.addWidget(line)
        self.light=Fader("sun")
        self.light.setRange(28,100)
        self.light.setSingleStep(1)
        self.light.setPageStep(5)
        self.light.setToolTip("Brilho do ecrã por software")
        self.light.valueChanged.connect(self.brightness)
        self.vol=Fader("audio")
        self.vol.setRange(0,100)
        self.vol.setPageStep(5)
        self.vol.valueChanged.connect(self.volume)
        content.addWidget(self.light)
        content.addWidget(self.vol)
        self.body.addLayout(content)
        hairline(self.body)
        foot=QHBoxLayout()
        foot.setSpacing(5)
        for key,text,sym in (("display","Ecrã","display"),("sound","Som","audio")):
            b=QPushButton(icon(sym),"  "+text)
            b.setIconSize(QSize(16,16))
            b.setMinimumHeight(30)
            b.clicked.connect(lambda _,k=key:self.action(k))
            foot.addWidget(b)
        foot.addStretch()
        self.reset=utility("sun","Repor brilho",lambda:self.light.setValue(100))
        self.mute=utility("audio","Silenciar ou ativar som",self.toggleMute)
        foot.addWidget(self.reset)
        foot.addWidget(self.mute)
        self.body.addLayout(foot)
        self.light.setEnabled(False)
        self.vol.setEnabled(False)
        self.mute.setEnabled(False)
        self.reset.setEnabled(False)

    def toggleMute(self):
        if not self.mute.isEnabled(): return
        gen=self.generation
        self.mute.setEnabled(False)
        def after(_):
            if gen==self.generation and self.isVisible():
                self.io.query(("pactl","get-sink-mute","@DEFAULT_SINK@"),lambda text:self.muteState(text) if gen==self.generation else None)
        self.io.query(("pactl","set-sink-mute","@DEFAULT_SINK@","toggle"),after)

    def muteState(self,text):
        self.muted=text.strip().lower().endswith("yes") if text.strip() else None
        self.vol.kind="mute" if self.muted is True else "audio"
        self.mute.setIcon(icon(self.vol.kind))
        self.mute.setEnabled(self.muted is not None and self.vol.isEnabled())
        self.mute.setToolTip("Ativar som" if self.muted else "Silenciar som")
        self.mute.setAccessibleName(self.mute.toolTip())
        self.vol.update()
        if hasattr(self,"onSound"): self.onSound(self.vol.kind if self.muted is not None else None)

    def brightness(self,value):
        if self.output and self.light.isEnabled():
            self.io.write("display",("xrandr","--output",self.output,"--brightness",f"{value/100:.2f}"))
    def volume(self,value):
        if self.vol.isEnabled():
            self.io.write("volume",("pactl","set-sink-volume","@DEFAULT_SINK@",f"{value}%"))

    def action(self,key):
        cfg=prefs()
        if key in ("net","sound","display"):
            self.launch(["vetra","settings",key])
            return
        if key=="dark":
            modify(theme="Pérola" if QColor(theme.colors(cfg)[0]).lightness()<128 else "Noite")
            APP.refresh_theme()
        elif key=="quiet": modify(quiet=not quiet(cfg),quiet_until=0)
        else: modify(**{key:not cfg.get(key)})
        self.paint_tiles()
        desk.refresh()

    def paint_tiles(self):
        cfg=prefs()
        for key,b in self.tiles.items():
            b.setChecked(bool(QColor(theme.colors(cfg)[0]).lightness()<128 if key=="dark" else quiet(cfg) if key=="quiet" else cfg.get(key)))
            b.update()
        self.update()

    def refreshDevices(self):
        gen=self.generation
        def listen(args,callback):
            self.io.query(args,lambda text:callback(text) if gen==self.generation and self.isVisible() else None)
        def light(text):
            self.output,value=output_level(text)
            self.light.setEnabled(bool(self.output))
            self.reset.setEnabled(bool(self.output))
            if value is not None:
                self.light.blockSignals(True)
                self.light.setRange(min(28,value),max(100,value))
                self.light.setValue(value)
                self.light.blockSignals(False)
            self.light.setToolTip("Brilho por software: "+self.output if self.output else "Brilho indisponível neste ecrã")
            self.light.update()
        def volume(text):
            level=volume_level(text)
            self.vol.setEnabled(level is not None)
            self.mute.setEnabled(level is not None and self.muted is not None)
            self.vol.setToolTip("Volume do dispositivo de saída" if level is not None else "Sem dispositivo de som disponível")
            if level is not None:
                self.vol.blockSignals(True)
                self.vol.setMaximum(max(100,level))
                self.vol.setValue(level)
                self.vol.blockSignals(False)
            self.vol.update()
        def network(text):
            # Also exclude virtual loopbacks with localized connection names.
            records=[r.partition(":") for r in text.splitlines()]
            active=next(((typ,name.replace(r"\:",":").replace("\\\\","\\")) for typ,_,name in records if typ not in ("","loopback") and name),"")
            if active:
                typ,self.net_name=active
                self.network.symbol="net" if typ in ("wifi","802-11-wireless") else "ethernet"
            else:
                self.net_name="Sem ligação"
                self.network.symbol="offline"
            self.network.detail=self.net_name
            self.network.setAccessibleName("Rede: "+self.net_name)
            self.network.setToolTip(self.net_name+" · Abrir definições de rede")
            self.network.update()
        listen(("xrandr","--verbose"),light)
        listen(("pactl","get-sink-volume","@DEFAULT_SINK@"),volume)
        listen(("pactl","get-sink-mute","@DEFAULT_SINK@"),self.muteState)
        listen(("nmcli","-t","-f","TYPE,NAME","connection","show","--active"),network)

    def present(self,rect):
        self.generation+=1
        self.setFixedWidth(min(382,max(318,rect.width()-12)))
        self.output=""
        self.muted=None
        self.network.detail="A verificar…"
        self.light.setEnabled(False)
        self.reset.setEnabled(False)
        self.vol.setEnabled(False)
        self.mute.setEnabled(False)
        self.paint_tiles()
        super().present(rect)
        if hasattr(self,"trigger"): self.trigger.setExpanded(True)
        self.refreshDevices()

    def hideEvent(self,event):
        self.generation+=1
        if hasattr(self,"trigger"): self.trigger.setExpanded(False)
        super().hideEvent(event)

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

    def materialRadius(self):
        value=self.property("vetraMaterialRadius")
        return float(value) if value is not None else (21. if self.height()>40 else 15.)

    def paintEvent(self,event):
        p=QPainter(self)
        role=self.property("vetraMaterialRole") or ("dock" if self.height()>40 else "top")
        if role=="top":
            p.fillRect(event.rect(),Qt.GlobalColor.black)
        else:
            paint_material(p,self,desk,theme.colors(desk.cfg)[0],role,self.materialRadius())
        p.end()

    def resizeEvent(self,event):
        super().resizeEvent(event)
        # Inverted outer shoulders meet the physical edges of the screen.
        w,h=self.width(),self.height()
        path=QPainterPath()
        path.moveTo(0,0)
        if self.objectName()=="status":
            path.lineTo(w,0)
            path.lineTo(w,h)
            path.lineTo(31,h)
            path.quadTo(12,h,12,h-19)
            path.quadTo(12,0,0,0)
        else:
            path.lineTo(w,0)
            path.quadTo(w-12,0,w-12,h-19)
            path.quadTo(w-12,h,w-31,h)
            path.lineTo(0,h)
        path.closeSubpath()
        self.setMask(QRegion(path.toFillPolygon().toPolygon()))

class Space(QPushButton):
    """Expand only the active workspace, retaining a stable hit area for the others."""
    def __init__(self,n):
        super().__init__()
        self.setFixedSize(30,30)
        self.setAccessibleName(TITLES[n])
        self.number=n
        self.amount=0.
        self.setCursor(Qt.CursorShape.PointingHandCursor)
    def paintEvent(self,e):
        from PyQt6.QtGui import QFont
        p=QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        r=QRectF(self.rect()).adjusted(1.0,2.0,-1.0,-2.0)
        ink=QColor("#f4f4f5")
        base=QColor(ink)
        base.setAlpha(int(11+24*self.amount) if self.underMouse() else int(36*self.amount))
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(base)
        p.drawRoundedRect(r,13,13)
        f=self.font()
        f.setPointSizeF(8.5)
        f.setWeight(QFont.Weight.DemiBold)
        p.setFont(f)
        p.setPen(ink)
        p.setOpacity(.64+.36*self.amount)
        p.drawText(QRectF(1,0,29,self.height()),Qt.AlignmentFlag.AlignCenter,f"{self.number+1:02}")
        if self.amount>.02:
            p.setOpacity(self.amount)
            line=QColor(ink)
            line.setAlpha(70)
            p.setPen(QPen(line,1))
            p.drawLine(31,10,31,20)
            f.setPointSizeF(9.5)
            p.setFont(f)
            p.setPen(ink)
            p.setClipRect(self.rect().adjusted(36,0,-2,0))
            p.drawText(QRectF(36,0,62,self.height()),Qt.AlignmentFlag.AlignCenter,TITLES[self.number])
        p.end()

class Panel(Island):
    def __init__(self):
        super().__init__(60)
        self.setProperty("vetraMaterialRadius",21)
        self.setAccessibleName("Estante de aplicações")
        self.row.setDirection(QBoxLayout.Direction.TopToBottom)
        ink=self.palette()
        for role in (ink.ColorRole.WindowText,ink.ColorRole.ButtonText): ink.setColor(role,QColor("#f4f4f5"))
        self.setPalette(ink)
        self.row.setSpacing(2)
        self.row.setContentsMargins(2,5,12,5)
        self.peek=DockPeek(self,lambda wid:run("wmctrl","-ia",hex(wid)))
        self.windowInfo={}
        self.overflowKeys=[]
        self.previewMeta={}
        self.launcher=Launcher()
        self.quick=Quick()
        self.calendar=Sheet()
        setup_calendar(self.calendar,desk,lambda:self.notch.openList())
        self.brand=Island()
        self.brand.setFixedWidth(199)
        self.brand.row.setContentsMargins(6,0,26,0)
        self.spaces=[]
        self.workspace=None
        for group in (self.brand,):
            group.setPalette(self.palette())
        for n in range(3):
            b=Space(n)
            b.setToolTip(f"{TITLES[n]}  ·  Super + {n+1}")
            b.clicked.connect(lambda _,i=n:run("wmctrl","-s",str(i)))
            self.brand.row.addWidget(b)
            self.spaces.append(b)
        self.row.addWidget(DockItem("grid","Visão geral",lambda:self.toggle(self.launcher),utility=True))
        tasks=DockItem("tasks","Vista de tarefas",lambda:self.activate("tasks"),utility=True)
        tasks.groupKey="tasks"
        self.row.addWidget(tasks)
        sep=QFrame()
        sep.setFixedSize(24,1)
        sep.setStyleSheet("background:rgba(143,140,170,100);")
        self.row.addWidget(sep,0,Qt.AlignmentFlag.AlignHCenter)
        self.row.addSpacing(3)
        self.railSpacer=self.row.count()
        self.row.addStretch(0)
        self.pins={"tasks":tasks}
        def pin(i):
            name,image,cmd=APPS[i]
            b=DockItem(image,name,partial(self.activate,i))
            b.groupKey=i
            self.pins[i]=b
            self.row.addWidget(b)
        for i in PINNED[:-2]:pin(i)
        self.extra={}
        self.overflow=DockItem("more","Outras aplicações",self.showOverflow,utility=True)
        self.overflow.hide()
        self.row.addWidget(self.overflow)
        self.row.addStretch()
        for i in PINNED[-2:]:pin(i)
        self.tray=Island()
        self.tray.setObjectName("status")
        self.tray.setPalette(self.palette())
        tray=self.tray.row
        tray.setSpacing(4)
        tray.setContentsMargins(14,0,10,0)
        self.visibility=Visibility(self)
        self.alerts=Bell(lambda:self.notificationMenu.toggle())
        self.notificationMenu=NotificationMenu(self.alerts,self.visibility.obscured,
            lambda p,w:paint_material(p,w,desk,theme.colors(desk.cfg)[0],"sheet",19))
        self.delivery=Delivery(self.alerts,self.notificationMenu.present,self.visibility.obscured,self.notificationMenu.isVisible)
        self.switcher=Switcher(D,ROOT,atom,self.visibility.obscured)
        def privacy():
            hidden=self.delivery.privacy()
            if hasattr(self,"notch") and self.notch.isHidden()!=hidden:
                self.notch.syncPrivacy(hidden)
            if hidden:
                if hasattr(self,"volume_edge"):self.volume_edge.dismiss()
                if hasattr(self,"modes"):self.modes.dismiss()
                self.notificationMenu.dismissPrivate()
                self.calendar.hide()
                if self.peek.pending or self.peek.isVisible(): self.peek.dismiss()
                if self.switcher.isVisible(): self.switcher.sync()
        self.privacy=privacy
        if hasattr(self.visibility,"changed"):self.visibility.changed.connect(self.privacy)
        self._switch_atom=atom("_VETRA_SWITCHER")
        ROOT.change_attributes(event_mask=X.PropertyChangeMask)
        tray.addWidget(self.alerts)
        self.network=StatusCluster()
        self.network.clicked.connect(lambda:self.toggle(self.quick))
        tray.addWidget(self.network)
        self.next_status=0
        self.next_audio=0
        self.quick.onSound=self._audio_state
        self.clock=StripClock()
        self.clock.clicked.connect(lambda:self.toggle(self.calendar))
        tray.addWidget(self.clock)
        self.quick.trigger=self.network
        self.calendar.trigger=self.clock
        self.notch=Notch(FLAGS,self.visibility.obscured,lambda cmd:run(*cmd))
        self.volume_edge=VolumeEdge(FLAGS,self.visibility.obscured,self.quick.io)
        self.volume_edge.levelChanged.connect(self.syncVolume)
        self.modes=ModeEdge(FLAGS,self,lambda index:run("wmctrl","-s",str(index)))
        desk.surfaces=[self,self.notch,self.brand,self.tray,self.quick,self.calendar,self.launcher,self.notificationMenu]
        self.groups={}
        self.tick()
        self.win=D.create_resource_object("window",int(self.winId()))
        for surface in (self,self.brand,self.tray,self.notch):
            window=D.create_resource_object("window",int(surface.winId()))
            window.change_property(atom("_NET_WM_WINDOW_TYPE"),Xatom.ATOM,32,[atom("_NET_WM_WINDOW_TYPE_DOCK")])
        self.position()
        self.brand.show()
        self.tray.show()
        APP.primaryScreen().geometryChanged.connect(self.position)
        APP.primaryScreen().logicalDotsPerInchChanged.connect(self.position)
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
            event=D.next_event()
            if event.type==X.KeyPress:
                self.toggle(self.launcher)
            elif event.type==X.PropertyNotify and event.atom==self._switch_atom:
                self.switcher.sync()

    def toggle(self,sheet):
        self.peek.dismiss()
        self.volume_edge.dismiss()
        self.modes.dismiss()
        if self.notch.open:self.notch.expand(False)
        if sheet.isVisible():
            sheet.close()
        else:
            sheet.present(APP.primaryScreen().geometry())

    def position(self,*_):
        r=APP.primaryScreen().geometry()
        # X11 and its work area use physical pixels, Qt measures the bars in
        # logical pixels. Publish the same reservation the shell actually uses.
        ratio=APP.primaryScreen().devicePixelRatio()
        insets=(round(48*ratio),0,round(64*ratio))
        if insets!=getattr(self,"_published_insets",None):
            self._published_insets=insets
            self.win.change_property(atom("_NET_WM_STRUT"),Xatom.CARDINAL,32,[insets[2],0,insets[0],0])
            ROOT.change_property(atom("_VETRA_PANEL_INSETS"),Xatom.CARDINAL,32,insets)
            D.flush()
        self.peek.dismiss()
        self.volume_edge.dismiss()
        self.modes.dismiss()
        for popup in (self.quick,self.calendar,self.notificationMenu):
            if popup.isVisible():popup.hide()
        self.notch.fit()
        self.notch.tick()
        self.align()

    def markSpace(self,current,initial):
        # All three widths share a clock and a constant 73-pixel budget.
        # A reversal interpolates from the exact current proportions.
        start=[b.amount for b in self.spaces]
        def frame(t):
            previous=0
            total=0.
            for n,b in enumerate(self.spaces):
                b.amount=start[n]*(1-t)+float(n==current)*t
                total+=b.amount
                boundary=round(73*total)
                width=30+boundary-previous
                if width!=b.width(): b.setFixedWidth(width)
                previous=boundary
                b.update()
        if initial: frame(1.)
        else: tween(self.brand,"_marker",235,frame)

    def align(self):
        r=APP.primaryScreen().geometry()
        self.tray.adjustSize()
        self.brand.row.activate()
        self.brand.move(r.left()+64,r.top())
        self.tray.move(r.right()+1-self.tray.width(),r.top())
        items=[self.row.itemAt(i).widget() for i in range(self.row.count())]
        icons=[b for b in items if isinstance(b,DockItem) and b is not self.overflow]
        capacity=max(5,(r.height()-22)//46)
        more=len(icons)>capacity
        shown=icons if not more else icons[:capacity-3]+icons[-2:]
        self.overflowKeys=[b.groupKey for b in icons if b not in shown and b.groupKey is not None]
        size=min(48,max(32,(r.height()-23)//(len(shown)+int(more))-2))
        for b in icons:
            visible=b in shown
            if b.isHidden()==visible: b.setVisible(visible)
            if b.height()!=size: b.setFixedHeight(size)
        self.overflow.setFixedHeight(size)
        self.overflow.setVisible(more)
        self.railAlignment=desk.cfg.get("align","left")
        self.row.setStretch(self.railSpacer,int(self.railAlignment=="center"))
        self.row.setStretch(self.row.indexOf(self.overflow)+1,1)
        self.row.activate()
        self.setFixedSize(64,r.height())
        if not hasattr(self,"_glide") or self._glide is None or not self._glide.state().value:
            self.move(r.left(),r.top())

    def paintEvent(self,event):
        p=QPainter(self)
        p.fillRect(self.rect(),QColor("#000000"))
        p.end()

    def resizeEvent(self,event):
        QWidget.resizeEvent(self,event)
        h=self.height()
        path=QPainterPath()
        path.moveTo(0,0)
        path.lineTo(64,0)
        path.lineTo(64,40)
        path.quadTo(54,41,54,60)
        path.lineTo(54,h-18)
        path.quadTo(54,h,64,h)
        path.lineTo(0,h)
        path.closeSubpath()
        self.setMask(QRegion(path.toFillPolygon().toPolygon()))

    def hover(self,item):
        if hasattr(self,"visibility") and (self.visibility.obscured() or APP.activePopupWidget()):item=None
        items=[self.row.itemAt(i).widget() for i in range(self.row.count())]
        icons=[w for w in items if isinstance(w,DockItem) and not w.isHidden()]
        index=icons.index(item) if item in icons else -3
        for i,b in enumerate(icons):
            b.hoverTo(1. if i==index else .14 if abs(i-index)==1 else 0.)
        self.peek.schedule(item)

    def peekRecords(self,item):
        keys=self.overflowKeys if item is self.overflow else [item.groupKey]
        now=time.monotonic()
        result=[]
        for key in keys:
            for wid in self.groups.get(key,[]):
                info=self.windowInfo.get(wid)
                if info is None: continue
                prev=self.previewMeta.get(wid)
                if not prev or prev[0]<now:
                    # Query only the hovered group, and bound title reads to 512 bytes.
                    window=D.create_resource_object("window",int(wid))
                    try:
                        raw=window.get_property(atom("_NET_WM_NAME"),X.AnyPropertyType,0,128)
                        title=bytes(raw.value).decode("utf8","replace") if raw is not None else ""
                        prop=window.get_property(atom("_NET_WM_PID"),Xatom.CARDINAL,0,1)
                        pid=int(prop.value[0]) if prop is not None and len(prop.value) else 0
                    except (error.XError,UnicodeError,TypeError,IndexError):
                        continue
                    prev=(now+1.5,title or NAMES.get(info["key"],info["key"]),pid)
                    self.previewMeta[wid]=prev
                result.append({**info,"title":prev[1],"pid":prev[2]})
        return result

    def showOverflow(self):
        self.peek.schedule(self.overflow)
        self.peek.openTimer.stop()
        self.peek.present()

    def activate(self,i):
        self.peek.dismiss()
        windows=self.groups.get(i,[])
        if not windows:
            if i in PINNED: run(*APPS[i][2])
            elif i in NAMES: run("vetra",i)
            return
        if self.active in windows and len(windows)==1:
            run("xdotool","windowminimize",str(self.active))
        else:
            n=(windows.index(self.active)+1)%len(windows) if self.active in windows else 0
            run("wmctrl","-ia",hex(windows[n]))

    def visibilityForModes(self):
        return desk.cfg.get("edge_modes",True)

    def syncVolume(self,level,muted):
        self.modes.dismiss()
        self._audio_state("mute" if muted else "audio")
        q=self.quick
        if not q.isVisible() or q.vol.isSliderDown() or "volume" in q.io.active:return
        q.vol.blockSignals(True)
        q.vol.setMaximum(max(100,level))
        q.vol.setValue(level)
        q.vol.blockSignals(False)
        if q.muted!=muted:q.muteState("yes" if muted else "no")

    def _audio_state(self,kind):
        if self.network.sound!=kind:
            self.network.sound=kind
            self.network.update()

    def link_up(self,path):
        try: return path.read_text().strip()=="up"
        except OSError: return False

    def tick(self):
        self.hotkey()
        self.privacy()
        if self.quick.isVisible():
            mute=self.quick.tiles["quiet"]
            active=bool(quiet(prefs()))
            if mute.isChecked()!=active:mute.setChecked(active)
        shadows=[]
        if time.monotonic()>=self.next_status:
            self.next_status=time.monotonic()+3
            interfaces=[p.parent.name for p in Path("/sys/class/net").glob("*/operstate") if p.parent.name!="lo" and self.link_up(p)]
            kind="net" if any((Path("/sys/class/net")/i/"wireless").is_dir() for i in interfaces) else ("ethernet" if interfaces else "offline")
            if self.network.network!=kind:
                self.network.network=kind
                self.network.update()
            self.network.setToolTip(("Rede: "+", ".join(interfaces) if interfaces else "Sem ligação à rede")+" · Controlos rápidos")
        if time.monotonic()>=self.next_audio and not self.quick.isVisible():
            self.next_audio=time.monotonic()+12
            self.quick.io.query(("pactl","get-sink-mute","@DEFAULT_SINK@"),lambda text:self._audio_state(("mute" if text.lower().strip().endswith("yes") else "audio") if text.strip() else None))
        now=datetime.now()
        month="jan fev mar abr mai jun jul ago set out nov dez".split()[now.month-1]
        self.clock.setTime(f"{now.day} {month}",now.strftime("%H:%M"))
        prop=ROOT.get_full_property(atom("_NET_CURRENT_DESKTOP"),Xatom.CARDINAL)
        current=prop.value[0] if prop is not None and len(prop.value) else 0
        if current!=self.workspace:
            self.markSpace(current,self.workspace is None)
            self.workspace=current
            if current in (0,1,2) and desk.space!=current:
                desk.space=current
                desk.refresh()

        fullscreen=False
        self.groups={}
        self.windowInfo={}
        prop=ROOT.get_full_property(atom("_NET_ACTIVE_WINDOW"),Xatom.WINDOW)
        self.active=prop.value[0] if prop is not None and len(prop.value) else 0
        prop=ROOT.get_full_property(atom("_NET_CLIENT_LIST"),Xatom.WINDOW)
        if prop is not None:
            for wid in prop.value:
                window=D.create_resource_object("window",wid)
                try:
                    viewable=window.get_attributes().map_state==X.IsViewable
                    if viewable:
                        g=window.get_geometry()
                        shadows.append((g.x,g.y,g.width,g.height))
                    kind=window.get_full_property(atom("_NET_WM_WINDOW_TYPE"),Xatom.ATOM)
                    if kind is not None and atom("_NET_WM_WINDOW_TYPE_NORMAL") not in kind.value:
                        continue
                    state=window.get_full_property(atom("_NET_WM_STATE"),Xatom.ATOM)
                    if state and wid==self.active and atom("_NET_WM_STATE_FULLSCREEN") in state.value:fullscreen=True
                    if state and atom("_NET_WM_STATE_SKIP_TASKBAR") in state.value:
                        continue
                    cls=(window.get_wm_class() or ("",))[-1].lower().split(".")[-1]
                    if not cls or cls=="shell": continue
                    name=cls.removeprefix("vetra-")
                except (error.XError,UnicodeError,TypeError,IndexError):
                    continue
                i=next((k for k in PINNED if APPS[k][1]==name),name)
                self.groups.setdefault(i,[]).append(wid)
                self.windowInfo[wid]={"wid":int(wid),"key":name,"viewable":viewable}
        self.modes.poll(fullscreen)
        if self.previewMeta:
            self.previewMeta={wid:meta for wid,meta in self.previewMeta.items()
                              if self.peek.isVisible() and wid in self.windowInfo}
        if shadows!=desk.shadows:
            desk.shadows=shadows
            desk.update()
        changed=False
        for i,b in list(self.extra.items()):
            if i not in self.groups:
                self.peek.forget(b)
                b.hide()
                changed=True
                self.row.removeWidget(b)
                b.deleteLater()
                del self.extra[i]
        for i in self.groups:
            if i not in self.pins and i not in self.extra:
                b=DockItem(i,NAMES.get(i,i),partial(self.activate,i))
                b.groupKey=i
                changed=True
                self.extra[i]=b
                self.row.insertWidget(self.row.indexOf(self.overflow),b)
        for i,b in {**self.pins,**self.extra}.items():
            for name,val in (("opened",i in self.groups),("active",self.active in self.groups.get(i,[]))):
                if b.property(name)!=val:
                    b.setProperty(name,val)
                    b.update()
        if changed or getattr(self,"railAlignment",None)!=desk.cfg.get("align","left"):self.align()
        if self.peek.isVisible(): self.peek.refresh()

if __name__=="__main__":
    desk=Desktop(NAMES)
    desk.show()
    desk.lower()
    panel=Panel()
    glass=GlassSession(APP,D,desk,[panel,panel.brand,panel.tray,panel.quick,panel.calendar,panel.notificationMenu])
    panel.show()
    panel.raise_()
    glide(panel,panel.pos()-QPoint(64,0),panel.pos(),305)
    QTimer.singleShot(900,lambda:(RUNTIME/"vetra-ready").touch())
    sys.exit(APP.exec())
