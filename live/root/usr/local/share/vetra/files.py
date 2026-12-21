"""Ficheiros — native Qt file browser with per-tab history."""
import sys
import subprocess
from pathlib import Path
from PyQt6.QtCore import Qt, QUrl, QSize, QDir, QSortFilterProxyModel
from PyQt6.QtGui import (QIcon, QFileSystemModel, QDesktopServices, QKeySequence,
                         QShortcut)
from PyQt6.QtWidgets import (QApplication,QMainWindow,QWidget,QHBoxLayout,QVBoxLayout,
    QLabel,QLineEdit,QPushButton,QListView,QTreeView,QStackedWidget,QTabWidget,
    QInputDialog,QMessageBox,QFrame,QFileIconProvider)

app=QApplication(sys.argv)
app.setDesktopFileName("org.vetra.files")
app.setApplicationName("vetra-files")
app.setStyle("Fusion")
from art import icon as glyph,document,place_icon
from window import Window, STYLE
HOME=Path.home()
folder=glyph("files")
app.setWindowIcon(folder)
import theme
import data
from PyQt6.QtWidgets import QMenu,QDialog,QDialogButtonBox
from PyQt6.QtGui import QPixmap
from PyQt6.QtCore import QMimeData

theme.apply(app,STYLE+"""
QWidget { font: 10pt "Noto Sans"; color: #242831; background: #f7f8fa; }
QTabWidget::pane { border:0; }
QTabBar::tab { background:transparent; padding: 9px 14px; min-width:118px; max-width:192px; }
QTabBar::close-button { image:url(/usr/local/share/vetra/close.svg); width:14px; height:14px; }
QTabBar::close-button:hover { background:#e2e8f4; border-radius:4px; }
QTabBar::tab:selected { background:#e9ebef; border-top-left-radius:9px; border-top-right-radius:9px; }
QPushButton { text-align:left; border:none; padding:7px; border-radius:8px; }
QPushButton[here="true"] { background:#e4e9f2; color:#3562d3; font-weight:600; }
QPushButton:hover { background:#e5e9f2; }
QLineEdit { background:white; border:1px solid #e3e5e9; padding:7px 11px; border-radius:8px; }
QLineEdit:focus { border:1px solid #5981e1; }
QListView,QTreeView { border:0; border-radius:17px; background:#fff; outline:0; padding:14px; }
QListView::item, QTreeView::item { border:1px solid transparent; padding:3px; border-radius:7px; }
QListView::item:selected, QTreeView::item:selected { background:#e0e9fb; border-color:#afc5ef; color:#152b51; }
QListView::item:hover, QTreeView::item:hover { background:#edf2fc; }
QLabel { padding:5px; color:#536073; }
""")
def tool(icon,text,tip,handler):
    b=QPushButton(glyph(icon),text)
    b.setIconSize(QSize(18,18))
    b.setToolTip(tip)
    b.clicked.connect(lambda:handler())
    return b

class Icons(QFileIconProvider):
    def icon(self,info):
        if info==QFileIconProvider.IconType.Folder or (hasattr(info,"isDir") and info.isDir()):
            return folder
        ext=info.suffix().lower() if hasattr(info,"suffix") else ""
        kind="pdf" if ext=="pdf" else "photos" if ext in ("jpg","png","jpeg") else "media" if ext in ("mp4","mp3","wav") else "notes"
        return document({"docx":"writer","xlsx":"tables","pptx":"slides","zip":"archive"}.get(ext,kind))

class FolderSearch(QSortFilterProxyModel):
    def data(self,index,role=Qt.ItemDataRole.DisplayRole):
        if role==Qt.ItemDataRole.DecorationRole and index.column()==0 and index.isValid():
            source=self.mapToSource(index)
            if self.sourceModel().isDir(source):
                file=Path(self.sourceModel().filePath(source))
                symbols={"Ambiente de Trabalho":"display","Documentos":"writer","Modelos":"copy","Música":"media",
                         "Imagens":"photos","Transferências":"download","Vídeos":"play","Público":"user"}
                if file.parent==HOME: return place_icon(symbols.get(file.name))
                return folder
        return super().data(index,role)

    def filterAcceptsRow(self,row,parent):
        # Only filter direct children. Ancestors are needed to map the root.
        if self.sourceModel().filePath(parent)!=getattr(self,"directory",None):
            return True
        return super().filterAcceptsRow(row,parent)

from PyQt6.QtWidgets import QStyledItemDelegate

class GridLabels(QStyledItemDelegate):
    def sizeHint(self,option,index):
        size=super().sizeHint(option,index)
        size.setWidth(self.parent().gridSize().width()-4)
        return size

