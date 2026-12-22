"""Spatial desktop and glanceable, local widgets."""
import os,subprocess,time
from datetime import datetime
from pathlib import Path
from PyQt6.QtCore import QRectF,Qt,QTimer,QPoint,QRect,QDate,QLocale
from PyQt6.QtGui import QPainter,QColor,QPixmap,QPen,QFont,QPainterPath,QPolygonF
from PyQt6.QtWidgets import QApplication,QWidget,QMenu,QMessageBox
from art import icon
from data import (STATE,DESK,HOME,prefs,modify,read_json,recycled,safely,clipboard,
                  recycle,prompt,transfer,paste,pack,unpack)
from theme import colors
import lake
from overview import wallpaper
from motion import tween
from material import _draw_layer
from golden_shell import draw_menu_background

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
        self.space=0
        self.surfaces=[]
        self.previous=None
        self.mix=1.
        self.events=[]  # Delivery belongs to the shell, above application windows.
        self.shadows=[]
        self.setMouseTracking(True)
        self.setAcceptDrops(True)
        self.setFocusPolicy(Qt.FocusPolicy.StrongFocus)
        self.wall=STATE/"lago.png"
        self.last=None
        self.hover=self.anchor=self.current=self.drag=None
        self.selection=set()
        self.graph=[0.0]*45
        self.cpu=metrics()
        self.widget_rects={}
        self._layout_key=None
        self._trash_count=0
        self._minute=None
        self.timer=QTimer(self)
        self.timer.timeout.connect(lambda:self.refresh(periodic=True))
        self.timer.start(1000)
        QApplication.primaryScreen().geometryChanged.connect(self.fit)
        self.fit()

    def fit(self,*_):
        self.setGeometry(QApplication.primaryScreen().geometry())
        self.lower()
        self.last=None
        self.refresh()

    def refresh(self,periodic=False):
        previous=self.cfg if hasattr(self,"cfg") else {}
        old_trash=self._trash_count
        old_minute=self._minute
        self.cfg=prefs()
        self.cfg.setdefault("theme","Pérola")
        path=wallpaper(self.cfg,self.space)
        if path!=self.last:
            self.previous=self.image if self.last else None
            self.last=path
            pic=QPixmap(path)
            if pic.isNull():
                # The packaged Eclipse/Luz wallpapers normally load directly.
                # Generate Lago only when no selected image is usable, not on
                # every fresh Live boot or when a user first logs in.
                if not self.wall.exists():
                    try: lake.render(self.wall,QApplication.primaryScreen().size().width())
                    except OSError: pass
                pic=QPixmap(str(self.wall))
                if pic.isNull():
                    pic=QPixmap(max(1,self.width()),max(1,self.height()))
                    pic.fill(QColor(colors(self.cfg)[0]))
            self.image=pic.scaled(self.size(),Qt.AspectRatioMode.KeepAspectRatioByExpanding,Qt.TransformationMode.SmoothTransformation)
            # The pixmap has already been sized in desktop logical coordinates.
            # Do not let an @2x wallpaper filename halve it a second time.
            self.image.setDevicePixelRatio(1.)
            if self.previous is not None:
                def blend(t):
                    self.mix=t
                    if t>=1.: self.previous=None
                    for surface in self.surfaces: surface.update()
                    self.update()
                tween(self,"_wallpaper",440,blend)
        if self.cfg!=previous:
            for surface in self.surfaces: surface.update()
        # Refresh dynamic widgets at 1 Hz without repainting a 4K wallpaper or
        # walking/repacking the whole desktop on every timer tick.
        if self.cfg.get("stats",False) and self.width()>=720:
            total,idle,ram=metrics()
            cpu=1-(idle-self.cpu[1])/max(1,total-self.cpu[0])
            self.cpu=(total,idle,ram)
            self.graph=self.graph[1:]+[max(0,min(1,cpu))]
        self._trash_count=len(recycled()) if "trash" in self.cfg.get("links",[]) else 0
        self._minute=datetime.now().strftime("%Y-%m-%d %H:%M")
        try: stamp=DESK.stat().st_mtime_ns
        except OSError: stamp=None
        # Compare the inputs affecting icon positions and artwork. A full update
        # remains the conservative path for input and configuration transitions.
        layout_key=(self.width(),self.height(),self.last,stamp, self.cfg.copy())
        if periodic and layout_key==self._layout_key and self.previous is None:
            dirty=[]
            for k in ("monitor","agenda-list"):
                if k in self.widget_rects: dirty.append(self.widget_rects[k].adjusted(-14,-14,14,18))
            if self._minute!=old_minute and "agenda" in self.widget_rects:
                dirty.append(self.widget_rects["agenda"].adjusted(-14,-14,14,18))
            if self._trash_count!=old_trash and "trash" in self.rects: dirty.append(self.rects["trash"].adjusted(-3,-8,3,3))
            for area in dirty: self.update(area)
            return
        self._layout_key=layout_key
        self.entries={}
        for name in self.cfg.get("links",[]):
            if name=="computer": self.entries[name]=("Computador","display",["files","/"])
            elif name in self.names: self.entries[name]=(self.names[name],name,[name])
        try: listed=sorted(DESK.iterdir(),key=lambda x:x.name.casefold())
        except OSError: listed=[]
        for path in listed:
            if path.name.startswith("."): continue
            typ={"pdf":"pdf","jpg":"photos","png":"photos","zip":"archive","docx":"writer","xlsx":"tables","pptx":"slides","mp3":"media","mp4":"media"}.get(path.suffix.lower()[1:],"notes")
            self.entries[str(path)]=(path.name,"files" if path.is_dir() else typ,["files" if path.is_dir() else "open",str(path)])
        self.selection.intersection_update(self.entries)
        self.rects={}
        self.unit=self.cfg.get("icons",46)
        self.dx,self.dy=self.unit+54,self.unit+52
        self.rows=max(1,(self.height()-132)//self.dy)
        self.cols=max(1,(self.width()-26)//self.dx)
        self.positions={}
        self.reserved=[]
        self.center_clock=Path(self.last).name in ("Eclipse.jpg","Luz.jpg")
        if self.width()>=720:
            height=0
            if self.cfg.get("clock",False):
                if self.center_clock:
                    clock=QRect(0,0,320,154)
                    clock.moveCenter(self.rect().center())
                    self.reserved.append(clock)
                else: height+=163
            if self.cfg.get("stats",False): height+=117
            if self.cfg.get("calendar"): height+=94
            if height:
                self.reserved.append(QRect(self.width()-254 if self.cfg.get("side","left")=="right" else 18,76,235,height))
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
        def cell(i,j):
            return QRect(self.width()-13-(i+1)*self.dx,48+j*self.dy,self.dx-3,self.dy-4)
        def free(i,j):
            return (i,j) not in occupied and not any(cell(i,j).intersects(r) for r in self.reserved)
        if not free(x,y):
            for n in range(self.rows*self.cols):
                x,y=divmod(n,self.rows)
                if free(x,y): break
            else: return
        self.positions[key]=(x,y)
        self.rects[key]=cell(x,y)

    def paintEvent(self,event):
        p=QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        p.drawPixmap((self.width()-self.image.width())//2,(self.height()-self.image.height())//2,self.image)
        if self.previous is not None:
            p.setOpacity(1.-self.mix)
            p.drawPixmap((self.width()-self.previous.width())//2,(self.height()-self.previous.height())//2,self.previous)
            p.setOpacity(1.)
        if Path(self.last).name not in ("Seda.jpg","Eclipse.jpg") and self.cfg.get("theme") in ("Noite","Ameixa","Contraste"):
            p.fillRect(self.rect(),QColor(7,15,34,105))
        if self.cfg.get("night"): p.fillRect(self.rect(),QColor(255,136,35,42))
        region=event.region()
        for key,r in self.rects.items():
            title,art,_=self.entries[key]
            if self.drag is not None and key in self.selection: r=r.translated(self.drag)
            if not region.intersects(r.adjusted(-4,-6,4,4)): continue
            if key in self.selection or key==self.hover:
                p.setPen(QPen(QColor(255,255,255,135),1))
                p.setBrush(QColor(183,218,255,107 if key in self.selection else 56))
                p.drawRoundedRect(r,11,11)
            px=self.unit
            x,y=r.center().x()-px//2,r.top()+7
            icon(art,True).paint(p,QRect(x,y,px,px))
            if key=="trash":
                count=self._trash_count
                if count:
                    p.setPen(Qt.PenStyle.NoPen)
                    p.setBrush(QColor("#3267df"))
                    p.drawEllipse(x+px-13,y-3,19,19)
                    p.setPen(QColor("white"))
                    p.drawText(QRect(x+px-13,y-3,19,19),Qt.AlignmentFlag.AlignCenter,str(count))
            p.setFont(QFont("Noto Sans",9,QFont.Weight.Medium))
            line=QRect(r.x(),y+px+4,r.width(),22)
            title=p.fontMetrics().elidedText(title,Qt.TextElideMode.ElideRight,line.width()-4)
            light=Path(self.last).name in ("Maré.jpg","Íris.jpg","Luz.jpg","Giz.jpg") and self.cfg.get("theme") not in ("Noite","Ameixa","Contraste")
            for off in ([] if light else [(-1,0),(0,1),(1,0),(0,2)]):
                p.setPen(QColor(15,27,51,127))
                p.drawText(line.translated(*off),Qt.AlignmentFlag.AlignCenter,title)
            p.setPen(QColor("#16334b" if light else "white"))
            p.drawText(line,Qt.AlignmentFlag.AlignCenter,title)
        if self.anchor is not None and not self.current and self.drag is not None:
            p.setBrush(QColor(85,145,254,64))
            p.setPen(QColor("#b2dbff"))
            p.drawRect(QRect(self.anchor,self.anchor+self.drag).normalized())
        self.widgets(p)
        if region.intersects(QRect(0,0,self.width(),32)):
            p.save();p.setClipRect(0,0,self.width(),32);draw_menu_background(p,self,self);p.restore()
        p.setPen(Qt.PenStyle.NoPen)
        for x,y,width,height in self.shadows:
            if not region.intersects(QRect(x-26,y-19,width+52,height+52)): continue
            # Never stamp a filled copy of the window into the wallpaper. If
            # X exposes its old position before the next paint, only the soft
            # external fringe can be exposed, not a second, dark window body.
            mask=QPainterPath();mask.setFillRule(Qt.FillRule.OddEvenFill)
            mask.addRect(QRectF(x-27,y-20,width+54,height+54))
            mask.addRoundedRect(QRectF(x,y,width,height),26,26)
            p.save();p.setClipPath(mask,Qt.ClipOperation.IntersectClip)
            for n in range(26,0,-2):
                p.setBrush(QColor(8,18,37,max(1,13-n//2)))
                p.drawRoundedRect(x-n,y+7-n,width+n*2,height+n*2,26+n,26+n)
            p.restore()
        p.end()

    def widgets(self,p):
        self.widget_rects={}
        if self.width()<720: return
        x=self.width()-254 if self.cfg.get("side","left")=="right" else 18
        y=76
        dark=self.cfg.get("theme") in ("Noite","Ameixa","Contraste")
        fg=QColor("#f5f8ff" if dark else "#1a273f")
        sub=QColor("#d3dae9" if dark else "#45536a")
        accent=QColor("#c0d8ff" if dark else colors(self.cfg)[5])
        def card(name,h):
            nonlocal y
            r=QRect(x,y,235,h)
            self.widget_rects[name]=r
            p.setPen(Qt.PenStyle.NoPen)
            for i in range(10,0,-2):
                p.setBrush(QColor(16,54,77,5))
                p.drawRoundedRect(r.adjusted(-i,4-i,i,4+i),16+i,16+i)
            p.save()
            path=QPainterPath()
            path.addRoundedRect(QRectF(r),24,24)
            p.setClipPath(path)
            solid=self.cfg.get("solid_surfaces") or self.cfg.get("theme")=="Contraste"
            if not solid:
                p.setRenderHint(QPainter.RenderHint.SmoothPixmapTransform)
                _draw_layer(p,QRectF(r),QPoint(),self,self.image)
                if self.previous is not None and self.mix<1:
                    p.setOpacity(1-self.mix)
                    _draw_layer(p,QRectF(r),QPoint(),self,self.previous)
                    p.setOpacity(1)
            p.fillRect(r,QColor(15,15,20,255 if solid else 148) if dark else QColor(250,252,255,255 if solid else 199))
            p.restore()
            p.setPen(QPen(QColor(255,255,255,55 if dark else 185),1))
            p.setBrush(Qt.BrushStyle.NoBrush)
            p.drawPath(path)
            y+=h+9
            return r.y()
        def text(value,a,b,size=9,col=fg):
            p.setPen(col)
            p.setFont(QFont("Noto Sans",size))
            p.drawText(x+a,b,str(value))
        now=datetime.now()
        if self.cfg.get("clock",False):
            native=self.center_clock
            rect=QRect(0,0,320,154)
            rect.moveCenter(self.rect().center())
            if not native:
                rect.moveTopLeft(QPoint(x,y))
                rect.setWidth(235)
                card("agenda",154)
            self.widget_rects["agenda"]=rect
            p.setPen(fg)
            font=QFont("Noto Sans")
            font.setWeight(QFont.Weight.Medium)
            font.setPixelSize(76 if native else 58)
            font.setLetterSpacing(QFont.SpacingType.AbsoluteSpacing,-4)
            p.setFont(font)
            p.drawText(rect.adjusted(0,0,0,-36),Qt.AlignmentFlag.AlignCenter,now.strftime("%H:%M"))
            font.setPixelSize(15 if native else 13)
            font.setLetterSpacing(QFont.SpacingType.AbsoluteSpacing,.45)
            font.setWeight(QFont.Weight.Normal)
            p.setFont(font)
            p.setPen(sub)
            date=QLocale("pt_PT").toString(QDate.currentDate(),"dddd, d 'de' MMMM").capitalize()
            p.drawText(rect.adjusted(0,91,0,-15),Qt.AlignmentFlag.AlignCenter,date)
            p.setPen(Qt.PenStyle.NoPen)
        if self.cfg.get("stats",False):
            t=card("monitor",108)
            for i,(name,metric,key) in enumerate([("Processador",self.graph[-1],"devices"),("Memória",self.cpu[2],"monitor")]):
                top=t+14+i*46
                icon(key).paint(p,QRect(x+16,top+2,18,18))
                text(name,44,top+16,10,sub)
                value=f"{metric:.0%}"
                text(value,216-p.fontMetrics().horizontalAdvance(value),top+16,10)
                p.setPen(Qt.PenStyle.NoPen)
                if i==0:
                    trace=QPainterPath()
                    for n,v in enumerate(self.graph):
                        (trace.moveTo if n==0 else trace.lineTo)(x+44+173*n/(len(self.graph)-1),top+34-13*v)
                    p.setPen(QPen(accent,1.7))
                    p.setBrush(Qt.BrushStyle.NoBrush)
                    p.drawPath(trace)
                else:
                    for w,c in [(173,"#414450" if dark else "#d7d9de"),(max(4,int(173*metric)),accent)]:
                        p.setBrush(QColor(c))
                        p.drawRoundedRect(x+44,top+26,w,4,2,2)
        if self.cfg.get("calendar",False):
            t=card("agenda-list",85)
            text("Hoje",16,t+25,11)
            items=read_json(STATE/"agenda.json",{}).get(now.date().isoformat(),[])
            text((items[0] if items else "Sem compromissos")[:28],16,t+55,10,sub)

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
        self.setFocus()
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
        old=self.hover
        self.hover=self.hit(pt)
        if self.drag is not None:
            self.update()
        elif old!=self.hover:
            for key in (old,self.hover):
                if key in self.rects: self.update(self.rects[key].adjusted(-4,-6,4,4))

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
                    self.place(k,x-round(self.drag.x()/self.dx),y+round(self.drag.y()/self.dy))
                modify(positions=self.positions)
        self.anchor=self.current=self.drag=None
        self.refresh()

    def mouseDoubleClickEvent(self,e):
        key=self.hit(e.position().toPoint())
        if key and e.button()==Qt.MouseButton.LeftButton: launch(*self.entries[key][2])
        self.anchor=self.current=self.drag=None

    def keyPressEvent(self,event):
        k=event.key()
        paths=self.files()
        ctrl=event.modifiers() & Qt.KeyboardModifier.ControlModifier
        if ctrl and k==Qt.Key.Key_A: self.selection=set(self.rects)
        elif ctrl and k in (Qt.Key.Key_X,Qt.Key.Key_C) and paths: clipboard(paths,k==Qt.Key.Key_X)
        elif ctrl and k==Qt.Key.Key_V: safely(self,lambda:paste(DESK))
        elif ctrl and event.modifiers() & Qt.KeyboardModifier.ShiftModifier and k==Qt.Key.Key_N:
            safely(self,lambda:prompt(self,DESK,"folder"))
        elif k==Qt.Key.Key_F2 and len(paths)==1: safely(self,lambda:prompt(self,DESK,"rename",paths[0]))
        elif k==Qt.Key.Key_Delete and paths: safely(self,lambda:recycle(paths))
        elif k==Qt.Key.Key_Escape: self.selection.clear()
        elif k in (Qt.Key.Key_Return,Qt.Key.Key_Enter) and len(self.selection)==1:
            launch(*self.entries[next(iter(self.selection))][2])
        self.refresh()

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
