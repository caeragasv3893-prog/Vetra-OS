"""Spatial desktop and glanceable, local widgets."""
import os,subprocess
from datetime import datetime
from pathlib import Path
from PyQt6.QtCore import Qt,QTimer,QPoint,QRect,QDate,QLocale
from PyQt6.QtGui import QPainter,QColor,QPixmap,QPen,QFont,QPainterPath,QPolygonF
from PyQt6.QtWidgets import QApplication,QWidget,QMenu,QMessageBox
from art import icon
from data import (STATE,DESK,HOME,prefs,modify,read_json,recycled,safely,clipboard,
                  recycle,prompt,transfer,paste,pack,unpack)
from theme import colors
import lake

def launch(*args):
    subprocess.Popen(["vetra",*args],start_new_session=True)

def metrics():
    cpu=list(map(int,Path("/proc/stat").read_text().splitlines()[0].split()[1:9]))
    ram={l.split(":")[0]:int(l.split()[1]) for l in Path("/proc/meminfo").read_text().splitlines()[:5]}
    return sum(cpu),cpu[3]+cpu[4],1-ram["MemAvailable"]/ram["MemTotal"]

class Desktop(QWidget):
    def __init__(self,names):
        super().__init__(None,Qt.WindowType.FramelessWindowHint|Qt.WindowType.BypassWindowManagerHint)
        self.names=names
        self.shadows=[]
        self.setMouseTracking(True)
        self.setAcceptDrops(True)
        self.setFocusPolicy(Qt.FocusPolicy.StrongFocus)
        self.wall=STATE/"lago.png"
        if not self.wall.exists(): lake.render(self.wall,QApplication.primaryScreen().size().width())
        self.last=None
        self.hover=self.anchor=self.current=self.drag=None
        self.selection=set()
        self.graph=[0.0]*45
        self.cpu=metrics()
        self.widget_rects={}
        self.timer=QTimer(self)
        self.timer.timeout.connect(self.refresh)
        self.timer.start(1000)
        QApplication.primaryScreen().geometryChanged.connect(self.fit)
        self.fit()

    def fit(self,*_):
        self.setGeometry(QApplication.primaryScreen().geometry())
        self.lower()
        self.last=None
        self.refresh()

    def refresh(self):
        self.cfg=prefs()
        path=self.cfg.get("wall",str(self.wall))
        if path!=self.last:
            self.last=path
            pic=QPixmap(path)
            if pic.isNull(): pic=QPixmap(str(self.wall))
            self.image=pic.scaled(self.size(),Qt.AspectRatioMode.KeepAspectRatioByExpanding,Qt.TransformationMode.SmoothTransformation)
        total,idle,ram=metrics()
        cpu=1-(idle-self.cpu[1])/max(1,total-self.cpu[0])
        self.cpu=(total,idle,ram)
        self.graph=self.graph[1:]+[max(0,min(1,cpu))]
        self.entries={}
        for name in self.cfg.get("links",["computer","trash","web","notes"]):
            if name=="computer": self.entries[name]=("Computador","display",["files","/"])
            elif name in self.names: self.entries[name]=(self.names[name],name,[name])
        for path in sorted(DESK.iterdir(),key=lambda x:x.name.casefold()):
            if path.name.startswith("."): continue
            typ={"pdf":"pdf","jpg":"photos","png":"photos","zip":"archive","docx":"writer","xlsx":"tables","pptx":"slides","mp3":"media","mp4":"media"}.get(path.suffix.lower()[1:],"notes")
            self.entries[str(path)]=(path.name,"files" if path.is_dir() else typ,["files" if path.is_dir() else "open",str(path)])
        self.selection.intersection_update(self.entries)
        self.rects={}
        self.unit=self.cfg.get("icons",46)
        self.dx,self.dy=self.unit+54,self.unit+52
        self.rows=max(1,(self.height()-76)//self.dy)
        self.cols=max(1,(self.width()-24)//self.dx)
        self.positions={}
        if self.cfg.get("visible",True):
            stored=self.cfg.get("positions",{})
            order=sorted(self.entries,key=lambda k:k not in stored)
            for k in order:
                x,y=stored.get(k,[0,0])
                self.place(k,x,y)
        self.update()

    def place(self,key,x,y):
        occupied=set(self.positions.values())
        x=max(0,min(x,self.cols-1))
        y=max(0,min(y,self.rows-1))
        if (x,y) in occupied:
            for n in range(self.rows*self.cols):
                x,y=divmod(n,self.rows)
                if (x,y) not in occupied: break
            else: return
        self.positions[key]=(x,y)
        self.rects[key]=QRect(12+x*self.dx,13+y*self.dy,self.dx-3,self.dy-4)

    def paintEvent(self,event):
        p=QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        p.drawPixmap((self.width()-self.image.width())//2,(self.height()-self.image.height())//2,self.image)
        if self.cfg.get("theme") in ("Noite","Ameixa","Contraste"):
            p.fillRect(self.rect(),QColor(7,15,34,105))
        if self.cfg.get("night"): p.fillRect(self.rect(),QColor(255,136,35,42))
        for key,r in self.rects.items():
            title,art,_=self.entries[key]
            if self.drag is not None and key in self.selection: r=r.translated(self.drag)
            if key in self.selection or key==self.hover:
                p.setPen(QPen(QColor(255,255,255,135),1))
                p.setBrush(QColor(183,218,255,107 if key in self.selection else 56))
                p.drawRoundedRect(r,11,11)
            px=self.unit
            x,y=r.center().x()-px//2,r.top()+7
            p.drawPixmap(x,y,icon(art,True).pixmap(px,px))
            if key=="trash":
                count=len(recycled())
                if count:
                    p.setPen(Qt.PenStyle.NoPen)
                    p.setBrush(QColor("#3267df"))
                    p.drawEllipse(x+px-13,y-3,19,19)
                    p.setPen(QColor("white"))
                    p.drawText(QRect(x+px-13,y-3,19,19),Qt.AlignmentFlag.AlignCenter,str(count))
            p.setFont(QFont("Noto Sans",9,QFont.Weight.Medium))
            line=QRect(r.x(),y+px+4,r.width(),22)
            title=p.fontMetrics().elidedText(title,Qt.TextElideMode.ElideRight,line.width()-4)
            for off in [(-1,0),(0,1),(1,0),(0,2)]:
                p.setPen(QColor(15,27,51,127))
                p.drawText(line.translated(*off),Qt.AlignmentFlag.AlignCenter,title)
            p.setPen(QColor("white"))
            p.drawText(line,Qt.AlignmentFlag.AlignCenter,title)
        if self.anchor is not None and not self.current and self.drag is not None:
            p.setBrush(QColor(85,145,254,64))
            p.setPen(QColor("#b2dbff"))
            p.drawRect(QRect(self.anchor,self.anchor+self.drag).normalized())
        self.widgets(p)
        p.setPen(Qt.PenStyle.NoPen)
        for x,y,width,height in self.shadows:
            for n in range(26,0,-2):
                p.setBrush(QColor(8,18,37,max(1,13-n//2)))
                p.drawRoundedRect(x-n,y+7-n,width+n*2,height+n*2,14+n,14+n)
        p.end()

    def widgets(self,p):
        self.widget_rects={}
        if self.width()<720: return
        x=self.width()-254 if self.cfg.get("side","right")=="right" else 16
        y=20
        fg=QColor("#f5f8ff")
        sub=QColor("#d3dae9")
        def card(name,h):
            nonlocal y
            r=QRect(x,y,235,h)
            self.widget_rects[name]=r
            p.setPen(QPen(QColor(255,255,255,48),1))
            p.setBrush(QColor(17,26,43,207))
            p.drawRoundedRect(r,16,16)
            y+=h+9
            return r.y()
        def text(value,a,b,size=9,col=fg):
            p.setPen(col)
            p.setFont(QFont("Noto Sans",size))
            p.drawText(x+a,b,str(value))
        now=datetime.now()
        if self.cfg.get("clock",True):
            t=card("agenda",106)
            text(now.strftime("%H:%M"),17,t+49,28)
            text(QLocale("pt_PT").toString(QDate.currentDate(),"dddd, d 'de' MMMM").capitalize(),18,t+76,10)
            text("Lisboa   ·   "+now.astimezone().tzname(),18,t+94,8,sub)
            text(now.strftime("%S"),148,t+47,12,sub)
        if self.cfg.get("stats",True):
            t=card("monitor",132)
            text("Processador",16,t+24,9,sub)
            text(f"{self.graph[-1]:.0%}",170,t+25,11)
            points=QPainterPath()
            for i,v in enumerate(self.graph):
                (points.moveTo if i==0 else points.lineTo)(x+17+i*4.55,t+73-39*v)
            p.setPen(QPen(QColor("#9fc1ff"),1.8))
            p.setBrush(Qt.BrushStyle.NoBrush)
            p.drawPath(points)
            text("Memória",16,t+99,9,sub)
            text(f"{self.cpu[2]:.0%}",170,t+99,11)
            p.setPen(Qt.PenStyle.NoPen)
            for width,color in [(201,"#475060"),(int(201*self.cpu[2]),"#99baff")]:
                p.setBrush(QColor(color))
                p.drawRoundedRect(x+17,t+110,width,5,2,2)
        if self.cfg.get("calendar",False):
            t=card("agenda-list",85)
            text("Hoje",16,t+25,11)
            items=read_json(STATE/"agenda.json",{}).get(now.date().isoformat(),[])
            text((items[0] if items else "Sem compromissos")[:28],16,t+55,10,sub)
        events=read_json(STATE/"events.json",[])
        if events and self.cfg.get("alerts",True) and not self.cfg.get("quiet"):
            t=card("events",76)
            text("Notificações",16,t+26,10)
            text(events[0][0],178,t+26,8,sub)
            text(events[0][1][:29],16,t+54,9,sub)

    def hit(self,pt):
        return next((k for k,r in self.rects.items() if r.contains(pt)),None)

    def mousePressEvent(self,e):
        if e.button()!=Qt.MouseButton.LeftButton: return
        pt=e.position().toPoint()
        for key,box in self.widget_rects.items():
            if box.contains(pt):
                launch(key.split("-")[0])
                return
        self.anchor=pt
        self.current=self.hit(pt)
        self.drag=None
        if e.modifiers() & Qt.KeyboardModifier.ControlModifier and self.current:
            self.selection.symmetric_difference_update([self.current])
        elif not self.current or self.current not in self.selection:
            self.selection={self.current} if self.current else set()
        self.update()

    def mouseMoveEvent(self,e):
        pt=e.position().toPoint()
        if self.anchor is not None and e.buttons() & Qt.MouseButton.LeftButton:
            if (pt-self.anchor).manhattanLength()>5:
                self.drag=pt-self.anchor
                if not self.current:
                    box=QRect(self.anchor,pt).normalized()
                    self.selection={k for k,r in self.rects.items() if r.intersects(box)}
        self.hover=self.hit(pt)
        self.update()

    def mouseReleaseEvent(self,e):
        if self.current and self.drag is not None and self.current in self.positions:
            target=self.hit(e.position().toPoint())
            paths=self.files()
            if target not in self.selection and target=="trash" and paths:
                safely(self,lambda:recycle(paths))
            elif target not in self.selection and target and target.startswith("/") and Path(target).is_dir() and paths:
                safely(self,lambda:transfer(paths,Path(target),True))
            else:
                moves={k:self.positions.pop(k) for k in self.selection if k in self.positions}
                for k,(x,y) in moves.items():
                    self.place(k,x+round(self.drag.x()/self.dx),y+round(self.drag.y()/self.dy))
                modify(positions=self.positions)
        self.anchor=self.current=self.drag=None
        self.refresh()

    def mouseDoubleClickEvent(self,e):
        key=self.hit(e.position().toPoint())
        if key and e.button()==Qt.MouseButton.LeftButton: launch(*self.entries[key][2])
        self.anchor=self.current=self.drag=None

    def files(self):
        return [Path(k) for k in self.selection if k.startswith("/")]

    def dragEnterEvent(self,e):
        if e.mimeData().hasUrls(): e.acceptProposedAction()

    def dropEvent(self,e):
        paths=[Path(u.toLocalFile()) for u in e.mimeData().urls() if u.isLocalFile()]
        safely(self,lambda:transfer(paths,DESK))
        e.setDropAction(Qt.DropAction.CopyAction)
        e.accept()
        self.refresh()

    def contextMenuEvent(self,e):
        key=self.hit(e.pos())
        if key and key not in self.selection: self.selection={key}
        self.update()
        menu=QMenu(self)
        def add(text,art,action,parent=menu):
            item=parent.addAction(icon(art),text)
            item.triggered.connect(lambda _:safely(self,action))
        if key:
            add("Abrir","folder",lambda:launch(*self.entries[key][2]))
            if key.startswith("/"):
                paths=self.files()
                add("Copiar","copy",lambda:clipboard(paths))
                add("Cortar","cut",lambda:clipboard(paths,True))
                add("Mudar nome","notes",lambda:prompt(self,DESK,"rename",Path(key)))
                add("Comprimir em ZIP","archive",lambda:pack(paths))
                if key.lower().endswith(".zip"): add("Extrair aqui","archive",lambda:unpack(Path(key)))
                menu.addSeparator()
                add("Mover para a Reciclagem","trash",lambda:recycle(paths))
            else:
                add("Remover atalho","close",lambda:modify(links=[k for k in self.entries if not k.startswith("/") and k!=key]))
        else:
            add("Nova pasta","folder",lambda:prompt(self,DESK,"folder"))
            add("Nova nota","notes",lambda:prompt(self,DESK,"txt"))
            add("Colar","paste",lambda:paste(DESK))
            links=menu.addMenu("Adicionar atalho")
            current=[k for k in self.entries if not k.startswith("/")]
            for k,n in {"computer":"Computador",**self.names}.items():
                if k not in current: add(n,k,lambda item=k:modify(links=current+[item]),links)
            menu.addSeparator()
            add("Organizar ícones","grid",lambda:modify(positions={}))
            add("Ocultar ícones" if self.cfg.get("visible",True) else "Mostrar ícones","list",lambda:modify(visible=not self.cfg.get("visible",True)))
            add("Atualizar","updates",self.refresh)
            menu.addSeparator()
            add("Abrir no Terminal","terminal",lambda:launch("terminal",str(DESK)))
            add("Definições de ecrã","display",lambda:launch("display"))
            add("Personalizar","personal",lambda:launch("personal"))
        menu.exec(e.globalPos())
        menu.deleteLater()
        self.refresh()
