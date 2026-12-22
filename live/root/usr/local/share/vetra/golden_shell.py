"""Native Vetra desktop chrome. Logical dimensions throughout; no screen capture."""
import unicodedata
from pathlib import Path
from PyQt6.QtCore import Qt, QPoint, QRectF, QSize, QEvent
from PyQt6.QtGui import QColor, QPainter,QImage
from PyQt6.QtWidgets import (QApplication,QWidget,QMenu,QPushButton,QHBoxLayout,QVBoxLayout,QMessageBox,
                             QLineEdit,QListWidget,QListWidgetItem,QLabel)
from art import cached_icon, icon
from data import STATE, read_json
from material import paint_material,live_surface
from motion import glide
from theme import colors
import shell_shape


def draw_menu_background(p, widget, desk):
    """Both menu bar ends and the empty bar sample the same wallpaper coordinate."""
    height=min(34,widget.height());box=QRectF(0,0,widget.width(),height)
    solid=desk.cfg.get("solid_surfaces",False) or desk.cfg.get("theme")=="Contraste"
    light=QColor(colors(desk.cfg)[0]).lightness()>127
    if widget is not desk and not solid and live_surface(widget,desk):
        p.save();p.setCompositionMode(QPainter.CompositionMode.CompositionMode_Source)
        p.fillRect(box,Qt.GlobalColor.transparent);p.restore();return
    if solid or desk.image is None or desk.image.isNull():
        p.fillRect(box,QColor("#eeeeef" if light else "#252630"));return
    # In a noncomposited X11 session emulate a clear menu bar by drawing only
    # our wallpaper in EXACT desktop coordinates. It does not dim the wallpaper,
    # read another window or leave a charcoal stripe across the top of the display.
    origin=desk.mapFromGlobal(widget.mapToGlobal(QPoint()))
    p.save();p.setClipRect(box)
    def layer(image):
        p.drawPixmap((desk.width()-image.width())//2-origin.x(),(desk.height()-image.height())//2-origin.y(),image)
    layer(desk.image)
    if desk.previous is not None and desk.mix<1:
        p.setOpacity(1-desk.mix);layer(desk.previous);p.setOpacity(1)
    if Path(desk.last).name not in ("Seda.jpg","Eclipse.jpg") and desk.cfg.get("theme") in ("Noite","Ameixa","Contraste"):
        p.fillRect(box,QColor(7,15,34,105))
    if desk.cfg.get("night"):p.fillRect(box,QColor(255,136,35,42))
    p.restore()


def draw_dock(p, w, desk):
    p.setRenderHint(QPainter.RenderHint.Antialiasing)
    wave=getattr(w,"wave",None);box=wave.shelf if wave and not wave.shelf.isEmpty() else w.rect()
    if getattr(wave,"shapes",None):shell_shape.apply(w,wave.shapes)
    radius=min(30.,box.height()*.33)
    base=colors(desk.cfg)[0]
    if Path(desk.last).name in ("Luz.jpg","Eclipse.jpg") and not desk.cfg.get("solid_surfaces") and desk.cfg.get("theme")!="Contraste":base="#555961"
    if box.y():
        live=bool(getattr(desk,"live_glass_active",False)) and not desk.cfg.get("solid_surfaces") and desk.cfg.get("theme")!="Contraste"
        p.setCompositionMode(QPainter.CompositionMode.CompositionMode_Source)
        p.fillRect(w.rect(),Qt.GlobalColor.transparent if live else QColor(base))
        p.setCompositionMode(QPainter.CompositionMode.CompositionMode_SourceOver)
    paint_material(p,w,desk,base,"dock",radius,box)


class ShellMenu(QMenu):
    """Actual QMenu popup: a native rounded region, not white corner pixels."""
    def __init__(self,parent,host):
        super().__init__(parent);self.host=host
        self.setProperty("vetraOwnGlass",False)
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground)
        self.setStyleSheet("QMenu{background:transparent;border:0;padding:6px;}QMenu::item{border-radius:6px;padding:5px 22px 5px 10px;}")
    def showEvent(self,event):
        super().showEvent(event)
        if not hasattr(self,"_liveRegistration"):
            try:from glass_client import attach_surface
            except ImportError:return  # mixed-version modules: remain neutral and opaque
            def state(active):self.setProperty("vetraOwnGlass",bool(active));self.update()
            self._liveRegistration=attach_surface(self,state)
    def resizeEvent(self,event):
        super().resizeEvent(event);shell_shape.single(self,13)
    def moveEvent(self,event):
        super().moveEvent(event);self.update()
    def paintEvent(self,event):
        layer=getattr(self.host,"desktopSurface",None)
        if layer is not None:
            shell_shape.single(self,13);p=QPainter(self);base=colors(layer.cfg)[0];shell_shape.clear(p,self,base)
            paint_material(p,self,layer,base,"sheet",13,QRectF(self.rect()),clear=False);p.end()
        super().paintEvent(event)