class Page(QWidget):
    def __init__(self,path):
        super().__init__()
        self.path=None
        self.history=[]
        self.cursor=-1
        self.fs=QFileSystemModel(self)
        self.icons=Icons()
        self.fs.setIconProvider(self.icons)
        self.fs.setFilter(QDir.Filter.AllEntries|QDir.Filter.NoDotAndDotDot)
        self.filter=FolderSearch(self)
        self.filter.setSourceModel(self.fs)
        self.filter.setFilterCaseSensitivity(Qt.CaseSensitivity.CaseInsensitive)
        self.filter.setFilterKeyColumn(0)
        self.filter.setRecursiveFilteringEnabled(False)
        layout=QVBoxLayout(self)
        layout.setContentsMargins(12,6,12,2)
        layout.setSpacing(6)
        top=QHBoxLayout()
        self.prev=tool("go-previous","","Anterior",lambda:self.step(-1))
        self.next=tool("go-next","","Seguinte",lambda:self.step(1))
        top.addWidget(self.prev)
        top.addWidget(self.next)
        top.addWidget(tool("go-up","","Subir",lambda:self.go(self.path.parent)))
        self.address=QLineEdit()
        self.address.addAction(folder,QLineEdit.ActionPosition.LeadingPosition)
        self.address.returnPressed.connect(lambda:self.go(Path(self.address.text()).expanduser()))
        top.addWidget(self.address,3)
        self.search=QLineEdit()
        self.search.addAction(glyph("search"),QLineEdit.ActionPosition.LeadingPosition)
        self.search.setClearButtonEnabled(True)
        self.search.setPlaceholderText("Pesquisar nesta pasta")
        self.search.textChanged.connect(self.search_files)
        self.search.setMinimumWidth(202)
        top.addWidget(self.search,1)
        layout.addLayout(top)
        controls=QHBoxLayout()
        controls.addWidget(tool("folder-new","Nova pasta","Criar pasta",self.mkdir))
        controls.addWidget(tool("list-add","Nova nota","Criar nota nesta pasta",lambda:subprocess.Popen(["vetra","notes",str(self.path)])))
        for glyph_name,action,tip in [("cut","cut","Cortar"),("copy","copy","Copiar"),("paste","paste","Colar"),("notes","rename","Mudar nome"),("trash","trash","Mover para a Reciclagem")]:
            controls.addWidget(tool(glyph_name,"",tip,lambda a=action:self.perform(a)))
        controls.addStretch()
        from PyQt6.QtWidgets import QButtonGroup
        self.mode=QButtonGroup(self)
        for n,(ico,text) in enumerate([("view-list-icons","Ícones"),("view-list-details","Detalhes")]):
            b=tool(ico," "+text,"Mostrar "+text.lower(),lambda i=n:self.stack.setCurrentIndex(i))
            b.setCheckable(True)
            b.setObjectName("view")
            self.mode.addButton(b,n)
            b.setChecked(n==0)
            controls.addWidget(b)
        layout.addLayout(controls)
        line=QFrame()
        line.setFixedHeight(1)
        line.setStyleSheet("background:rgba(138,144,157,48);")
        layout.addWidget(line)
        layout.addSpacing(6)
        main=QHBoxLayout()
        side=QVBoxLayout()
        side.setSpacing(3)
        compact=QApplication.primaryScreen().geometry().height()<740
        caption=QLabel("Locais")
        caption.setObjectName("section")
        side.addWidget(caption)
        self.places={}
        for title,ico,p in [("Início","user-home",HOME),("Ambiente","display",data.DESK),("Documentos","folder-documents",HOME/"Documentos"),
                           ("Transferências","folder-downloads",HOME/"Transferências"),
                           ("Imagens","folder-pictures",HOME/"Imagens"),("Música","folder-music",HOME/"Música"),
                           ("Vídeos","folder-videos",HOME/"Vídeos"),("Computador","computer",Path("/"))]:
            if p.parent==HOME:
                p.mkdir(exist_ok=True)
            self.places[p]=tool(ico,"  "+title,str(p),lambda d=p:self.go(d))
            self.places[p].setObjectName("place")
            self.places[p].setMinimumWidth(179)
            if compact: self.places[p].setStyleSheet("padding:4px 10px;")
            self.places[p].setIconSize(QSize(18,18))
            side.addWidget(self.places[p])
        side.addWidget(tool("trash","  Reciclagem","Reciclagem",lambda:subprocess.Popen(["vetra","trash"])))
        side.addStretch()
        main.addLayout(side)
        self.stack=QStackedWidget()
        grid=QListView()
        grid.setViewMode(QListView.ViewMode.IconMode)
        grid.setResizeMode(QListView.ResizeMode.Adjust)
        grid.setMovement(QListView.Movement.Static)
        grid.setIconSize(QSize(72,72))
        grid.setGridSize(QSize(178,133))
        grid.setWordWrap(False)
        details=QTreeView()
        details.setRootIsDecorated(False)
        details.setItemsExpandable(False)
        details.setSortingEnabled(True)
        self.views=[grid,details]
        grid.setItemDelegate(GridLabels(grid))
        grid.setTextElideMode(Qt.TextElideMode.ElideMiddle)
        for view in self.views:
            view.setModel(self.filter)
            view.setSelectionMode(QListView.SelectionMode.ExtendedSelection)
            view.setContextMenuPolicy(Qt.ContextMenuPolicy.CustomContextMenu)
            view.customContextMenuRequested.connect(lambda pt,v=view:self.context(v,pt))
            view.setDragEnabled(True)
            view.setDefaultDropAction(Qt.DropAction.CopyAction)
            for key,action in [("Ctrl+C","copy"),("Ctrl+X","cut"),("Ctrl+V","paste"),("F2","rename"),("Delete","trash"),("Space","preview")]:
                hot=QShortcut(QKeySequence(key),view,activated=lambda a=action:self.perform(a))
                hot.setContext(Qt.ShortcutContext.WidgetWithChildrenShortcut)
            view.doubleClicked.connect(self.open_item)
            self.stack.addWidget(view)
        details.setColumnWidth(0,300)
        details.sortByColumn(0,Qt.SortOrder.AscendingOrder)
        main.addWidget(self.stack,1)
        layout.addLayout(main,1)
        self.status=QLabel()
        self.status.setContentsMargins(2,0,0,0)
        layout.addWidget(self.status)
        self.fs.directoryLoaded.connect(lambda _:self.count())
        self.go(path)

    def selected(self):
        rows=self.stack.currentWidget().selectionModel().selectedIndexes()
        return [Path(self.fs.filePath(self.filter.mapToSource(i))) for i in rows if i.column()==0]

    def context(self,view,at):
        idx=view.indexAt(at)
        if idx.isValid() and not view.selectionModel().isSelected(idx): view.setCurrentIndex(idx)
        paths=self.selected()
        menu=QMenu(self)
        if paths:
            actions=[("Abrir","open"),("Pré-visualizar","preview"),("Cortar","cut"),("Copiar","copy"),
                     ("Mudar nome","rename"),("Comprimir em ZIP","zip"),("Versões anteriores","history"),("Mover para a Reciclagem","trash")]
            if paths[0].suffix.lower()==".zip": actions.insert(6,("Extrair aqui","extract"))
        else: actions=[("Nova pasta","new")]
        for title,action in actions+[("Colar","paste")]:
            menu.addAction(title,lambda checked=False,a=action:self.perform(a))
        menu.exec(view.viewport().mapToGlobal(at))
        menu.deleteLater()

    def perform(self,action):
        data.safely(self,lambda:self.apply_operation(action))

    def apply_operation(self,action):
        paths=self.selected()
        if action=="paste": data.paste(self.path)
        elif action=="new": self.mkdir()
        elif not paths: return
        elif action=="open":
            if paths[0].is_dir(): self.go(paths[0])
            else: subprocess.Popen(["vetra","open",str(paths[0])])
        elif action in ("cut","copy"): data.clipboard(paths,action=="cut")
        elif action=="trash": data.recycle(paths)
        elif action=="rename": data.prompt(self,self.path,"rename",paths[0])
        elif action=="zip": data.pack(paths)
        elif action=="extract": self.go(data.unpack(paths[0]))
        elif action=="history": subprocess.Popen(["vetra","history",str(paths[0])])
        elif action=="preview":
            path=paths[0]
            dialog=QDialog(self)
            dialog.setWindowTitle(path.name)
            layout=QVBoxLayout(dialog)
            content=QLabel()
            content.setTextFormat(Qt.TextFormat.PlainText)
            pix=QPixmap(str(path)) if path.suffix.lower() in (".png",".jpg",".jpeg",".bmp") else QPixmap()
            if not pix.isNull():
                content.setPixmap(pix.scaled(640,420,Qt.AspectRatioMode.KeepAspectRatio,Qt.TransformationMode.SmoothTransformation))
            elif path.is_file() and path.suffix.lower() in (".txt",".md",".csv",".py",".json",".log"):
                with path.open(errors="replace") as stream: content.setText(stream.read(950))
                content.setWordWrap(True)
                content.setMaximumSize(600,405)
            else:
                content.setText(path.name+"  ·  "+("{:,} bytes".format(path.stat().st_size) if not path.is_dir() else "Pasta"))
            layout.addWidget(content)
            layout.addWidget(tool("close","Fechar","Esc",dialog.close))
            dialog.exec()

    def open_item(self,idx):
        path=Path(self.fs.filePath(self.filter.mapToSource(idx.siblingAtColumn(0))))
        if path.is_dir():
            self.go(path)
        else:
            subprocess.Popen(["vetra","open",str(path)])

    def count(self):
        n=self.filter.rowCount(self.views[0].rootIndex())
        self.status.setText(f"{n} itens" if n!=1 else "1 item")

    def search_files(self,query):
        # Keep ancestor directories visible while filtering the active folder.
        self.filter.setFilterFixedString(query)
        self.count()

    def go(self,path,record=True):
        if not path.is_dir():
            QMessageBox.warning(self,"Ficheiros","Não foi possível abrir esta pasta.")
            return
        self.path=path.resolve()
        for directory,b in self.places.items():
            b.setProperty("here",directory==self.path)
            b.style().unpolish(b)
            b.style().polish(b)
        if record:
            self.history=self.history[:self.cursor+1]+[self.path]
            self.cursor+=1
        self.prev.setEnabled(self.cursor>0)
        self.next.setEnabled(self.cursor+1<len(self.history))
        self.address.setText("~"+str(self.path)[len(str(HOME)):] if self.path.is_relative_to(HOME) else str(self.path))
        self.filter.directory=str(self.path)
        self.search.clear()
        index=self.filter.mapFromSource(self.fs.setRootPath(str(self.path)))
        for view in self.views:
            view.setRootIndex(index)
        self.count()
        if tabs.indexOf(self)>=0:
            strip.setTabText(tabs.indexOf(self),self.title())

    def title(self):
        return "Início" if self.path==HOME else self.path.name or "Computador"

    def step(self,delta):
        if 0<=self.cursor+delta<len(self.history):
            self.cursor+=delta
            self.go(self.history[self.cursor],False)

    def mkdir(self):
        name,ok=QInputDialog.getText(self,"Nova pasta","Nome")
        if ok and name and name not in (".","..") and "/" not in name:
            try:
                (self.path/name).mkdir()
            except OSError as err:
                QMessageBox.warning(self,"Ficheiros",str(err))

