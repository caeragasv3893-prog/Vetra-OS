from PyQt6.QtCore import QTimer
from PyQt6.QtWidgets import QSizePolicy,QButtonGroup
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
QWidget { font: 10pt "Noto Sans"; color: #242831; }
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
        layout.setContentsMargins(10,4,5,4)
        layout.setSpacing(0)
        main=QHBoxLayout()
        main.setSpacing(16)
        side=QVBoxLayout()
        side.setSpacing(3)
        compact=QApplication.primaryScreen().geometry().height()<740
        def section(title):
            caption=QLabel(title)
            caption.setObjectName("section")
            side.addWidget(caption)
        section("Biblioteca")
        self.places={}
        for title,ico,p in [("Início","user-home",HOME),("Ambiente","display",data.DESK),("Documentos","folder-documents",HOME/"Documentos"),
                           ("Transferências","folder-downloads",HOME/"Transferências"),
                           ("Imagens","folder-pictures",HOME/"Imagens"),("Música","folder-music",HOME/"Música"),
                           ("Vídeos","folder-videos",HOME/"Vídeos"),("Computador","computer",Path("/"))]:
            if p.parent==HOME:
                p.mkdir(exist_ok=True)
            if p==Path("/"):
                side.addSpacing(4 if compact else 15)
                section("Sistema")
            b=tool(ico,"  "+title,str(p),lambda d=p:self.go(d))
            b.setObjectName("place")
            b.setFixedWidth(186)
            if compact: b.setStyleSheet("padding:4px 10px;")
            b.setIconSize(QSize(18,18))
            side.addWidget(b)
            self.places[p]=b
        trash=tool("trash","  Reciclagem","Reciclagem",lambda:subprocess.Popen(["vetra","trash"]))
        trash.setObjectName("place")
        side.addWidget(trash)
        side.addStretch()
        if not compact:
            from PyQt6.QtWidgets import QProgressBar
            self.capacity=QProgressBar()
            self.capacity.setRange(0,1000)
            self.capacity.setFixedSize(176,5)
            self.capacity.setTextVisible(False)
            self.space=QLabel()
            self.space.setObjectName("hint")
            side.addWidget(self.space)
            side.addWidget(self.capacity,0,Qt.AlignmentFlag.AlignHCenter)
            side.addSpacing(18)
            self.storage()
        main.addLayout(side)
        sheet=QFrame()
        sheet.setObjectName("browser")
        main.addWidget(sheet,1)
        body=QVBoxLayout(sheet)
        body.setContentsMargins(16,12,16,8)
        body.setSpacing(8)
        heading=QHBoxLayout()
        self.pageTitle=QLabel()
        self.pageTitle.setObjectName("pageTitle")
        self.pageTitle.setTextFormat(Qt.TextFormat.PlainText)
        self.pageTitle.setMinimumWidth(55)
        self.pageTitle.setSizePolicy(QSizePolicy.Policy.Ignored,QSizePolicy.Policy.Preferred)
        heading.addWidget(self.pageTitle,1)
        self.search=QLineEdit()
        self.search.addAction(glyph("search"),QLineEdit.ActionPosition.LeadingPosition)
        self.search.setClearButtonEnabled(True)
        self.search.setPlaceholderText("Pesquisar")
        self.search.textChanged.connect(self.search_files)
        self.search.setFixedWidth(148 if compact else 182)
        heading.addWidget(self.search)
        self.mode=QButtonGroup(self)
        for n,(ico,text) in enumerate([("view-list-icons","Ícones"),("view-list-details","Detalhes")]):
            b=tool(ico,"",text,lambda i=n:self.stack.setCurrentIndex(i))
            b.setAccessibleName(text)
            b.setCheckable(True)
            b.setObjectName("view")
            b.setFixedSize(38,36)
            self.mode.addButton(b,n)
            b.setChecked(n==0)
            heading.addWidget(b)
        add=tool("add","","Criar",self.createMenu)
        add.setObjectName("newObject")
        add.setFixedSize(38,36)
        heading.addWidget(add)
        body.addLayout(heading)
        self.stack=QStackedWidget()
        grid=QListView()
        grid.setViewMode(QListView.ViewMode.IconMode)
        grid.setResizeMode(QListView.ResizeMode.Adjust)
        grid.setMovement(QListView.Movement.Static)
        grid.setIconSize(QSize(78,78))
        grid.setGridSize(QSize(176,137))
        grid.setWordWrap(False)
        details=QTreeView()
        details.setRootIsDecorated(False)
        details.setItemsExpandable(False)
        details.setSortingEnabled(True)
        self.views=[grid,details]
        grid.setItemDelegate(GridLabels(grid))
        grid.setObjectName("fileGrid")
        details.setObjectName("fileGrid")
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
        body.addWidget(self.stack,1)
        layout.addLayout(main,1)
        self.status=QLabel()
        self.status.setObjectName("hint")
        self.empty=QLabel(self.stack)
        self.empty.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.empty.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents)
        self.empty.setObjectName("hint")
        self.empty.hide()
        self.actions=QWidget()
        controls=QHBoxLayout(self.actions)
        controls.setContentsMargins(0,0,0,0)
        controls.setSpacing(4)
        for symbol,action,tip in [("display","preview","Pré-visualizar"),("cut","cut","Cortar"),("copy","copy","Copiar"),("notes","rename","Mudar nome"),("trash","trash","Mover para a Reciclagem")]:
            controls.addWidget(tool(symbol,"",tip,lambda a=action:self.perform(a)))
        row=QHBoxLayout()
        row.addWidget(self.status)
        row.addStretch()
        row.addWidget(self.actions)
        self.pasteAction=tool("paste","","Colar",lambda:self.perform("paste"))
        row.addWidget(self.pasteAction)
        body.addLayout(row)
        for view in self.views:
            view.selectionModel().selectionChanged.connect(self.count)
        self.stack.currentChanged.connect(self.count)
        self.fs.directoryLoaded.connect(lambda _:self.count())
        self.filter.rowsInserted.connect(lambda *_:QTimer.singleShot(0,self.count))
        self.filter.rowsRemoved.connect(lambda *_:QTimer.singleShot(0,self.count))
        self.go(path)

    def storage(self):
        import shutil
        usage=shutil.disk_usage(HOME)
        self.capacity.setValue(round(1000*usage.used/usage.total))
        self.space.setText(f"{usage.free/2**30:.1f} GB livres de {usage.total/2**30:.1f} GB".replace(".",","))
        self.space.setToolTip(str(HOME))

    def createMenu(self):
        b=self.sender()
        menu=QMenu(self)
        menu.addAction(glyph("folder"),"Nova pasta",self.mkdir)
        menu.addAction(glyph("notes"),"Nova nota",lambda:subprocess.Popen(["vetra","notes",str(self.path)]))
        menu.addSeparator()
        menu.addAction(glyph("paste"),"Colar",lambda:self.perform("paste"))
        menu.exec(b.mapToGlobal(b.rect().bottomLeft()))
        menu.deleteLater()

    def updateTitle(self):
        if self.path:
            self.pageTitle.setText(self.pageTitle.fontMetrics().elidedText(self.title(),Qt.TextElideMode.ElideMiddle,max(50,self.pageTitle.width()-12)))
            self.pageTitle.setToolTip(str(self.path))

    def resizeEvent(self,e):
        super().resizeEvent(e)
        if hasattr(self,"pageTitle"): QTimer.singleShot(0,self.updateTitle)
        if hasattr(self,"empty"): self.empty.setGeometry(self.stack.rect())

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
        selected=len(self.selected())
        self.actions.setVisible(bool(selected))
        value=(f"{selected} selecionados" if selected!=1 else "1 selecionado") if selected else (f"{n} itens" if n!=1 else "1 item")
        self.status.setText(value)
        self.empty.setGeometry(self.stack.rect())
        self.empty.setText("Nenhum resultado nesta pasta" if self.search.text() else "Pasta vazia")
        self.empty.setVisible(n==0)
        self.empty.raise_()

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
        self.updateTitle()
        if hasattr(self,"space"): self.storage()
        if tabs.currentWidget()==self: update_path()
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
win.caption.setFixedHeight(53)
win.caption.title.setFixedWidth(98)
host=QWidget()
column=QVBoxLayout(host)
column.setContentsMargins(0,0,0,0)
column.addWidget(strip)
column.addWidget(tabs,1)
win.content(host)
def update_path(*_):
    page=tabs.currentWidget()
    if page is None or page.path is None: return
    prev.setEnabled(page.cursor>0)
    forward.setEnabled(page.cursor+1<len(page.history))
    up.setEnabled(page.path!=Path("/"))
    parts=page.path.relative_to(HOME).parts if page.path.is_relative_to(HOME) else page.path.parts[1:]
    root="Pasta pessoal" if page.path.is_relative_to(HOME) else "Computador"
    address.setText(str(page.path) if address.hasFocus() else "   ›   ".join((root,*parts)))
    address.setToolTip(str(page.path))
    address.setCursorPosition(len(address.text()))
    QTimer.singleShot(0,page.updateTitle)