def bar_inks(desk,widgets):
    """Choose ink over the actual local wallpaper, never outline type or inspect windows.

    Rasterizing a private 34px wallpaper strip once per scene change ensures
    its scale, crop, transition and night tint match the visible desktop exactly.
    """
    pic=getattr(desk,"image",None);old=getattr(desk,"previous",None)
    sig=(desk.width(),desk.height(),pic.cacheKey() if pic else 0,old.cacheKey() if old else 0,
         round(desk.mix,2) if old else 1,desk.cfg.get("night"),desk.cfg.get("theme"),desk.cfg.get("solid_surfaces"))
    cache=getattr(desk,"_barColors",None)
    if cache is None or cache[0]!=sig:
        art=QImage(max(1,desk.width()),34,QImage.Format.Format_RGB32)
        art.fill(QColor("#858585"))
        p=QPainter(art);draw_menu_background(p,desk,desk);p.end()
        cache=desk._barColors=(sig,art,{})
    art,inks=cache[1:]
    def value(c):
        def linear(n):
            n=n/255.
            return n/12.92 if n<=.04045 else ((n+.055)/1.055)**2.4
        return sum(k*linear(v) for k,v in zip((.2126,.7152,.0722),c.getRgb()[:3]))
    dark=value(QColor("#0c0c0c"))
    result=[]
    for w in widgets:
        pos=desk.mapFromGlobal(w.mapToGlobal(QPoint()))
        key=(pos.x(),pos.y(),w.width(),w.height())
        if key not in inks:
            x,y,width,height=key
            luminances=sorted(value(art.pixelColor(max(0,min(art.width()-1,round(x+width*i))),
                                          max(0,min(art.height()-1,round(y+height*j))))) for i in
                               (.2,.3,.4,.5,.6,.7,.8) for j in (.33,.5,.67))
            # Compare the contrast at each end of the locally sampled range;
            # outlying one-pixel details need not flip a whole menu word.
            light_contrast=1.05/(luminances[-3]+.05)
            dark_contrast=(luminances[2]+.05)/(dark+.05)
            inks[key]="#ffffff" if light_contrast>=dark_contrast else "#0c0c0c"
        result.append(inks[key])
    return tuple(result)


def hover_ink(ink):
    return "rgba(255,255,255,46)" if ink=="#ffffff" else "rgba(30,30,30,36)"


