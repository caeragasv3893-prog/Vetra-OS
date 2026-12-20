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
from PyQt6.QtCore import Qt, QTimer, QSize, QSocketNotifier, QPropertyAnimation, QEasingCurve, QPoint
from PyQt6.QtGui import QIcon
from PyQt6.QtWidgets import (QApplication, QWidget, QLabel, QPushButton, QToolButton,
    QLineEdit, QSlider, QFrame, QHBoxLayout, QVBoxLayout, QGridLayout, QCalendarWidget)
from desktop import Desktop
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
PINNED = [0,1,2,7,8]
CSS = """
QWidget { font: 10pt "Noto Sans"; color: #202630; }
QFrame#sheet { background: #f6f7fa; border: 1px solid #cdd1d9; border-radius: 20px; }
QWidget#bar { background: #f6f7fa; border-top: 1px solid #dfe4ec; }
QToolButton,QPushButton { background: transparent; padding: 5px; border: 0; border-radius: 9px; }
QToolButton:hover,QPushButton:hover { background: #e4e8f1; }
QToolButton:pressed,QPushButton:pressed { background: #d3ddf2; }
QToolButton[opened="true"] { border-bottom: 3px solid #8296b8; }
QToolButton[active="true"] { background: #e2e8f4; border-bottom: 3px solid #3864d6; }
QLabel#heading { font-size: 10pt; font-weight: 600; }
QLabel#hint { color: #526078; font-size: 9pt; }
QLineEdit { background: white; border: 1px solid #d3d8e2; border-radius: 19px; padding: 8px 17px; }
QLineEdit:focus { border-color: #476fd7; }
QPushButton#tile { background: #e6e9ef; padding: 14px; text-align:left; }
QPushButton#tile:hover { background: #d9e3fa; }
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

    def launch(self, cmd):
        self.hide()
        run(*cmd)

    def present(self, rect, middle=False):
        self.adjustSize()
        rounded(self,20)
        x = rect.center().x()-self.width()//2 if middle else rect.right()-self.width()-10
        self.move(max(rect.x(),x),max(rect.y(),rect.bottom()-self.height()-62))
        target=self.pos()
        self.show()
        self.activateWindow()
        if not prefs().get("still"):
            self.slide=QPropertyAnimation(self,b"pos",self)
            self.slide.setDuration(155)
            self.slide.setStartValue(target+QPoint(0,14))
            self.slide.setEndValue(target)
            self.slide.setEasingCurve(QEasingCurve.Type.OutCubic)
            self.slide.start(QPropertyAnimation.DeletionPolicy.DeleteWhenStopped)

class Launcher(Sheet):
    def __init__(self):
        super().__init__()
        self.setFixedWidth(644)
        self.search = QLineEdit()
        self.search.addAction(icon("search"),QLineEdit.ActionPosition.LeadingPosition)
        self.search.setPlaceholderText("Pesquisar aplicações ou ficheiros")
        self.body.addWidget(self.search)
        top = QHBoxLayout()
        self.heading=label("Fixadas")
        top.addWidget(self.heading)
        top.addStretch()
        self.more=QPushButton("Todas as aplicações  ›")
        self.more.clicked.connect(self.flip)
        top.addWidget(self.more)
        self.body.addLayout(top)
        grid=QGridLayout()
        grid.setHorizontalSpacing(5)
        grid.setVerticalSpacing(3)
        self.buttons=[]
        for i in range(12):
            b=button("grid","",partial(self.select,i),35)
            b.setToolButtonStyle(Qt.ToolButtonStyle.ToolButtonTextUnderIcon)
            b.setFixedSize(94,71)
            b.setStyleSheet("font-size:9pt;")
            b.setContextMenuPolicy(Qt.ContextMenuPolicy.CustomContextMenu)
            b.customContextMenuRequested.connect(lambda pos,n=i:self.options(n,pos))
            grid.addWidget(b,i//6,i%6)
            self.buttons.append(b)
        self.body.addLayout(grid)
        self.page=0
        self.search.textChanged.connect(self.filter)
        self.search.returnPressed.connect(self.enter)
        self.body.addWidget(label("Retomar"))
        recent=QGridLayout()
        self.recent=[]
        for i in range(4):
            b=QPushButton()
            b.setIconSize(QSize(24,24))
            b.setStyleSheet("text-align:left;padding:7px;")
            b.clicked.connect(lambda _,n=i:self.launch(self.shortcuts[n][2]))
            recent.addWidget(b,i//2,i%2)
            self.recent.append(b)
        self.body.addLayout(recent)
        bottom = QHBoxLayout()
        bottom.addWidget(button("user-identity","Pasta pessoal",lambda:self.launch(["vetra-files"])))
        bottom.addWidget(label("Vetra  ·  "+("Disco pessoal" if Path("/run/vetra-persistent").exists() else "Sessão Live"),"hint"))
        bottom.addStretch()
        bottom.addWidget(button("preferences-system","Definições",lambda:self.launch(["vetra","settings"]),20))
        bottom.addWidget(button("system-reboot","Reiniciar",lambda:self.power("reboot"),20))
        bottom.addWidget(button("system-shutdown","Desligar",lambda:self.power("poweroff"),20))
        self.body.addLayout(bottom)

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

    def select(self,i):
        if i<len(self.result):
            self.launch(self.result[i][2])

    def flip(self):
        if self.search.text().strip():
            self.launch(["vetra","files","--search",self.search.text()])
        else:
            self.page=(self.page+1)%4
            self.fill()

    def filter(self,text):
        self.page=0
        self.fill()

    def fill(self):
        text=self.search.text().strip().casefold()
        if text:
            self.result=[a for a in APPS if text in a[0].casefold() or text in a[1]][:12]
            self.more.setText("Pesquisar ficheiros  ›")
            self.heading.setText("Resultados")
        elif self.page:
            start=(self.page-1)*12
            self.result=sorted(APPS,key=lambda a:a[0])[start:start+12]
            self.heading.setText(f"Aplicações   {self.page} / 3")
            self.more.setText("Seguinte  ›" if self.page<3 else "‹  Fixadas")
        else:
            self.heading.setText("Fixadas")
            self.more.setText("Todas as aplicações  ›")
            self.result=[(NAMES[k],k,["vetra",k]) for k in prefs().get("pins",list(NAMES)[:12]) if k in NAMES]
        for i,b in enumerate(self.buttons):
            b.setEnabled(i<len(self.result))
            if i<len(self.result):
                title,name,_=self.result[i]
                b.setIcon(icon(name,True))
                b.setText(title)
                b.setToolTip(title)
            else:
                b.setText("")
                b.setIcon(QIcon())
                b.setToolTip("")

    def enter(self):
        if self.result: self.select(0)
        else: self.launch(["vetra","files","--search",self.search.text()])

    def present(self,rect):
        self.search.clear()
        self.filter("")
        history=read_json(STATE/"recent.json",[])
        self.shortcuts=[(Path(p).name,k,["vetra","open",p]) for p,k in history if Path(p).is_file()][:4]
        self.shortcuts.extend([(p,"files",["vetra","files",str(HOME/p)]) for p in ["Documentos","Transferências","Imagens","Vídeos"]])
        for i,b in enumerate(self.recent):
            title,key,_=self.shortcuts[i]
            b.setText(b.fontMetrics().elidedText(title,Qt.TextElideMode.ElideRight,218))
            b.setIcon(icon(key,True))
        super().present(rect, True)
        self.search.setFocus()

class Quick(Sheet):
    def __init__(self):
        super().__init__()
        self.setFixedWidth(420)
        grid=QGridLayout()
        self.tiles={}
        for i,(name,image,key) in enumerate([("Rede","net","net"),("Som","audio","sound"),("Ecrã","display","display"),
                                           ("Silêncio","events","quiet"),("Luz noturna","theme","night"),("Escuro","personal","dark")]):
            b=QToolButton()
            b.setObjectName("tile")
            b.setIcon(icon(image))
            b.setIconSize(QSize(23,23))
            b.setToolButtonStyle(Qt.ToolButtonStyle.ToolButtonTextUnderIcon)
            b.setText(name)
            b.setFixedSize(119,78)
            b.clicked.connect(lambda _,k=key:self.action(k))
            self.tiles[key]=b
            grid.addWidget(b,i//3,i%3)
        self.body.addLayout(grid)
        row=QHBoxLayout()
        self.light=QSlider(Qt.Orientation.Horizontal)
        self.light.setRange(28,100)
        self.light.setValue(100)
        self.light.valueChanged.connect(self.brightness)
        row.addWidget(button("sun","Repor brilho",lambda:self.light.setValue(100),20))
        row.addWidget(self.light)
        self.body.addLayout(row)
        row=QHBoxLayout()
        row.addWidget(button("audio-volume-high","Silenciar",lambda:run("pactl","set-sink-mute","@DEFAULT_SINK@","toggle"),20))
        self.vol=QSlider(Qt.Orientation.Horizontal)
        self.vol.setRange(0,100)
        self.vol.valueChanged.connect(lambda v:run("pactl","set-sink-volume","@DEFAULT_SINK@",f"{v}%"))
        row.addWidget(self.vol)
        self.body.addLayout(row)
        self.status=label("","hint")
        footer=QHBoxLayout()
        footer.addWidget(self.status)
        footer.addStretch()
        footer.addWidget(button("personal","Personalizar",lambda:self.launch(["vetra","personal"]),19))
        footer.addWidget(button("settings","Definições",lambda:self.launch(["vetra","settings"]),19))
        self.body.addLayout(footer)

    def brightness(self,value):
        if self.output:
            run("xrandr","--output",self.output,"--brightness",str(value/100))

    def action(self,key):
        cfg=prefs()
        if key in ("net","sound","display"): self.launch(["vetra","settings",key])
        elif key=="dark": modify(theme="Pérola" if cfg.get("theme")=="Noite" else "Noite")
        else: modify(**{key:not cfg.get(key)})
        self.paint_tiles()

    def paint_tiles(self):
        cfg=prefs()
        bg,base,fg,hover,tint,ac,muted=theme.colors(cfg)
        flags={"quiet":cfg.get("quiet"),"night":cfg.get("night"),"dark":cfg.get("theme")=="Noite",
               "net":self.status.text()!="Sem ligação à rede","sound":self.vol.isEnabled()}
        for name,b in self.tiles.items():
            active=flags.get(name)
            color="white" if active else fg
            b.setStyleSheet(f"QToolButton {{border-radius:13px;background:{ac if active else hover};color:{color};font-size:9pt;}} QToolButton:hover {{border:1px solid {muted};}}")
            from art import cached_icon
            b.setIcon(cached_icon({"sound":"audio","quiet":"events","night":"theme","dark":"personal"}.get(name,name),False,color))

    def present(self,rect):
        self.output=next((line.split()[0] for line in read("xrandr","--query").splitlines() if " connected " in line),"")
        self.light.setEnabled(bool(self.output))
        self.light.setToolTip("Brilho por software · depende do adaptador gráfico")
        level=read("pactl","get-sink-volume","@DEFAULT_SINK@")
        vol=next((int(s[:-1]) for s in level.split() if s.endswith("%") and s[:-1].isdigit()),None)
        self.vol.setEnabled(vol is not None)
        self.vol.blockSignals(True)
        self.vol.setValue(vol or 0)
        self.vol.blockSignals(False)
        network=read("nmcli","-t","-f","NAME","connection","show","--active").splitlines()
        self.status.setText(next((n for n in network if n!="lo"),"Sem ligação à rede"))
        self.paint_tiles()
        super().present(rect)

class Panel(QWidget):
    def __init__(self):
        super().__init__(None,Qt.WindowType.FramelessWindowHint | Qt.WindowType.BypassWindowManagerHint | Qt.WindowType.WindowStaysOnTopHint | Qt.WindowType.Tool | Qt.WindowType.WindowDoesNotAcceptFocus)
        self.setObjectName("bar")
        self.setAttribute(Qt.WidgetAttribute.WA_StyledBackground)
        self.setAttribute(Qt.WidgetAttribute.WA_ShowWithoutActivating)
        self.launcher=Launcher()
        self.quick=Quick()
        self.calendar=Sheet()
        self.calendar.body.addWidget(QCalendarWidget())
        self.calendar.body.addWidget(button("agenda","Abrir calendário",lambda:self.calendar.launch(["vetra","agenda"]),22))
        self.center=QWidget(self)
        self.row=QHBoxLayout(self.center)
        self.row.setSpacing(4)
        self.row.setContentsMargins(0,0,0,0)
        self.row.addWidget(button(START,"Iniciar",lambda:self.toggle(self.launcher),32))
        self.row.addWidget(button("tasks","Vista de tarefas",lambda:run("vetra","tasks"),23))
        self.pins={}
        for i in PINNED:
            name,image,cmd=APPS[i]
            b=button(image,name,partial(self.activate,i),29)
            b.setFixedSize(44,44)
            self.pins[i]=b
            self.row.addWidget(b)
        self.extra={}
        self.tray=QWidget(self)
        tray=QHBoxLayout(self.tray)
        tray.setContentsMargins(0,0,0,0)
        tray.setSpacing(0)
        tray.addWidget(button("events","Notificações",lambda:run("vetra","events"),18))
        self.network=button("network-wired","Rede e som",lambda:self.toggle(self.quick),19)
        tray.addWidget(self.network)
        self.next_status=0
        tray.addWidget(button("audio-volume-high","Controlos rápidos",lambda:self.toggle(self.quick),19))
        self.clock=QPushButton()
        self.clock.clicked.connect(lambda:self.toggle(self.calendar))
        tray.addWidget(self.clock)
        self.groups={}
        self.tick()
        self.win=D.create_resource_object("window",int(self.winId()))
        self.win.change_property(atom("_NET_WM_WINDOW_TYPE"),Xatom.ATOM,32,[atom("_NET_WM_WINDOW_TYPE_DOCK")])
        self.position()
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
        self.setGeometry(r.left(),r.bottom()-51,r.width(),52)
        self.win.change_property(atom("_NET_WM_STRUT_PARTIAL"),Xatom.CARDINAL,32,
                                 [0,0,0,52,0,0,0,0,0,0,r.left(),r.right()])
        self.win.change_property(atom("_NET_WM_STRUT"),Xatom.CARDINAL,32,[0,0,0,52])
        D.flush()
        self.align()

    def align(self):
        self.center.adjustSize()
        self.tray.adjustSize()
        self.tray.move(self.width()-self.tray.width()-12,(52-self.tray.height())//2)
        self.center.move(max(5,min(9 if prefs().get("align")=="left" else (self.width()-self.center.width())//2,
                        self.tray.x()-self.center.width()-4)),(52-self.center.height())//2)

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
        self.clock.setText(datetime.now().strftime("%H:%M\n%d/%m/%Y"))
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
                b=button(i,NAMES.get(i,i),partial(self.activate,i),28)
                b.setFixedSize(42,44)
                self.extra[i]=b
                self.row.addWidget(b)
        for i,b in {**self.pins,**self.extra}.items():
            for name,val in (("opened",i in self.groups),("active",self.active in self.groups.get(i,[]))):
                if b.property(name)!=val:
                    b.setProperty(name,val)
                    b.style().unpolish(b)
                    b.style().polish(b)
        self.align()

if __name__=="__main__":
    desk=Desktop(NAMES)
    desk.show()
    desk.lower()
    panel=Panel()
    panel.show()
    panel.raise_()
    QTimer.singleShot(900,lambda:(RUNTIME/"vetra-ready").touch())
    sys.exit(APP.exec())