tabs.currentChanged.connect(update_path)
prev=tool("back","","Anterior",lambda:tabs.currentWidget().step(-1))
forward=tool("next","","Seguinte",lambda:tabs.currentWidget().step(1))
up=tool("up","","Subir",lambda:tabs.currentWidget().go(tabs.currentWidget().path.parent))
class Location(QLineEdit):
    def focusInEvent(self,e):
        page=tabs.currentWidget()
        if page: self.setText(str(page.path))
        super().focusInEvent(e)

    def focusOutEvent(self,e):
        super().focusOutEvent(e)
        update_path()

address=Location()
address.setObjectName("path")
address.setMinimumWidth(100)
address.addAction(glyph("folder"),QLineEdit.ActionPosition.LeadingPosition)
def navigate():
    page=tabs.currentWidget()
    page.go(Path(address.text()).expanduser())
    page.stack.currentWidget().setFocus()
address.returnPressed.connect(navigate)

def focus_path():
    address.setFocus()
    address.selectAll()
for i,b in enumerate((prev,forward,up,address)):
    header.insertWidget(3+i,b,1 if b==address else 0)
header.insertSpacing(3,60)
header.insertSpacing(8,22)
def new_tab(path=HOME):
    p=Page(path)
    index=tabs.addWidget(p)
    strip.addTab(folder,p.title())
    strip.setCurrentIndex(index)
    strip.setVisible(strip.count()>1)
    update_path()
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
        strip.setVisible(strip.count()>1)
        tabs.setCurrentIndex(strip.currentIndex())
        page.deleteLater()
header.insertWidget(3,tool("list-add","","Novo separador   Ctrl+T",new_tab))
initial=Path(sys.argv[1]) if len(sys.argv)>1 and sys.argv[1]!="--search" else HOME
new_tab(initial if initial.is_dir() else HOME)
for key,fn in [("Ctrl+T",new_tab),("Ctrl+W",lambda:close_tab(tabs.currentIndex())),
               ("Ctrl+Tab",lambda:strip.setCurrentIndex((strip.currentIndex()+1)%strip.count())),
               ("Ctrl+L",focus_path),
               ("Ctrl+F",lambda:tabs.currentWidget().search.setFocus()),
               ("Alt+Left",lambda:tabs.currentWidget().step(-1)),
               ("Alt+Right",lambda:tabs.currentWidget().step(1))]:
    QShortcut(QKeySequence(key),win,activated=fn)
s=app.primaryScreen().availableGeometry()
win.resize(min(1040,s.width()-50),min(652,s.height()-48))
win.show()
if len(sys.argv)>1 and sys.argv[1]=="--search":
    tabs.currentWidget().search.setText(sys.argv[2] if len(sys.argv)>2 else "")
    tabs.currentWidget().search.setFocus()
sys.exit(app.exec())
