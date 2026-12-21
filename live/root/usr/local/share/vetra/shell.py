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
        super().__init__()
        self.setFixedWidth(min(APP.primaryScreen().size().width()-24,808 if APP.primaryScreen().size().width()>1330 else 746))
        self.body.setContentsMargins(26,22,26,18)
        self.split=self.width()>=720
        if APP.primaryScreen().size().height()<700:
            self.body.setSpacing(6)
            self.body.setContentsMargins(18,8,18,8)
        header=QHBoxLayout()
        title=label("Aplicações")
        title.setStyleSheet("font-size:17pt;font-weight:600;")
        header.addWidget(title)
        header.addStretch()
        header.addWidget(button("personal","Personalizar",lambda:self.launch(["vetra","personal"]),19))
        header.addWidget(button("close","Fechar",self.close,18))
        self.body.addLayout(header)
        self.search = QLineEdit()
        self.search.setObjectName("find")
        self.search.setClearButtonEnabled(True)
        self.search.addAction(icon("search"),QLineEdit.ActionPosition.LeadingPosition)
        self.search.setPlaceholderText("Pesquisar aplicações ou ficheiros")
        self.body.addWidget(self.search)
        content=QHBoxLayout()
        content.setSpacing(20)
        self.body.addLayout(content)
        apps=QVBoxLayout()
        content.addLayout(apps,1)
        top = QHBoxLayout()
        self.heading=label("Fixadas","section")
        top.addWidget(self.heading)
        top.addStretch()
        self.more=QPushButton("Todas as aplicações  ›")
        self.more.clicked.connect(self.flip)
        top.addWidget(self.more)
        apps.addLayout(top)
        grid=QGridLayout()
        grid.setHorizontalSpacing(8)
        grid.setVerticalSpacing(8)
        self.buttons=[]
        for i in range(12):
            b=button("grid","",partial(self.select,i),46 if APP.primaryScreen().size().height()>=700 else 35)
            b.setToolButtonStyle(Qt.ToolButtonStyle.ToolButtonTextUnderIcon)
            b.setObjectName("appTile")
            b.setFixedSize((self.width()-320)//4 if self.split else (self.width()-88)//4,96 if APP.primaryScreen().size().height()>=700 else 63)
            b.setStyleSheet("font-size:10pt;padding:2px;")
            b.setContextMenuPolicy(Qt.ContextMenuPolicy.CustomContextMenu)
            b.customContextMenuRequested.connect(lambda pos,n=i:self.options(n,pos))
            grid.addWidget(b,i//4,i%4)
            self.buttons.append(b)
        apps.addLayout(grid)
        self.page=0
        self.search.textChanged.connect(self.filter)
        self.search.returnPressed.connect(self.enter)
        divider=QFrame()
        divider.setFixedWidth(1)
        divider.setStyleSheet("background:rgba(127,133,145,52);")
        divider.setVisible(self.split)
        content.addWidget(divider)
        rail=QVBoxLayout()
        content.addLayout(rail)
        rail.addWidget(label("Retomar","section"))
        rail.setContentsMargins(0,5,0,0)
        recent=QGridLayout()
        self.recent=[]
        for i in range(4):
            b=QPushButton()
            b.setIconSize(QSize(24,24))
            b.setStyleSheet("text-align:left;padding:7px;")
            b.clicked.connect(lambda _,n=i:self.launch(self.shortcuts[n][2]))
            b.setFixedSize(192,48)
            recent.addWidget(b,i,0)
            self.recent.append(b)
        rail.addLayout(recent)
        rail.addStretch()
        if not self.split:
            for n in range(rail.count()):
                if rail.itemAt(n).widget(): rail.itemAt(n).widget().hide()
            for b in self.recent: b.hide()
        rule=QFrame()
        rule.setFixedHeight(1)
        rule.setStyleSheet("background:rgba(127,133,145,52);")
        self.body.addWidget(rule)
        bottom = QHBoxLayout()
        bottom.addWidget(button("user-identity","Pasta pessoal",lambda:self.launch(["vetra-files"])))
        bottom.addWidget(label("Vetra  ·  "+("Disco pessoal" if Path("/run/vetra-persistent").exists() else "Sessão Live"),"hint"))
        bottom.addStretch()
        bottom.addWidget(button("preferences-system","Definições",lambda:self.launch(["vetra","settings"]),20))
        bottom.addWidget(button("system-reboot","Reiniciar",lambda:self.power("reboot"),20))
        bottom.addWidget(button("system-shutdown","Desligar",lambda:self.power("poweroff"),20))
        self.body.addLayout(bottom)

    def hideEvent(self,event):
        super().hideEvent(event)
        if desk.isVisible(): desk.focus_launcher(False)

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
            self.heading.setText("Resultados" if self.result else "Nenhuma aplicação encontrada")
        elif self.page:
            start=(self.page-1)*12
            self.result=sorted(APPS,key=lambda a:a[0])[start:start+12]
            self.heading.setText(f"Aplicações   {self.page} / 3")
            self.more.setText("Seguinte  ›" if self.page<3 else "‹  Fixadas")
        else:
            self.heading.setText("Aplicações fixadas")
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
        self.search.actions()[0].setIcon(icon("search"))
        self.filter("")
        history=read_json(STATE/"recent.json",[])
        self.shortcuts=[(Path(p).name,k,["vetra","open",p]) for p,k in history if Path(p).is_file()][:4]
        self.shortcuts.extend([(p,"files",["vetra","files",str(HOME/p)]) for p in ["Documentos","Transferências","Imagens","Vídeos"]])
        for i,b in enumerate(self.recent):
            title,key,_=self.shortcuts[i]
            b.setText("  "+b.fontMetrics().elidedText(title,Qt.TextElideMode.ElideRight,b.width()-54))
            b.setIcon(icon(key,True))
        desk.focus_launcher(True)
        super().present(rect, True)
        self.search.setFocus()

class Quick(Sheet):
    def __init__(self):
        super().__init__()
        self.setFixedWidth(396)
        head=QHBoxLayout()
        title=label("Controlos rápidos")
        title.setStyleSheet("font-size:13pt;font-weight:600;")
        head.addWidget(title)
        head.addStretch()
        head.addWidget(button("close","Fechar",self.close,18))
        self.body.addLayout(head)
        grid=QGridLayout()
        self.tiles={}
        for i,(name,image,key) in enumerate([("Rede","net","net"),("Som","audio","sound"),("Ecrã","display","display"),
                                           ("Silêncio","events","quiet"),("Luz noturna","theme","night"),("Escuro","contrast","dark")]):
            b=QToolButton()
            b.setObjectName("tile")
            b.setIcon(icon(image))
            b.setIconSize(QSize(20,20))
            b.setToolButtonStyle(Qt.ToolButtonStyle.ToolButtonTextUnderIcon)
            b.setText(name)
            b.setFixedSize(108,76)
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
        self.status.setMaximumWidth(260)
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
        for name,b in self.tiles.items():
            active=flags.get(name)
            color=fg
            fill=tint if active else base
            if active and cfg.get("theme","Noite") in ("Noite","Ameixa"): fill="#36466b"
            b.setStyleSheet(f"QToolButton {{border-radius:16px;background:{fill};color:{color};font-size:10pt;}} QToolButton:hover {{border:1px solid {muted};}}")
            from art import cached_icon
            b.setIcon(cached_icon({"sound":"audio","quiet":"events","night":"theme","dark":"contrast"}.get(name,name),False,("#afceff" if active and fill=="#36466b" else color)))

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
        if desk.depth>0 or self.height()>40:
            p.setRenderHint(QPainter.RenderHint.SmoothPixmapTransform)
            p.setOpacity(1 if self.height()>40 else desk.depth)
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
    def __init__(self,n):
        super().__init__()
        self.setFixedSize(29,29)
        self.setAccessibleName(f"Ambiente {n+1}")
        self.number=n+1
        self.amount=0.
        self.setCursor(Qt.CursorShape.PointingHandCursor)
    def mark(self,active):
        old=self.amount
        def step(t):
            self.amount=old+(float(active)-old)*t
            self.update()
        tween(self,"_marker",220,step)
    def paintEvent(self,e):
        p=QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        c=self.palette().windowText().color()
        c.setAlphaF(1. if self.underMouse() else .75+.25*self.amount)
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(c)
        if self.amount>0 or self.underMouse():
            p.setOpacity(.2 if self.amount==0 else .13+.14*self.amount)
            p.drawEllipse(QRectF(1,1,27,27))
            p.setOpacity(1.)
        p.setPen(c)
        p.drawText(self.rect(),Qt.AlignmentFlag.AlignCenter,str(self.number))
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
        self.brand.row.addSpacing(4)
        self.brand.row.addSpacing(4)
        self.spaces=[]
        self.workspace=None
        for n in range(3):
            b=Space(n)
            b.setToolTip(f"Ambiente {n+1}  ·  Super + {n+1}")
            b.clicked.connect(lambda _,i=n:run("wmctrl","-s",str(i)))
            self.brand.row.addWidget(b)
            self.spaces.append(b)
        self.row.addWidget(DockItem("grid","Aplicações",lambda:self.toggle(self.launcher)))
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