win=Window("Ficheiros","files",1024,660)
win.setWindowTitle("Ficheiros")
from PyQt6.QtWidgets import QTabBar
tabs=QStackedWidget()
strip=QTabBar()
strip.setExpanding(False)
strip.setUsesScrollButtons(True)
strip.setElideMode(Qt.TextElideMode.ElideRight)
strip.setDrawBase(False)
strip.currentChanged.connect(tabs.setCurrentIndex)
header=win.caption.layout()
header.itemAt(0).widget().hide()
win.caption.title.hide()
header.insertWidget(0,strip)
win.content(tabs)
def new_tab(path=HOME):
    p=Page(path)
    index=tabs.addWidget(p)
    strip.addTab(folder,p.title())
    strip.setCurrentIndex(index)
    from PyQt6.QtWidgets import QTabBar
    close=QPushButton(glyph("close"),"")
    close.setFixedSize(23,23)
    close.setIconSize(QSize(14,14))
    close.setStyleSheet("padding:0")
    close.clicked.connect(lambda:close_tab(tabs.indexOf(p)))
    strip.setTabButton(index,QTabBar.ButtonPosition.RightSide,close)
def close_tab(i):
    if tabs.count()==1:
        win.close()
    else:
        page=tabs.widget(i)
        tabs.removeWidget(page)
        strip.removeTab(i)
        tabs.setCurrentIndex(strip.currentIndex())
        page.deleteLater()
