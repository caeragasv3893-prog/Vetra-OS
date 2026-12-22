"""Native search, saved places, keyboard navigation and resource-bounded previews."""
import fcntl
import json
import os
from pathlib import Path
import queue
import stat
import threading
from PyQt6.QtCore import Qt,QDir,QEvent,QObject,QTimer,QSize,QBuffer,QIODevice,pyqtSignal,QItemSelectionModel
from PyQt6.QtGui import QImageReader,QPixmap,QShortcut,QKeySequence
from PyQt6.QtWidgets import (QAbstractItemView,QApplication,QComboBox,QDialog,QDialogButtonBox,
    QFrame,QHBoxLayout,QHeaderView,QInputDialog,QLabel,QLineEdit,QMenu,QMessageBox,
    QPlainTextEdit,QPushButton,QSizePolicy,QTreeWidget,QTreeWidgetItem,QVBoxLayout,QWidget)
from art import icon,document
import data
from explorer_search import TYPES,walk_names

class Shared(QObject):
    changed=pyqtSignal()
shared=Shared()

def local_places(update=None):
    """Merge under a separate lock so simultaneous pins from two windows survive."""
    path=data.STATE/"file-places.json"
    def read():
        value=data.read_json(path,[])
        return [v for v in value if isinstance(v,str) and os.path.isabs(v) and "\x00" not in v][:64] if isinstance(value,list) else []
    if update is None:return list(map(Path,read()))
    fd=os.open(str(path)+".lock",os.O_CREAT|os.O_RDWR|os.O_NOFOLLOW,0o600)
    with os.fdopen(fd,"w") as lock:
        fcntl.flock(lock,fcntl.LOCK_EX)
        entries=read();key=str(update)
        if key in entries:entries.remove(key)
        elif len(entries)<64:entries.append(key)
        else:raise ValueError("Podes guardar até 64 favoritos. Remove um para acrescentar outro.")
        data.write_json(path,entries)
    shared.changed.emit()
    return list(map(Path,entries))

def warning(owner,msg):
    box=QMessageBox(QMessageBox.Icon.Warning,"Ficheiros","",QMessageBox.StandardButton.Ok,owner)
    box.setTextFormat(Qt.TextFormat.PlainText);box.setText(str(msg));box.exec()