class MenuStrip(QWidget):
    """Real shell actions, not a row of pretend application menu titles."""
    def __init__(self,host,parent):
        super().__init__(parent)
        self.host=host
        self.row=QHBoxLayout(self);self.row.setSpacing(0);self.row.setContentsMargins(0,0,0,0)
        self.controls=[]
        for title,kind in (("Vetra","system"),("Ficheiros","active"),("Ficheiro","file"),("Editar","edit"),("Visualizar","view"),("Ir","go"),("Janela","window"),("Ajuda","help")):
            b=QPushButton("" if kind=="system" else title,self)
            b.setAccessibleName({"system":"Menu Vetra","active":"Aplicação ativa","go":"Ir para","window":"Menu Janela","file":"Menu Ficheiro","edit":"Menu Editar","view":"Visualizar","help":"Ajuda"}[kind])
            b.setCursor(Qt.CursorShape.PointingHandCursor)
            b.setFixedHeight(27);b.setObjectName("systemMenu_"+kind)
            b.setStyleSheet("QPushButton{padding:1px 10px;border:0;border-radius:6px;color:white;font-size:14px;font-weight:"+("650" if kind=="active" else "500")+";}QPushButton:hover,QPushButton:pressed{background:rgba(255,255,255,46);}")
            if kind=="system":
                b.setIcon(cached_icon("/usr/share/icons/hicolor/scalable/apps/vetra.svg",False,"#ffffff"))
                b.setIconSize(QSize(18,18));b.setFixedWidth(30)
            b.clicked.connect(lambda _,k=kind,a=b:self.show_menu(k,a))
            self.controls.append(b);self.row.addWidget(b)
        self.active_label="Ficheiros"
    def appearance(self,inks):
        for i,(b,fg) in enumerate(zip(self.controls,inks)):
            hover=hover_ink(fg)
            b.setStyleSheet("QPushButton{padding:1px 10px;border:0;border-radius:6px;color:"+fg+";font-size:14px;font-weight:"+("650" if i==1 else "500")+";}QPushButton:hover,QPushButton:pressed{background:"+hover+";}QPushButton:focus{border:1px solid "+fg+";}")
        self.controls[0].setIcon(cached_icon("/usr/share/icons/hicolor/scalable/apps/vetra.svg",False,inks[0]))
    def active_name(self,name):
        if name!=self.active_label:
            self.active_label=name;button=self.controls[1]
            button.setText(button.fontMetrics().elidedText(name,Qt.TextElideMode.ElideRight,100))
            self.host.brand.adjustSize()
    def adapt(self,width,tray,notch):
        room=max(34,int((width-notch)/2)-14)
        # Keep menus reachable on small/zoomed screens via the system menu.
        used=0
        for button in self.controls:
            used+=max(button.sizeHint().width(),button.minimumWidth())
            button.setVisible(used<=room or button is self.controls[0])
        self.setMaximumWidth(room)
    def show_menu(self,kind,anchor):
        h=self.host
        if h.visibility.obscured():return
        menu=ShellMenu(self,h)
        def app(title,key):menu.addAction(title,lambda:h.quick.launch(["vetra",key]))
        if kind=="system":
            app("Definições do sistema…","settings")
            app("Personalizar o ambiente…","personal")
            menu.addSeparator()
            menu.addAction("Pesquisa do sistema…",lambda:h.toggle(h.spot))
            menu.addAction("Aplicações e ambientes…",lambda:h.toggle(h.launcher))
            hidden=[b for b in self.controls[1:] if b.isHidden()]
            if hidden:
                menu.addSeparator()
                from PyQt6.QtCore import QTimer
                for b in hidden:
                    menu.addAction(b.text()+"…",lambda checked=False,k=b.objectName().removeprefix("systemMenu_"):QTimer.singleShot(0,lambda:self.show_menu(k,anchor)))
            menu.addSeparator()
            menu.addAction("Reiniciar…",lambda:h.launcher.power("reboot"))
            menu.addAction("Desligar…",lambda:h.launcher.power("poweroff"))
        elif kind=="active":
            info=h.windowInfo.get(h.active)
            if info:
                menu.addAction("Minimizar janela ativa",lambda:h.minimizeWindow(info["wid"]))
                menu.addAction("Escolher outra janela…",lambda:h.toggle(h.spot))
            else:
                app("Abrir Ficheiros","files")
                app("Personalizar o ambiente…","personal")
        elif kind=="file":
            app("Nova janela de Ficheiros","files")
            app("Nova nota","notes")
            menu.addSeparator();menu.addAction("Nova pasta no ambiente de trabalho…",lambda:h.desktopKey("folder"))
            menu.addAction("Pesquisar…",lambda:h.toggle(h.spot))
        elif kind=="edit":
            info=h.windowInfo.get(h.active)
            if info and info["key"] in ("notes","writer","files","web","mail","tables"):
                for title,k in (("Cortar","x"),("Copiar","c"),("Colar","v"),("Selecionar tudo","a")):
                    menu.addAction(title,lambda checked=False,k=k,w=info["wid"]:h.applicationKey(w,k))
            else:
                menu.addAction("Selecionar tudo no ambiente de trabalho",lambda:h.desktopKey("all"))
                menu.addAction("Colar no ambiente de trabalho",lambda:h.desktopKey("paste"))
        elif kind=="view":
            from data import modify,prefs
            for title,key in (("Relógio no ambiente de trabalho","clock"),("Monitor do sistema","stats"),("Calendário no ambiente de trabalho","calendar")):
                a=menu.addAction(title);a.setCheckable(True);a.setChecked(bool(prefs().get(key,False)))
                a.triggered.connect(lambda checked,k=key:(modify(**{k:checked}),h.refreshDesktop()))
            menu.addSeparator()
            app("Fundo e aparência…","personal")
        elif kind=="help":
            menu.addAction("Atalhos do ambiente…",lambda:QMessageBox.information(None,"Atalhos do Vetra","Super + Espaço   Pesquisa do sistema\nCtrl + Esc   Visão geral\nAlt + Tab   Alternar janelas\nSuper + 1, 2, 3   Mudar de ambiente\nSuper + ← / →   Organizar janela"))
        elif kind=="go":
            for title,sub in (("Pasta pessoal",""),("Documentos","Documentos"),("Transferências","Transferências"),("Imagens","Imagens")):
                menu.addAction(title,lambda checked=False,path=Path.home()/sub:h.quick.launch(["vetra","files",str(path)]))
        else:
            for n,title in enumerate(("Pessoal","Trabalho","Estúdio")):
                a=menu.addAction(title,lambda checked=False,n=n:h.launcher.switch(n))
                a.setCheckable(True);a.setChecked(n==h.workspace)
            menu.addSeparator();menu.addAction("Visão geral…",lambda:h.toggle(h.launcher))
        menu.exec(anchor.mapToGlobal(QPoint(0,anchor.height()+3)))
        menu.deleteLater()