header.insertWidget(1,tool("list-add","","Novo separador   Ctrl+T",new_tab))
initial=Path(sys.argv[1]) if len(sys.argv)>1 and sys.argv[1]!="--search" else HOME
new_tab(initial if initial.is_dir() else HOME)
for key,fn in [("Ctrl+T",new_tab),("Ctrl+W",lambda:close_tab(tabs.currentIndex())),
               ("Ctrl+Tab",lambda:strip.setCurrentIndex((strip.currentIndex()+1)%strip.count())),
               ("Ctrl+L",lambda:tabs.currentWidget().address.setFocus()),
               ("Ctrl+F",lambda:tabs.currentWidget().search.setFocus()),
               ("Alt+Left",lambda:tabs.currentWidget().step(-1)),
               ("Alt+Right",lambda:tabs.currentWidget().step(1))]:
    QShortcut(QKeySequence(key),win,activated=fn)
s=app.primaryScreen().availableGeometry()
win.resize(min(1024,s.width()-50),min(660,s.height()-48))
win.show()
if len(sys.argv)>1 and sys.argv[1]=="--search":
    tabs.currentWidget().search.setText(sys.argv[2] if len(sys.argv)>2 else "")
    tabs.currentWidget().search.setFocus()
sys.exit(app.exec())