class FindDialog(QDialog):
    def __init__(self,features):
        super().__init__(features.page)
        self.features=features;self.base=Path(features.page.path);self.pending=None;self.cancel_event=None
        self.setWindowTitle("Procurar nas subpastas");self.setObjectName("findDescendants")
        self.setAttribute(Qt.WidgetAttribute.WA_DeleteOnClose)
        self.resize(690,460)
        screen=features.page.screen().availableGeometry()
        self.resize(min(self.width(),max(320,screen.width()-55)),min(self.height(),max(280,screen.height()-66)))
        layout=QVBoxLayout(self);layout.setContentsMargins(17,15,17,13);layout.setSpacing(9)
        self.scope=QLabel("Em "+(self.base.name or "/"));self.scope.setTextFormat(Qt.TextFormat.PlainText)
        self.scope.setToolTip(str(self.base));self.scope.setObjectName("section");layout.addWidget(self.scope)
        row=QHBoxLayout();self.query=QLineEdit();self.query.setObjectName("descendantQuery")
        self.query.setAccessibleName("Nome a procurar nas subpastas");self.query.setPlaceholderText("Nome do ficheiro ou da pasta")
        self.query.addAction(icon("search"),QLineEdit.ActionPosition.LeadingPosition);self.query.setClearButtonEnabled(True)
        self.types=QComboBox();self.types.addItems(list(TYPES));self.types.setAccessibleName("Tipo de resultado")
        row.addWidget(self.query,1);row.addWidget(self.types);layout.addLayout(row)
        self.tree=QTreeWidget();self.tree.setObjectName("descendantResults");self.tree.setHeaderLabels(("Nome","Pasta"))
        self.tree.setRootIsDecorated(False);self.tree.setItemsExpandable(False);self.tree.setUniformRowHeights(True)
        self.tree.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        self.tree.setSelectionMode(QAbstractItemView.SelectionMode.SingleSelection)
        self.tree.setToolTip("Espaço: pré-visualizar · Enter: mostrar na pasta")
        self.tree.setAccessibleName("Resultados da pesquisa");self.tree.setTextElideMode(Qt.TextElideMode.ElideMiddle)
        self.tree.header().setSectionResizeMode(0,QHeaderView.ResizeMode.Stretch)
        self.tree.header().setSectionResizeMode(1,QHeaderView.ResizeMode.Stretch);layout.addWidget(self.tree,1)
        self.feedback=QLabel();self.feedback.setObjectName("hint");self.feedback.setWordWrap(True)
        self.feedback.setTextFormat(Qt.TextFormat.PlainText);layout.addWidget(self.feedback)
        row=QHBoxLayout();row.addStretch()
        close=QPushButton("Fechar");close.clicked.connect(self.reject);row.addWidget(close)
        self.reveal=QPushButton("Mostrar na pasta");self.reveal.setEnabled(False);row.addWidget(self.reveal)
        self.reveal.clicked.connect(self.reveal_current)
        layout.addLayout(row)
        for b in (close,self.reveal):b.setAutoDefault(False);b.setDefault(False)
        self.tree.itemDoubleClicked.connect(lambda *_:self.reveal_current())
        self.tree.itemSelectionChanged.connect(lambda:self.reveal.setEnabled(bool(self.tree.selectedItems())))
        self.query.returnPressed.connect(self.choose_first)
        self.query.installEventFilter(self);self.tree.installEventFilter(self)
        self.delay=QTimer(self);self.delay.setSingleShot(True);self.delay.setInterval(180);self.delay.timeout.connect(self.begin)
        self.pump=QTimer(self);self.pump.setInterval(40);self.pump.timeout.connect(self.drain)
        self.query.textChanged.connect(self.schedule);self.types.currentIndexChanged.connect(self.schedule)
        self.finished.connect(self.stop);self.destroyed.connect(lambda *_:self.signal_cancel())
        self.query.setText(features.page.search.text())
        self.schedule();self.query.selectAll();self.query.setFocus()
    def eventFilter(self,obj,ev):
        if ev.type()==QEvent.Type.KeyPress:
            if obj is self.query and ev.key()==Qt.Key.Key_Down:
                self.choose_first();return True
            if obj is self.tree and ev.key()==Qt.Key.Key_Space:
                item=self.tree.currentItem()
                if item:quick_preview(self,Path(item.data(0,Qt.ItemDataRole.UserRole)))
                self.tree.setFocus();return True
            if obj is self.tree and ev.key() in (Qt.Key.Key_Return,Qt.Key.Key_Enter):
                self.reveal_current();return True
        return super().eventFilter(obj,ev)
    def choose_first(self):
        if self.tree.topLevelItemCount():
            self.tree.setCurrentItem(self.tree.topLevelItem(0));self.tree.setFocus()
    def reveal_current(self):
        item=self.tree.currentItem()
        if item:
            target=Path(item.data(0,Qt.ItemDataRole.UserRole))
            if not os.path.lexists(target):
                self.feedback.setText("O item já não está nesta pasta. Atualiza a pesquisa.");return
            self.features.reveal(target);self.accept()
    def signal_cancel(self):
        if self.cancel_event:self.cancel_event.set()
    def stop(self,*_):
        self.signal_cancel();self.delay.stop();self.pump.stop();self.pending=None
    def schedule(self,*_):
        self.stop();self.tree.clear();self.reveal.setEnabled(False)
        if self.query.text().strip() or self.types.currentText()!="Todos":
            self.feedback.setText("A procurar…");self.delay.start()
        else:self.feedback.setText("Escreve um nome ou escolhe um tipo. A pesquisa inclui as subpastas, sem ler o conteúdo dos ficheiros.")
    def begin(self):
        signal=self.cancel_event=threading.Event()
        box=self.pending=queue.SimpleQueue()
        base=self.base;query=self.query.text().strip();kind=self.types.currentText()
        hidden=self.features.hidden()
        def worker():
            try:walk_names(base,query,kind,hidden,signal,lambda k,v:box.put((k,v)))
            except OSError as err:box.put(("error",str(err)))
        threading.Thread(target=worker,daemon=True,name="Vetra file search").start();self.pump.start()
    def drain(self):
        if self.pending is None:return
        while True:
            try:kind,payload=self.pending.get_nowait()
            except queue.Empty:return
            if kind=="rows":
                for name,folder,isdir,linked in payload:
                    target=Path(folder)/name
                    relative=os.path.relpath(folder,self.base)
                    item=QTreeWidgetItem([name,"Nesta pasta" if relative=="." else relative])
                    item.setData(0,Qt.ItemDataRole.UserRole,str(target));item.setToolTip(0,str(target));item.setToolTip(1,folder)
                    suffix=target.suffix.casefold()
                    pict="folder" if isdir else ("next" if linked else ("photos" if suffix in TYPES["Imagens"] else "media" if suffix in TYPES["Áudio e vídeo"] else "archive" if suffix in TYPES["Arquivos"] else "pdf" if suffix==".pdf" else "notes"))
                    item.setIcon(0,icon(pict) if isdir or linked else document(pict));self.tree.addTopLevelItem(item)
            else:
                if kind=="done":
                    n,skipped,why=payload
                    parts=[("1 resultado" if n==1 else f"{n} resultados") if n else "Nenhum resultado."]
                    if why:parts.append(why)
                    if skipped:parts.append("Algumas pastas não foram pesquisadas.")
                    self.feedback.setText(" · ".join(parts))
                else:self.feedback.setText("Não foi possível procurar: "+payload)
                self.pump.stop();return

