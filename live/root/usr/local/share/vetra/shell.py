"""Vetra desktop controls for a Plasma X11 session."""
import os
import subprocess as sp
import sys
import time
from pathlib import Path
from functools import partial
from datetime import datetime
import dbus
from Xlib import X, XK, Xatom, display, error
from PyQt6.QtCore import Qt, QTimer, QSize, QSocketNotifier
from PyQt6.QtGui import QIcon
from PyQt6.QtWidgets import (QApplication, QWidget, QLabel, QPushButton, QToolButton,
    QLineEdit, QSlider, QFrame, QHBoxLayout, QVBoxLayout, QGridLayout, QCalendarWidget)
import lake

HOME = Path.home()
RUNTIME = Path(os.environ["XDG_RUNTIME_DIR"])
APP = QApplication(sys.argv)
APP.setQuitOnLastWindowClosed(False)
APP.setStyle("Fusion")
QIcon.setThemeName("breeze")
START = "/usr/share/icons/hicolor/scalable/apps/vetra.svg"
APPS = [
    ("Ficheiros", "/usr/local/share/vetra/folder.svg", ["vetra-files"]),
    ("Firefox", "firefox-esr", ["firefox-esr"]),
    ("Notas", "kate", ["kate"]),
    ("Imagens", "gwenview", ["gwenview"]),
    ("Loja", "plasmadiscover", ["plasma-discover"]),
    ("Definições", "preferences-system", ["systemsettings"]),
    ("Terminal", "utilities-terminal", ["konsole"]),
    ("Calculadora", "accessories-calculator", ["kcalc"]),
    ("Documentos", "okular", ["okular"]),
    ("Arquivos", "ark", ["ark"]),
    ("Ecrã", "video-display", ["systemsettings", "kcm_kscreen"]),
    ("Atualizações", "system-software-update", ["konsole", "--hold", "-e", "vetra-updates"]),
]
PINNED = [0,1,2,4,5]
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
APP.setStyleSheet(CSS)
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

def icon(name):
    if name.startswith("/"):
        return QIcon(name)
    return QIcon.fromTheme(name, QIcon.fromTheme("application-x-executable"))

def button(name, tip, fn, size=24):
    b = QToolButton()
    b.setToolTip(tip)
    b.setIcon(icon(name))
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
        x = rect.center().x()-self.width()//2 if middle else rect.right()-self.width()-10
        self.move(max(rect.x(),x),max(rect.y(),rect.bottom()-self.height()-62))
        self.show()
        self.activateWindow()

