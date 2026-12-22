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
from golden_shell import MenuStrip, Spotlight, draw_menu_background, draw_dock
from notch import Notch
from PyQt6.QtGui import QRegion,QPainterPath
from edge import VolumeEdge,ModeEdge
from daypane import setup_calendar
from PyQt6.QtWidgets import QBoxLayout, QMenu
from notifications import Bell,Delivery,quiet
from notification_menu import NotificationMenu
from session_visibility import Visibility
from switcher import Switcher
from desktop import Desktop
from overview import Scene,LaunchItem,TITLES,normalize,wallpaper
from PyQt6.QtGui import QPainterPath
from PyQt6.QtWidgets import QSizePolicy
from PyQt6.QtCore import QEvent
from data import STATE,prefs,modify,read_json,write_json
import theme
from material import paint_material, island_surface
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
PINNED = [next(i for i,a in enumerate(APPS) if a[1]==key) for key in ("files","web","mail","photos","agenda","tasks","notes","media","writer","tables","slides","calc","capture","voice","pdf","archive","monitor","backup","store","terminal","settings","trash")]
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
        paint_material(p,self,desk,theme.colors(desk.cfg)[0],"centre" if isinstance(self,Quick) else "sheet",35 if isinstance(self,Quick) else 24)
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
        rounded(self,35 if isinstance(self,Quick) else 24)
        x = rect.center().x()-self.width()//2 if middle else rect.right()-self.width()-10
        y=min(rect.center().y()-self.height()//2,rect.bottom()-self.height()-102) if middle else rect.top()+38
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

class MediaTile(QToolButton):
    """Keep actual ink together; TextUnderIcon distributes spare height unevenly."""
    def paintEvent(self,event):
        from PyQt6.QtWidgets import QStyleOptionToolButton,QStylePainter,QStyle
        from PyQt6.QtCore import QRect,QPointF
        from PyQt6.QtGui import QFontMetricsF
        option=QStyleOptionToolButton();self.initStyleOption(option)
        option.text="";option.icon=QIcon()
        p=QStylePainter(self)
        p.drawComplexControl(QStyle.ComplexControl.CC_ToolButton,option)
        glyph=self.iconSize().height()
        ink=QFontMetricsF(self.font()).tightBoundingRect(self.text())
        # The app artwork sits 2 logical pixels inside its 40-unit canvas.
        # Measure the caption by visible glyphs, not the font's full line height.
        gap=6;pad=glyph/20
        top=(self.height()-(glyph-2*pad+gap+ink.height()))/2
        self.icon().paint(p,QRect(round((self.width()-glyph)/2),round(top-pad),glyph,glyph))
        p.setPen(QColor(self.property("controlInk") or "#f8f8f8"))
        p.drawText(QPointF((self.width()-ink.width())/2-ink.left(),top+glyph-2*pad+gap-ink.top()),self.text())
        p.end()


class Quick(Sheet):
    def __init__(self):
        super().__init__()
        self.setAccessibleName("Controlos rápidos")
        self.setFixedWidth(382)
        self.body.setContentsMargins(3,3,3,3)
        self.body.setSpacing(7)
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

        # Floating native components are individually shaped; clear gaps reveal
        # the actual background even on X11 without a running compositor.
        modules=QGridLayout();modules.setContentsMargins(0,0,0,0);modules.setSpacing(8)
        self.islands=[]
        for i,(key,text,sym) in enumerate((("net","Rede","offline"),("bluetooth","Bluetooth","bluetooth"),("display","Ecrã","display"))):
            b=QuickRow(text,sym,True);b.setMinimumWidth(75);b.setFixedHeight(52)
            b.setAccessibleName(text);b.clicked.connect(lambda _,k=key:self.action(k));modules.addWidget(b,i,0,1,2);self.islands.append((b,26))
            if key=="net":self.network=b
            elif key=="bluetooth":self.bluetooth=b
            else:self.outputRow=b
        self.bluetooth.detail="A verificar…";self.outputRow.detail="A verificar…"
        media=MediaTile();media.setFocusPolicy(Qt.FocusPolicy.StrongFocus);media.setText("Multimédia");media.setIcon(icon("media",True));media.setIconSize(QSize(40,40));media.setToolButtonStyle(Qt.ToolButtonStyle.ToolButtonTextUnderIcon)
        media.setSizePolicy(QSizePolicy.Policy.Expanding,QSizePolicy.Policy.Expanding);media.setAccessibleName("Abrir a biblioteca multimédia");media.setToolTip("Abrir a biblioteca multimédia")
        media.setStyleSheet("QToolButton{padding:7px;font-weight:600;background:transparent;border:0;border-radius:26px;}QToolButton:hover{background:rgba(255,255,255,17);}")
        media.clicked.connect(lambda:self.launch(["vetra","media"]));modules.addWidget(media,0,2,2,2);self.islands.append((media,26))
        for row,col,key,text,sym in ((2,2,"capture","Capturar ecrã","capture"),(2,3,"overview","Ver janelas","overview"),(3,0,"dark","Modo escuro","contrast"),(3,1,"night","Luz noturna","sun")):
            b=QuickRow(text,sym);b.shape="circle";b.setMinimumWidth(30);b.setMaximumWidth(52);b.setFixedHeight(52)
            b.clicked.connect(lambda _,k=key:self.action(k));b.setToolTip(text);modules.addWidget(b,row,col,Qt.AlignmentFlag.AlignHCenter);self.islands.append((b,26));self.tiles[key]=b
        focus=QuickRow("Concentração","theme");focus.setFixedHeight(52);focus.setMinimumWidth(70)
        focus.clicked.connect(lambda _:self.action("quiet"));focus.setToolTip("Alternar Não incomodar")
        self.tiles["quiet"]=focus;modules.addWidget(focus,3,2,1,2);self.islands.append((focus,26))
        for col in range(4):modules.setColumnStretch(col,1)
        self.body.addLayout(modules)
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
        self.body.addWidget(self.light)
        self.body.addWidget(self.vol)
        self.islands.extend(((self.light,26),(self.vol,26)))
        self.reset=utility("sun","Repor brilho",lambda:self.light.setValue(100));self.reset.setParent(self);self.reset.hide()
        self.mute=utility("audio","Silenciar ou ativar som",self.toggleMute);self.mute.setParent(self);self.mute.hide()
        def fader_menu(fader,widget,key):
            menu=QMenu(self);a=menu.addAction(widget.toolTip(),lambda:widget.click());a.setEnabled(widget.isEnabled())
            menu.addAction("Definições de "+("som" if key=="sound" else "ecrã")+"…",lambda:self.action(key))
            menu.exec(fader.mapToGlobal(QPoint(12,fader.height())))
        for fader,widget,key in ((self.light,self.reset,"display"),(self.vol,self.mute,"sound")):
            fader.setContextMenuPolicy(Qt.ContextMenuPolicy.CustomContextMenu)
            fader.customContextMenuRequested.connect(lambda _,f=fader,b=widget,k=key:fader_menu(f,b,k))
        footer=QPushButton("Definições do sistema…");footer.setFixedHeight(27);footer.clicked.connect(lambda:self.launch(["vetra","settings"]));footer.setAccessibleName("Abrir definições do sistema")
        self.body.addWidget(footer,0,Qt.AlignmentFlag.AlignHCenter);self.islands.append((footer,14));footer.setStyleSheet("QPushButton{border:0;border-radius:13px;background:transparent;padding:3px 11px;}QPushButton:hover{background:rgba(255,255,255,17);}")
        self.light.setEnabled(False)
        self.vol.setEnabled(False)
        self.mute.setEnabled(False)
        self.reset.setEnabled(False)

    def smokeGlass(self):
        return not desk.cfg.get("solid_surfaces") and desk.cfg.get("theme")!="Contraste"

    def controlRadius(self,widget,default):
        return min(widget.height()*.5,widget.width()*.5,default) if not widget.property("roundPill") else min(widget.height(),widget.width())*.5

    def fitControls(self,screen):
        # A quarter-width circle defines a grid track. 2u+g : u ~= 2.15:1,
        # and a module spanning two rows is (2u+g) square, as on the reference.
        # Shrink all tracks together on a low-resolution display; no clipped sliders.
        gap=8
        room=max(160,screen.height()-38-(Panel.dockMetrics(screen)[1]+10)-8)
        row_ceiling=max(40,int((room-83)/5.72))
        target=min(314,max(190,screen.width()-12),4*row_ceiling+30)
        self.setFixedWidth(target)
        self.tiles["quiet"].setText("Foco" if target<270 else "Concentração")
        u=max(40,(target-6-3*gap)//4)
        for obj,r in self.islands:
            obj.setProperty("baseByParent",True)
            if isinstance(obj,QuickRow):
                obj.setFixedHeight(u);obj.setProperty("roundPill",True)
                if getattr(obj,"shape","")=="circle":obj.setFixedWidth(u)
            elif isinstance(obj,Fader):obj.setFixedHeight(max(39,round(u*.86)))
        self.shapeControls()

    def moveEvent(self,event):
        super().moveEvent(event);QTimer.singleShot(0,self.update)

    def paintEvent(self,event):
        if not self.smokeGlass():return super().paintEvent(event)
        from material import island_surface
        p=QPainter(self);paint_material(p,self,desk,"#303030","controls",0)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        for widget,radius in self.islands:
            pt=widget.mapTo(self,QPoint());box=QRectF(pt.x()+.8,pt.y()+.8,widget.width()-1.6,widget.height()-1.6)
            island_surface(p,self,desk,box,self.controlRadius(widget,radius)-.6)
        p.end()

    def shapeControls(self):
        from PyQt6.QtGui import QRegion
        region=QRegion()
        for widget,radius in self.islands:
            pt=widget.mapTo(self,QPoint());box=QRectF(pt.x(),pt.y(),widget.width(),widget.height())
            path=QPainterPath();radius=self.controlRadius(widget,radius);path.addRoundedRect(box,radius,radius)
            region=region.united(QRegion(path.toFillPolygon().toPolygon()))
        self.setMask(region)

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
        if key=="capture":self.launch(["vetra","capture"]);return
        if key=="overview":self.hide();panel.toggle(panel.launcher);return
        if key in ("net","sound","display","bluetooth"):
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
            self.outputRow.detail=self.output or "Indisponível";self.outputRow.online=bool(self.output);self.outputRow.update()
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
            self.network.online=bool(active)
            self.network.detail=self.net_name
            self.network.setAccessibleName("Rede: "+self.net_name)
            self.network.setToolTip(self.net_name+" · Abrir definições de rede")
            self.network.update()
        def blue(text):
            on="Powered: yes" in text
            self.bluetooth.online=on;self.bluetooth.detail="Ligado" if on else ("Desligado" if "Powered: no" in text else "Sem adaptador")
            self.bluetooth.setAccessibleName("Bluetooth: "+self.bluetooth.detail);self.bluetooth.update()
        listen(("bluetoothctl","show"),blue)
        listen(("xrandr","--verbose"),light)
        listen(("pactl","get-sink-volume","@DEFAULT_SINK@"),volume)
        listen(("pactl","get-sink-mute","@DEFAULT_SINK@"),self.muteState)
        listen(("nmcli","-t","-f","TYPE,NAME","connection","show","--active"),network)

    def present(self,rect):
        self.generation+=1
        self.fitControls(rect)
        self.output=""
        self.muted=None
        self.network.detail="A verificar…"
        self.light.setEnabled(False)
        self.reset.setEnabled(False)
        self.vol.setEnabled(False)
        self.mute.setEnabled(False)
        ink="#f8f8f8" if self.smokeGlass() else theme.colors(desk.cfg)[2]
        for widget,_ in self.islands:
            widget.setProperty("controlInk",ink);widget.setProperty("baseByParent",self.smokeGlass())
            if not isinstance(widget,(Fader,QuickRow)):
                widget.setStyleSheet(widget.styleSheet().split("/*ink*/")[0]+"/*ink*/"+"QPushButton,QToolButton{color:"+ink+";}")
        self.paint_tiles()
        super().present(rect)
        self.shapeControls()
        if hasattr(self,"trigger"): self.trigger.setExpanded(True)
        self.refreshDevices()

    def hideEvent(self,event):
        self.generation+=1
        if hasattr(self,"trigger"): self.trigger.setExpanded(False)
        super().hideEvent(event)

FLAGS=(Qt.WindowType.FramelessWindowHint | Qt.WindowType.BypassWindowManagerHint |
       Qt.WindowType.WindowStaysOnTopHint | Qt.WindowType.Tool | Qt.WindowType.WindowDoesNotAcceptFocus)

class Island(QWidget):
    def __init__(self, height=32):
        super().__init__(None,FLAGS)
        self.setAttribute(Qt.WidgetAttribute.WA_ShowWithoutActivating)
        self.setFixedHeight(height)
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground)
        self.row=QHBoxLayout(self)
        self.row.setSpacing(2)
        self.row.setContentsMargins(9,0,9,0)

    def materialRadius(self):
        value=self.property("vetraMaterialRadius")
        return float(value) if value is not None else (21. if self.height()>40 else 15.)

    def moveEvent(self,event):
        super().moveEvent(event)
        # X11 can move a backing store without repainting. Its wallpaper sample
        # must follow the actual window, not the pre-animation coordinates.
        if not getattr(desk,"live_glass_active",False):QTimer.singleShot(0,self.update)

    def paintEvent(self,event):
        p=QPainter(self)
        draw_menu_background(p,self,desk)
        p.end()


class Panel(Island):
    def __init__(self):
        super().__init__(60)
        self.setProperty("vetraMaterialRadius",22)
        self.setAccessibleName("Dock de aplicações")
        self.setAttribute(Qt.WidgetAttribute.WA_OpaquePaintEvent,False)
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground)
        self.row.setDirection(QBoxLayout.Direction.LeftToRight)
        self.row.setSpacing(2)
        self.row.setContentsMargins(8,3,8,2)
        self.peek=DockPeek(self,lambda wid:run("wmctrl","-ia",hex(wid)))
        self.windowInfo={}
        self.overflowKeys=[]
        self.previewMeta={}
        self.launcher=Launcher()
        self.quick=Quick()
        self.calendar=Sheet()
        setup_calendar(self.calendar,desk,lambda:self.notch.openList())
        self.brand=Island()
        self.brand.row.setContentsMargins(8,0,6,0)
        self.brand.row.setSpacing(0)
        self.brand.setWindowTitle("Vetra · Menu do sistema")
        self.workspace=None
        self.spot=Spotlight(APPS,lambda cmd:run(*cmd),lambda:self.launcher.windows(),lambda:getattr(self.launcher,"openWindows",[]),desk)
        self.desktopSurface=desk
        self.menuStrip=MenuStrip(self,self.brand)
        self.brand.row.addWidget(self.menuStrip)
        self.pins={}
        def pin(i):
            name,image,cmd=APPS[i]
            b=DockItem(image,name,partial(self.activate,i))
            b.groupKey=i
            self.pins[i]=b
            self.row.addWidget(b)
        for i in PINNED[:-1]:pin(i)
        self.extra={}
        self.overflow=DockItem("more","Outras aplicações",self.showOverflow,utility=True)
        self.overflow.hide()
        self.row.addWidget(self.overflow)
        self.divider=QFrame()
        self.divider.setFixedSize(1,34)
        self.divider.setStyleSheet('background:rgba(127,130,135,130);')
        self.row.addSpacing(2)
        self.row.addWidget(self.divider,0,Qt.AlignmentFlag.AlignVCenter)
        self.row.addSpacing(2)
        pin(PINNED[-1])
        self.tray=Island()
        self.tray.setObjectName("status")
        self.tray.setPalette(self.palette())
        tray=self.tray.row
        tray.setSpacing(4)
        tray.setContentsMargins(5,0,9,0)
        self.visibility=Visibility(self)
        self.alerts=Bell(lambda:self.notificationMenu.toggle())
        self.notificationMenu=NotificationMenu(self.alerts,self.visibility.obscured,
            lambda p,w:paint_material(p,w,desk,theme.colors(desk.cfg)[0] if not self.quick.smokeGlass() else "#303030","controls",0))
        self.notificationMenu.lens=lambda p,w,b,r:island_surface(p,w,desk,b,r) if self.quick.smokeGlass() else None
        self.delivery=Delivery(self.alerts,self.notificationMenu.present,self.visibility.obscured,self.notificationMenu.isVisible)
        self.switcher=Switcher(D,ROOT,atom,self.visibility.obscured)
        def privacy():
            hidden=self.delivery.privacy()
            if hasattr(self,"notch") and self.notch.isHidden()!=hidden:
                self.notch.syncPrivacy(hidden)
            if hidden:
                self.spot.hide()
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
        from art import cached_icon
        searchButton=button("search","Pesquisa do sistema",lambda:self.toggle(self.spot),15)
        searchButton.setIcon(cached_icon("search",False,"#ffffff"));searchButton.setFixedSize(27,29)
        searchButton.setAccessibleName("Pesquisar no Vetra")
        self.searchButton=searchButton
        tray.addWidget(searchButton)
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
        self.notch=Notch(FLAGS,self.visibility.obscured,lambda cmd:run(*cmd),D)
        self.notch.openChanged=self.focusGrab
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
        ROOT.change_property(atom("_VETRA_SHELL_ANCHORS"),Xatom.WINDOW,32,
                             [int(w.winId()) for w in (self,self.brand,self.tray,self.notch)])
        self.position()
        self.brand.show()
        self.tray.show()
        APP.primaryScreen().geometryChanged.connect(self.position)
        APP.primaryScreen().logicalDotsPerInchChanged.connect(self.position)
        self.watch=QTimer(self)
        self.watch.timeout.connect(self.tick)
        self.watch.start(320)
        self._search_code=D.keysym_to_keycode(XK.XK_space)
        for key,mod in ((D.keysym_to_keycode(XK.XK_Escape),X.ControlMask),(self._search_code,X.Mod4Mask),(D.keysym_to_keycode(XK.XK_f),X.Mod4Mask)):
            for flags in (0,X.LockMask,X.Mod2Mask,X.LockMask|X.Mod2Mask):
                ROOT.grab_key(key,mod|flags,False,X.GrabModeAsync,X.GrabModeAsync,onerror=lambda *args:True)
        D.sync()
        self.notifier=QSocketNotifier(D.fileno(),QSocketNotifier.Type.Read,self)
        self.notifier.activated.connect(self.hotkey)

    def focusGrab(self,on):
        # Escape belongs to the panel only while expanded. Do not steal it from
        # the user's other windows when the small notch is idle.
        if getattr(self,"_focusOpen",False)==on:return
        self._focusOpen=on;code=D.keysym_to_keycode(XK.XK_Escape)
        if not on and hasattr(self,"_previousFocus"):
            previous=self._previousFocus;del self._previousFocus
            try:
                current=D.get_input_focus().focus
                if getattr(current,"id",current)==int(self.notch.winId()):
                    D.set_input_focus(previous,X.RevertToPointerRoot,X.CurrentTime,onerror=lambda *args:True)
            except error.XError:pass
        try:
            for mod in (0,X.LockMask,X.Mod2Mask,X.LockMask|X.Mod2Mask):
                if on:ROOT.grab_key(code,mod,False,X.GrabModeAsync,X.GrabModeAsync,onerror=lambda *args:True)
                else:ROOT.ungrab_key(code,mod)
            D.flush()
        except error.XError:pass

    def hotkey(self):
        while D.pending_events():
            event=D.next_event()
            if event.type==X.KeyPress:
                if event.detail==D.keysym_to_keycode(XK.XK_f):
                    if self.notch.open:self.notch.expand(False)
                    elif not self.visibility.obscured():
                        self._previousFocus=D.get_input_focus().focus
                        self.notch.expand(True);self.notch.activateWindow()
                        D.set_input_focus(int(self.notch.winId()),X.RevertToPointerRoot,X.CurrentTime,onerror=lambda *args:True);D.flush()
                        self.notch.play.setFocus(Qt.FocusReason.ShortcutFocusReason)
                elif event.detail==D.keysym_to_keycode(XK.XK_Escape) and not event.state&X.ControlMask:
                    if self.notch.open:self.notch.expand(False)
                else:self.toggle(self.spot if event.detail==self._search_code else self.launcher)
            elif event.type==X.PropertyNotify and event.atom==self._switch_atom:
                self.switcher.sync()

    def toggle(self,sheet):
        self.peek.dismiss()
        self.volume_edge.dismiss()
        self.modes.dismiss()
        if self.notch.open:self.notch.expand(False)
        if self.visibility.obscured():return
        if sheet.isVisible():
            sheet.close()
        else:
            sheet.present(APP.primaryScreen().geometry())

    def position(self,*_):
        r=APP.primaryScreen().geometry()
        # X11 and its work area use physical pixels, Qt measures the bars in
        # logical pixels. Publish the same reservation the shell actually uses.
        ratio=APP.primaryScreen().devicePixelRatio()
        # X11 property order maintained for the existing Vetra WM.
        dock_h=self.dockMetrics(r)[1]
        insets=(round(34*ratio),round((dock_h+10)*ratio),0)
        if insets!=getattr(self,"_published_insets",None):
            self._published_insets=insets
            self.win.change_property(atom("_NET_WM_STRUT"),Xatom.CARDINAL,32,[0,0,insets[0],insets[1]])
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

    @staticmethod
    def dockMetrics(r):
        # The macOS 27 guide shows a wide shelf at approximately 83% of width.
        # Maintain usable icon targets on smaller/HiDPI displays, with overflow.
        slot=max(39,min(89,round(r.width()*.878/len(PINNED))-2))
        return slot,slot+10

    def align(self):
        r=APP.primaryScreen().geometry()
        compact=r.width()<555
        self.network.setFixedWidth(34 if compact else 82)
        self.clock.setFixedWidth(50 if compact else 102)
        self.searchButton.setVisible(r.width()>=480)
        self.tray.adjustSize()
        self.menuStrip.adapt(r.width(),self.tray.sizeHint().width(),self.notch.closed.width())
        self.brand.adjustSize()
        self.brand.move(r.left(),r.top())
        self.tray.move(r.right()+1-self.tray.width(),r.top())
        items=[self.row.itemAt(i).widget() for i in range(self.row.count())]
        icons=[b for b in items if isinstance(b,DockItem) and b is not self.overflow]
        nominal,height=self.dockMetrics(r)
        capacity=max(3,(r.width()-36)//(nominal+2))
        more=len(icons)>capacity
        shown=icons if not more else icons[:capacity-2]+icons[-1:]
        self.overflowKeys=[b.groupKey for b in icons if b not in shown and b.groupKey is not None]
        slot=max(28,min(nominal,(r.width()-32)//max(1,len(shown)+int(more))-2))
        for b in icons:
            visible=b in shown
            if b.isHidden()==visible:b.setVisible(visible)
            b.setFixedSize(slot,height-9)
        self.overflow.setFixedSize(slot,height-9)
        self.overflow.setVisible(more)
        self.row.activate()
        self.setFixedSize(self.row.sizeHint().width(),height)
        self.railAlignment=desk.cfg.get("align","center")
        x=r.left()+8 if self.railAlignment=="left" else r.x()+(r.width()-self.width())//2
        if not hasattr(self,"_glide") or self._glide is None or not self._glide.state().value:
            self.move(x,r.bottom()+1-self.height()-4)

    def paintEvent(self,event):
        # GlassSession invalidates this registered surface immediately when
        # its owner is gained/lost, before retiring the compositor.
        if hasattr(self,"notch"):self.notch.setComposited(getattr(desk,"live_glass_active",False))
        p=QPainter(self)
        draw_dock(p,self,desk)
        p.end()

    def resizeEvent(self,event):
        QWidget.resizeEvent(self,event)
        rounded(self,round(min(30,self.height()*.33)))

    def refreshDesktop(self):
        desk.refresh()

    def desktopKey(self,action):
        from PyQt6.QtGui import QKeyEvent
        key={"all":Qt.Key.Key_A,"paste":Qt.Key.Key_V,"folder":Qt.Key.Key_N}[action]
        mod=Qt.KeyboardModifier.ControlModifier
        if action=="folder":mod|=Qt.KeyboardModifier.ShiftModifier
        QTimer.singleShot(0,lambda:QApplication.sendEvent(desk,QKeyEvent(QEvent.Type.KeyPress,key,mod)))

    def applicationKey(self,wid,key):
        if key not in ("x","c","v","a"):return
        def dispatch():
            prop=ROOT.get_full_property(atom("_NET_ACTIVE_WINDOW"),Xatom.WINDOW)
            if not self.visibility.obscured() and prop is not None and len(prop.value) and int(prop.value[0])==wid:
                run("xdotool","key","--clearmodifiers","ctrl+"+key)
        QTimer.singleShot(90,dispatch)

    def minimizeWindow(self,wid):
        run("xdotool","windowminimize",str(int(wid)))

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
        self.peek.dismiss()
        menu=QMenu(self)
        for k in self.overflowKeys:
            name,image=(APPS[k][:2] if isinstance(k,int) else (NAMES.get(k,k),k))
            menu.addAction(icon(image,True),name,lambda checked=False,k=k:self.activate(k))
        menu.exec(self.overflow.mapToGlobal(QPoint(0,-menu.sizeHint().height()-4)))
        menu.deleteLater()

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
        active_record=self.windowInfo.get(self.active,{})
        ink=theme.colors(desk.cfg)[2]
        if (Path(desk.last).name in ("Luz.jpg","Eclipse.jpg") and not desk.cfg.get("solid_surfaces") and desk.cfg.get("theme")!="Contraste"):
            ink="#ffffff"
        # Opposite-ink hairline belongs to glyphs only. This keeps white text
        # readable on a real white window without tinting the whole menu bar.
        live_ink=bool(getattr(desk,"live_glass_active",False)) and not desk.cfg.get("solid_surfaces") and desk.cfg.get("theme")!="Contraste"
        halo_key=(live_ink,ink)
        if halo_key!=getattr(self,"_glyphHalo",None):
            from golden_shell import GlyphInk
            self._glyphHalo=halo_key
            for glyphs in (self.menuStrip,self.searchButton,self.alerts,self.network,self.clock):
                halo=glyphs.graphicsEffect()
                if not live_ink:
                    if halo:halo.setEnabled(False)
                    continue
                if halo is None:
                    halo=GlyphInk(glyphs)
                    glyphs.setGraphicsEffect(halo)
                halo.setInk(QColor(0,0,0,211) if QColor(ink).lightness()>127 else QColor(255,255,255,211))
                halo.setEnabled(True)
        if getattr(self,"stripInk",None)!=ink:
            from art import cached_icon
            self.stripInk=ink;fg=QColor(ink); hover="rgba(90,95,105,43)" if fg.lightness()<128 else "rgba(255,255,255,46)"
            self.menuStrip.appearance(ink,hover)
            self.searchButton.setIcon(cached_icon("search",False,ink))
            self.alerts.setStyleSheet("QToolButton{padding:0;background:transparent;border-radius:7px;}QToolButton:hover{background:"+hover+";}")
            self.alerts.setIcon(cached_icon("events",False,ink))
            self.network.stripInk=fg;self.clock.stripInk=fg
            for w in (self.network,self.clock,self.tray,self.brand):w.update()
        self.menuStrip.active_name(NAMES.get(active_record.get("key"),"Ficheiros" if not active_record else "Vetra"))
        self.modes.poll(fullscreen)
        if self.previewMeta:
            self.previewMeta={wid:meta for wid,meta in self.previewMeta.items()
                              if self.peek.isVisible() and wid in self.windowInfo}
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
        self.notch.setComposited(getattr(desk,"live_glass_active",False))
        refit=self.notch.applyPreferences(desk.cfg)
        if refit or changed or getattr(self,"railAlignment",None)!=desk.cfg.get("align","center"):self.align()
        if self.peek.isVisible(): self.peek.refresh()

if __name__=="__main__":
    desk=Desktop(NAMES)
    desk.show()
    desk.lower()
    from window_shadows import ShadowTracker
    desk.shadowTracker=ShadowTracker(desk)
    panel=Panel()
    glass=GlassSession(APP,D,desk,[panel,panel.brand,panel.tray,panel.quick,panel.calendar,panel.notificationMenu,panel.spot])
    panel.show()
    panel.raise_()
    glide(panel,panel.pos()+QPoint(0,20),panel.pos(),230)
    QTimer.singleShot(900,lambda:(RUNTIME/"vetra-ready").touch())
    sys.exit(APP.exec())