def folded(s):
    return "".join(c for c in unicodedata.normalize("NFD",s.casefold()) if not unicodedata.combining(c))


class Spotlight(QWidget):
    """Keyboard-first lookup; only fixed argv and real app/window/recent-file targets."""
    def __init__(self,apps,launch,refresh,windows,desktop=None):
        super().__init__(None,Qt.WindowType.Popup|Qt.WindowType.FramelessWindowHint)
        self.apps,self.launch,self.refreshWindows,self.windows=apps,launch,refresh,windows
        self.desktop=desktop;self.recent=[]
        self.setWindowTitle("Vetra · Pesquisa")
        self.setAccessibleName("Pesquisa do sistema")
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground)
        box=QVBoxLayout(self);box.setContentsMargins(14,12,14,12);box.setSpacing(3)
        self.query=QLineEdit();self.query.setClearButtonEnabled(True)
        self.query.addAction(icon("search"),QLineEdit.ActionPosition.LeadingPosition)
        self.query.setAccessibleName("Pesquisar aplicações, ficheiros e janelas")
        self.query.setPlaceholderText("Pesquisar no Vetra")
        self.query.setStyleSheet("QLineEdit{font-size:21px;padding:8px 7px;background:transparent;border:0;}")
        box.addWidget(self.query)
        self.section=QLabel("Aplicações");self.section.setStyleSheet("padding:5px 10px 4px;font-size:11px;font-weight:600;")
        box.addWidget(self.section)
        self.list=QListWidget();self.list.setAccessibleName("Resultados da pesquisa")
        self.list.setIconSize(QSize(25,25))
        self.list.setStyleSheet("QListWidget{background:transparent;border:0;outline:0;}QListWidget::item{border-radius:8px;padding:4px 8px;}")
        box.addWidget(self.list)
        self.query.textChanged.connect(self.filter)
        self.query.returnPressed.connect(self.enter)
        self.query.installEventFilter(self);self.list.itemActivated.connect(lambda *_:self.enter())
    def present(self,screen):
        self.refreshWindows()
        self.recent=[]
        for pair in read_json(STATE/"recent.json",[]):
            if isinstance(pair,(list,tuple)) and len(pair)==2 and isinstance(pair[0],str):
                f=Path(pair[0])
                if f.is_file():self.recent.append((f.name,pair[1],["vetra","open",str(f)]))
        self.screenBox=screen;self.query.clear();self.filter("")
        self.setFixedSize(min(600,max(220,screen.width()-24)),min((66 if not self.list.count() else 104+self.list.count()*34),screen.height()-28))
        shell_shape.single(self,22)
        target=QPoint(screen.x()+(screen.width()-self.width())//2,screen.y()+max(8,(screen.height()-self.height())//3))
        self.move(target);self.show();self.raise_();self.activateWindow();self.query.setFocus()
        glide(self,target+QPoint(0,8),target,145)
    def filter(self,text):
        q=folded(text.strip());self.list.clear()
        if not q:results=[]
        else:
            pool=self.windows()+self.apps+self.recent
            results=sorted((r for r in pool if q in folded(r[0])),key=lambda r:(not folded(r[0]).startswith(q),len(r[0])))[:7]
        self.section.setVisible(bool(q));self.list.setVisible(bool(q));self.section.setText("Resultados")
        if q:results=list(results)+[("Procurar ficheiros: "+text,"search",["vetra","files","--search",text])]
        for name,key,cmd in results:
            item=QListWidgetItem(icon(key,True),name);item.setData(Qt.ItemDataRole.UserRole,cmd);self.list.addItem(item)
        self.list.setCurrentRow(0)
        if self.isVisible() and hasattr(self,"screenBox"):
            self.setFixedHeight(min((66 if not self.list.count() else 104+self.list.count()*34),self.screenBox.height()-28));shell_shape.single(self,22)
    def enter(self):
        item=self.list.currentItem()
        if item:
            argv=item.data(Qt.ItemDataRole.UserRole);self.hide();self.launch(argv)
    def eventFilter(self,obj,e):
        if obj is self.query and e.type()==QEvent.Type.KeyPress:
            if e.key()==Qt.Key.Key_Escape:self.hide();return True
            if e.key() in (Qt.Key.Key_Down,Qt.Key.Key_Up):
                step=1 if e.key()==Qt.Key.Key_Down else -1
                self.list.setCurrentRow((self.list.currentRow()+step)%max(1,self.list.count()));return True
        return super().eventFilter(obj,e)
    def paintEvent(self,e):
        p=QPainter(self);base=QColor(colors()[0])
        if self.desktop is not None:
            shell_shape.single(self,22);shell_shape.clear(p,self,base);paint_material(p,self,self.desktop,base,"centre",22,QRectF(self.rect()),clear=False);p.end();return
        shell_shape.single(self,22);shell_shape.clear(p,self,base)
        p.setRenderHint(QPainter.RenderHint.Antialiasing);p.setPen(Qt.PenStyle.NoPen);p.setBrush(base)
        p.drawRoundedRect(QRectF(self.rect()),22,22);p.end()