class Launcher(Sheet):
    def __init__(self):
        super().__init__()
        self.setFixedWidth(644)
        self.search = QLineEdit()
        self.search.setPlaceholderText("Pesquisar aplicações ou ficheiros")
        self.body.addWidget(self.search)
        top = QHBoxLayout()
        top.addWidget(label("Fixadas"))
        top.addStretch()
        more = QPushButton("Pesquisa global  ›")
        more.clicked.connect(lambda: self.launch(["krunner"]))
        top.addWidget(more)
        self.body.addLayout(top)
        grid = QGridLayout()
        self.buttons = []
        for i,(name, image, cmd) in enumerate(APPS):
            b = button(image, name, partial(self.launch,cmd),36)
            b.setText(name)
            b.setToolButtonStyle(Qt.ToolButtonStyle.ToolButtonTextUnderIcon)
            b.setFixedSize(94,74)
            grid.addWidget(b,i//6,i%6)
            self.buttons.append(b)
        self.body.addLayout(grid)
        self.search.textChanged.connect(self.filter)
        self.search.returnPressed.connect(self.enter)
        self.body.addWidget(label("Acesso rápido"))
        places = QHBoxLayout()
        for title, image in [("Documentos","folder-documents"),("Transferências","folder-downloads"),("Imagens","folder-pictures")]:
            p = HOME/title
            p.mkdir(exist_ok=True)
            b = QPushButton(icon(image),title)
            b.clicked.connect(lambda _, path=p:self.launch(["vetra-files",str(path)]))
            places.addWidget(b)
        self.body.addLayout(places)
        bottom = QHBoxLayout()
        bottom.addWidget(button("user-identity","Pasta pessoal",lambda:self.launch(["vetra-files"])))
        bottom.addWidget(label("Vetra  ·  Sessão Live","hint"))
        bottom.addStretch()
        bottom.addWidget(button("preferences-system","Definições",lambda:self.launch(["systemsettings"]),20))
        bottom.addWidget(button("system-reboot","Reiniciar",lambda:self.power("reboot"),20))
        bottom.addWidget(button("system-shutdown","Desligar",lambda:self.power("poweroff"),20))
        self.body.addLayout(bottom)

    def power(self,action):
        from PyQt6.QtWidgets import QMessageBox
        self.hide()
        verb="Reiniciar" if action=="reboot" else "Desligar"
        question=QMessageBox(QMessageBox.Icon.Question,verb,
            verb+" o Vetra? Os dados desta sessão Live vão perder-se.")
        yes=question.addButton(verb,QMessageBox.ButtonRole.AcceptRole)
        cancel=question.addButton("Cancelar",QMessageBox.ButtonRole.RejectRole)
        question.setDefaultButton(cancel)
        question.exec()
        if question.clickedButton()==yes:
            run("systemctl",action)

    def filter(self,text):
        for b in self.buttons:
            b.setEnabled(text.casefold().strip() in b.text().casefold())

    def enter(self):
        for b in self.buttons:
            if b.isEnabled():
                b.click()
                return
        self.launch(["krunner",self.search.text()])

    def present(self,rect):
        self.search.clear()
        super().present(rect, True)
        self.search.setFocus()

class Quick(Sheet):
    def __init__(self):
        super().__init__()
        self.setFixedWidth(390)
        grid = QGridLayout()
        for i,(name,image,cmd) in enumerate([
            ("Rede","network-wired",["systemsettings","kcm_networkmanagement"]),
            ("Som","audio-volume-high",["systemsettings","kcm_pulseaudio"]),
            ("Ecrã","video-display",["systemsettings","kcm_kscreen"]),
            ("Temas","preferences-desktop-theme",["systemsettings","kcm_lookandfeel"]),
            ("Energia","battery",["systemsettings","kcm_powerdevilprofilesconfig"]),
            ("Atualizar","system-software-update",APPS[-1][2])]):
            b=QPushButton(icon(image),name)
            b.setObjectName("tile")
            b.clicked.connect(lambda _, c=cmd:self.launch(c))
            grid.addWidget(b,i//2,i%2)
        self.body.addLayout(grid)
        row=QHBoxLayout()
        row.addWidget(button("audio-volume-high","Silenciar",lambda:run("pactl","set-sink-mute","@DEFAULT_SINK@","toggle"),20))
        self.vol=QSlider(Qt.Orientation.Horizontal)
        self.vol.setRange(0,100)
        self.vol.valueChanged.connect(lambda v:run("pactl","set-sink-volume","@DEFAULT_SINK@",f"{v}%"))
        row.addWidget(self.vol)
        self.body.addLayout(row)
        self.status=label("","hint")
        self.body.addWidget(self.status)

    def present(self,rect):
        level=read("pactl","get-sink-volume","@DEFAULT_SINK@")
        vol=next((int(s[:-1]) for s in level.split() if s.endswith("%") and s[:-1].isdigit()),None)
        self.vol.setEnabled(vol is not None)
        self.vol.blockSignals(True)
        self.vol.setValue(vol or 0)
        self.vol.blockSignals(False)
        network=read("nmcli","-t","-f","NAME","connection","show","--active").splitlines()
        self.status.setText(next((n for n in network if n!="lo"),"Sem ligação à rede"))
        super().present(rect)

class Panel(QWidget):
    def __init__(self):
        super().__init__(None,Qt.WindowType.FramelessWindowHint | Qt.WindowType.WindowStaysOnTopHint | Qt.WindowType.Tool | Qt.WindowType.WindowDoesNotAcceptFocus)
        self.setObjectName("bar")
        self.setAttribute(Qt.WidgetAttribute.WA_StyledBackground)
        self.setAttribute(Qt.WidgetAttribute.WA_ShowWithoutActivating)
        self.launcher=Launcher()
        self.quick=Quick()
        self.calendar=Sheet()
        self.calendar.body.addWidget(QCalendarWidget())
        self.center=QWidget(self)
        self.row=QHBoxLayout(self.center)
        self.row.setSpacing(4)
        self.row.setContentsMargins(0,0,0,0)
        self.row.addWidget(button(START,"Iniciar",lambda:self.toggle(self.launcher),32))
        self.row.addWidget(button("edit-find","Pesquisar",lambda:run("krunner"),23))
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
        tray.addWidget(button("network-wired","Rede e som",lambda:self.toggle(self.quick),19))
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
        self.watch.start(700)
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
        self.center.move(max(5,min((self.width()-self.center.width())//2,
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

    def tick(self):
        self.clock.setText(datetime.now().strftime("%H:%M\n%d/%m/%Y"))
        self.groups={}
        prop=ROOT.get_full_property(atom("_NET_ACTIVE_WINDOW"),Xatom.WINDOW)
        self.active=prop.value[0] if prop is not None and len(prop.value) else 0
        prop=ROOT.get_full_property(atom("_NET_CLIENT_LIST"),Xatom.WINDOW)
        if prop is not None:
            for wid in prop.value:
                window=D.create_resource_object("window",wid)
                try:
                    kind=window.get_full_property(atom("_NET_WM_WINDOW_TYPE"),Xatom.ATOM)
                    if kind is not None and atom("_NET_WM_WINDOW_TYPE_NORMAL") not in kind.value:
                        continue
                    state=window.get_full_property(atom("_NET_WM_STATE"),Xatom.ATOM)
                    if state and atom("_NET_WM_STATE_SKIP_TASKBAR") in state.value:
                        continue
                    cls=(window.get_wm_class() or ("",))[-1].lower().split(".")[-1]
                except (error.XError,UnicodeError):
                    continue
                if not cls or cls in ("plasmashell","kwin_x11","shell.py","ksplashqml"):
                    continue
                i=next((k for k in PINNED if APPS[k][2][0] in cls or (k==0 and cls in ("files.py","files")) or
                        (k==1 and "firefox" in cls)),cls)
                self.groups.setdefault(i,[]).append(wid)
        for i,b in list(self.extra.items()):
            if i not in self.groups:
                self.row.removeWidget(b)
                b.deleteLater()
                del self.extra[i]
        for i in self.groups:
            if i not in self.pins and i not in self.extra:
                b=button(i,str(i),partial(self.activate,i),28)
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

def configure():
    # Keep Plasma's desktop, context menu and KRunner. Replace its default panel.
    plasma=dbus.Interface(dbus.SessionBus().get_object("org.kde.plasmashell",
        "/PlasmaShell"),"org.kde.PlasmaShell")
    wall=HOME/".local/share/vetra/lago.png"
    wall.parent.mkdir(exist_ok=True,parents=True)
    if not wall.exists():
        lake.render(wall,APP.primaryScreen().size().width())
    script="""
    var d = desktops();
    for(var i=0;i<d.length;i++){
        d[i].wallpaperPlugin='org.kde.image';
        d[i].currentConfigGroup=['Wallpaper','org.kde.image','General'];
        d[i].writeConfig('Image','file:///home/vetra/.local/share/vetra/lago.png');
    }
    var p=panels();
    for(var j=0;j<p.length;j++) p[j].remove();
    """
    plasma.evaluateScript(script)

if __name__=="__main__":
    panel=Panel()
    for attempt in range(12):
        try:
            configure()
            break
        except dbus.DBusException as exc:
            print(exc)
            time.sleep(1)
    panel.show()
    model=Path("/sys/class/dmi/id/product_name")
    if model.is_file() and model.read_text().strip()=="VetraCI":
        QTimer.singleShot(2200,lambda:sp.run(["sudo","tee","/dev/ttyS0"],input=b"VETRA_DESKTOP_READY\n"))
    sys.exit(APP.exec())