class ExplorerFeatures(QObject):
    def __init__(self,page):
        super().__init__(page);self.page=page;self.dialog=None;self.selection={};self.revision=0;self.rail=None
        self._buttons=[];self.pending=None;self.attempt=0
        self.retry=QTimer(self);self.retry.setInterval(75);self.retry.timeout.connect(self.try_reveal)
        # Leave text editing's undo alone: these actions belong to file rows.
        if hasattr(page,"can_undo"):
            for view in page.views:
                for key,cmd in (("Ctrl+Z","undo"),("Ctrl+Shift+D","duplicate")):
                    hot=QShortcut(QKeySequence(key),view,activated=lambda cmd=cmd:page.perform(cmd))
                    hot.setContext(Qt.ShortcutContext.WidgetWithChildrenShortcut)
        self.scopeAction=page.search.addAction(icon("next"),QLineEdit.ActionPosition.TrailingPosition)
        self.scopeAction.setText("Procurar nas subpastas");self.scopeAction.setToolTip("Procurar nas subpastas · Ctrl+Shift+F")
        self.scopeAction.triggered.connect(self.find)
        row=getattr(page,"commands",None)
        self.more=QPushButton("•••");self.more.setFixedSize(32,30)
        self.more.setAccessibleName("Mais opções do explorador")
        self.more.setToolTip("Mais opções: favoritos, pesquisa e ficheiros ocultos")
        self.moreMenu=QMenu(self.more);self.moreMenu.aboutToShow.connect(lambda:self.populate(self.moreMenu))
        self.more.setMenu(self.moreMenu);self.more.setObjectName("fileSmall")
        self.more.setStyleSheet("QPushButton {padding:0;text-align:center;} QPushButton::menu-indicator {image:none;width:0;height:0;}")
        if row is not None:row.addWidget(self.more)
        else:page.heading.addWidget(self.more)
        self.rail=getattr(page,"favoriteSlot",None)
        page.installEventFilter(self)
        self.refresh=QTimer(self);self.refresh.setSingleShot(True);self.refresh.timeout.connect(self.update_rail)
        shared.changed.connect(self.update_rail)
    def eventFilter(self,obj,e):
        if e.type() in (QEvent.Type.Show,QEvent.Type.Resize,QEvent.Type.WindowActivate):
            self.refresh.start(0)
        return super().eventFilter(obj,e)
    def bookmarks(self):return local_places()
    def hidden(self):return bool(self.page.fs.filter() & QDir.Filter.Hidden)
    def toggle_hidden(self):
        flags=self.page.fs.filter() ^ QDir.Filter.Hidden
        self.page.fs.setFilter(flags);self.page.count()
    def toggle_favorite(self,target=None):
        target=Path(target) if target is not None else self.page.path
        if target is None:return
        try:local_places(target)
        except (ValueError,OSError) as exc:warning(self.page,exc)
    def find(self):
        if self.dialog is None:
            self.dialog=FindDialog(self)
            self.dialog.destroyed.connect(lambda *_:setattr(self,"dialog",None))
        self.dialog.show();self.dialog.raise_();self.dialog.activateWindow();self.dialog.query.setFocus()
    def update_rail(self):
        if self.rail is None:return
        narrow=self.page.width()<825
        key=(tuple(self.bookmarks()),narrow)
        if getattr(self,"_railKey",None)==key:return
        self._railKey=key
        while self.rail.count():
            i=self.rail.takeAt(0);w=i.widget()
            if w:w.hide();w.deleteLater()
        if narrow or not key[0]:return
        heading=QLabel("Favoritos");heading.setObjectName("section");self.rail.addWidget(heading)
        for path in key[0][:3]:
            b=QPushButton(getattr(self.page,"railGlyph",icon)("folder"),"");b.setAccessibleName(path.name or str(path));b.setToolTip(str(path));b.setObjectName("place")
            b.setSizePolicy(QSizePolicy.Policy.Ignored,QSizePolicy.Policy.Fixed);b.setFixedHeight(29)
            b.setText("  "+b.fontMetrics().elidedText(path.name or str(path),Qt.TextElideMode.ElideMiddle,115))
            b.clicked.connect(lambda _,p=path:self.visit(p));self.rail.addWidget(b)
    def visit(self,p):
        if p.is_dir():self.page.go(p)
        elif QMessageBox.question(self.page,"Favorito indisponível","A pasta já não está neste local. Remover dos favoritos?")==QMessageBox.StandardButton.Yes:self.toggle_favorite(p)
    def places_menu(self,parent):
        menu=QMenu(parent);self.populate(menu);return menu
    def populate(self,menu):
        menu.clear();pg=self.page
        if hasattr(pg,"toggleBars"):
            menu.addAction("Nova pasta…",pg.mkdir)
            if hasattr(pg,"tagsAnchor") and not pg.tagsAnchor.isVisible():
                tag=menu.addAction("Atribuir etiqueta…",pg.assignTags);tag.setEnabled(bool(pg.selected()))
            menu.addAction("Barra lateral: expandir ou recolher",pg.toggleRail)
            menu.addAction("Barra de caminho e estado   Ctrl+Shift+P",pg.toggleBars)
            menu.addSeparator()
        menu.addAction("Procurar nas subpastas…   Ctrl+Shift+F",self.find)
        marked=pg.path in self.bookmarks();menu.addAction("Remover dos favoritos   Ctrl+D" if marked else "Adicionar aos favoritos   Ctrl+D",lambda:self.toggle_favorite())
        fav=menu.addMenu("Favoritos")
        for p in self.bookmarks():
            item=fav.addAction(icon("folder"),str(p).replace(str(Path.home())+"/","",1) if p.is_relative_to(Path.home()) else str(p))
            item.setToolTip(str(p));item.triggered.connect(lambda _,p=p:self.visit(p))
        fav.setEnabled(not fav.isEmpty())
        opt=menu.addAction("Mostrar ficheiros ocultos   Ctrl+H");opt.setCheckable(True);opt.setChecked(self.hidden())
        opt.triggered.connect(lambda *_:self.toggle_hidden())
        if hasattr(pg,"can_undo"):
            menu.addSeparator();a=menu.addAction("Duplicar seleção   Ctrl+Shift+D",lambda:pg.perform("duplicate"));a.setEnabled(bool(pg.selected()))
            a=menu.addAction(pg.undo_label()+"   Ctrl+Z",lambda:pg.perform("undo"));a.setEnabled(pg.can_undo())
    def remember_selection(self):
        p=self.page
        self.revision+=1;self.retry.stop();self.pending=None
        if p.path:
            paths=tuple(p.selected())
            if paths:self.selection[p.path]=paths[:96]
            else:self.selection.pop(p.path,None)
            if len(self.selection)>100:del self.selection[next(iter(self.selection))]
    def after_go(self):
        self.update_rail()
        paths=self.selection.get(self.page.path,())
        if paths:self.queue_reveal(paths,False)
    def reveal(self,path):
        p=self.page
        if path.name.startswith(".") and not self.hidden():self.toggle_hidden()
        p.go(path.parent);self.queue_reveal((path,),True)
    def queue_reveal(self,paths,focus):
        self.pending=(tuple(paths),focus);self.attempt=0;self.try_reveal()
    def try_reveal(self):
        if not self.pending:return
        paths,focus=self.pending;p=self.page;view=p.stack.currentWidget();indexes=[]
        for path in paths:
            src=p.fs.index(str(path));idx=p.filter.mapFromSource(src)
            if idx.isValid() and idx.parent()==view.rootIndex():indexes.append(idx)
        if not indexes and self.attempt<20:
            self.attempt+=1;self.retry.start();return
        self.retry.stop();self.pending=None
        if indexes:
            sel=view.selectionModel();sel.clearSelection()
            view.setCurrentIndex(indexes[0])
            for i in indexes:sel.select(i,QItemSelectionModel.SelectionFlag.Select|QItemSelectionModel.SelectionFlag.Rows)
            view.scrollTo(indexes[0])
            if focus:view.setFocus()
    def new_child_tab(self):
        paths=self.page.selected()
        import __main__
        __main__.new_tab(paths[0] if len(paths)==1 and paths[0].is_dir() else self.page.path)

def quick_preview(page,path):
    """Only decode a bounded regular local file, on explicit Space. Never follow links."""
    path=Path(path);dialog=QDialog(page);dialog.setWindowTitle(path.name)
    dialog.setObjectName("quickPreview")
    col=QVBoxLayout(dialog);col.setContentsMargins(16,12,16,12)
    text=QLabel();text.setTextFormat(Qt.TextFormat.PlainText);text.setWordWrap(True);col.addWidget(text)
    fd=None
    try:
        # lstat rejects special entries before open; O_NOFOLLOW + fstat protects
        # against the selected name changing to a pipe or symlink in the interim.
        info=path.lstat()
        if stat.S_ISLNK(info.st_mode):text.setText("Ligação simbólica · o destino não foi aberto.")
        elif stat.S_ISDIR(info.st_mode):text.setText("Pasta · "+path.name)
        elif not stat.S_ISREG(info.st_mode):text.setText("A pré-visualização deste tipo de item não está disponível.")
        else:
            fd=os.open(path,os.O_RDONLY|os.O_NONBLOCK|os.O_NOFOLLOW)
            with os.fdopen(fd,"rb") as stream:
                fd=None;info=os.fstat(stream.fileno())
                if not stat.S_ISREG(info.st_mode):raise OSError("O item deixou de ser um ficheiro normal.")
                ext=path.suffix.casefold()
                if ext in {".png",".jpg",".jpeg",".webp",".bmp",".gif"} and info.st_size<=8*1024*1024:
                    buf=QBuffer();buf.setData(stream.read(8*1024*1024+1));buf.open(QIODevice.OpenModeFlag.ReadOnly)
                    reader=QImageReader(buf);reader.setAutoTransform(True);dims=reader.size()
                    if dims.isValid() and dims.width()*dims.height()<=20_000_000 and max(dims.width(),dims.height())<=20000:
                        size=dims.scaled(QSize(min(600,max(160,page.width()-80)),min(400,max(120,page.height()-100))),Qt.AspectRatioMode.KeepAspectRatio)
                        reader.setScaledSize(size);image=reader.read()
                        if image.isNull():text.setText("Não foi possível ler esta imagem.")
                        else:text.setPixmap(QPixmap.fromImage(image))
                    else:text.setText("O tamanho da imagem não permite uma pré-visualização segura.")
                elif ext in {".txt",".md",".csv",".tsv",".py",".json",".log",".xml",".toml",".yaml",".yml",".ini"}:
                    raw=stream.read(24*1024+1);sample=raw[:24*1024].decode("utf-8-sig",errors="replace")
                    if "\0" in sample:text.setText("Este ficheiro não é texto simples.")
                    else:
                        text.setText("Primeiros 24 KiB" if len(raw)>24*1024 else path.name)
                        out=QPlainTextEdit();out.setReadOnly(True);out.setPlainText(sample);out.setMinimumSize(255,132)
                        out.setAccessibleName("Pré-visualização de texto");col.addWidget(out)
                        dialog.resize(min(610,max(300,page.width()-60)),min(410,max(230,page.height()-60)))
                else:text.setText(f"{path.name} · {info.st_size:,} bytes")
    except OSError as exc:text.setText("Não foi possível pré-visualizar este item: "+str(exc))
    finally:
        if fd is not None:os.close(fd)
    box=QDialogButtonBox(QDialogButtonBox.StandardButton.Close)
    box.button(QDialogButtonBox.StandardButton.Close).setText("Fechar");box.rejected.connect(dialog.reject);col.addWidget(box)
    dialog.exec()
