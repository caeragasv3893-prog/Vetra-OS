from PyQt6.QtWidgets import QSizePolicy,QButtonGroup
"""Ficheiros — native Qt file browser with per-tab history."""
import sys
import subprocess
from pathlib import Path
from native_chrome import SIDE_WIDTH,COLLAPSED_WIDTH,rail_ink
from finder_controls import capsule,mark,thumbnails,Gallery,Capsule,GlassButton
from PyQt6.QtWidgets import QColumnView
from file_workspace import Crumbs,EntryDelegate,kind,LOCALE,source_info,SEARCH_STYLE
from PyQt6.QtCore import Qt, QUrl, QSize, QDir, QSortFilterProxyModel, QTimer, QEvent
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
from PyQt6.QtWidgets import QMenu,QDialog,QDialogButtonBox,QHeaderView,QScrollArea,QLayout
from PyQt6.QtGui import QPixmap
from PyQt6.QtCore import QMimeData

theme.apply(app,STYLE+SEARCH_STYLE+"""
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
    b=GlassButton(glyph(icon),text)
    b.setIconSize(QSize(18,18))
    b.setToolTip(tip)
    b.setAccessibleName(text.strip() or tip)
    b.clicked.connect(lambda:handler())
    return b

class Icons(QFileIconProvider):
    def icon(self,info):
        if info==QFileIconProvider.IconType.Folder or (hasattr(info,"isDir") and info.isDir()):
            return folder
        ext=info.suffix().lower() if hasattr(info,"suffix") else ""
        types={"txt":"notes","md":"notes","log":"notes","pdf":"pdf",
               "docx":"writer","odt":"writer","rtf":"writer","csv":"tables","tsv":"tables","xlsx":"tables","ods":"tables",
               "pptx":"slides","odp":"slides","zip":"archive","gz":"archive","xz":"archive","tar":"archive",
               "png":"photos","jpg":"photos","jpeg":"photos","webp":"photos","gif":"photos","bmp":"photos","svg":"photos",
               "mp3":"media","wav":"media","ogg":"media","flac":"media","mp4":"media","webm":"media","mkv":"media"}
        return document(types.get(ext,"notes"))

class FolderSearch(QSortFilterProxyModel):
    def __init__(self,parent=None):
        super().__init__(parent)
        from PyQt6.QtCore import QCollator
        self.names=QCollator(LOCALE); self.names.setNumericMode(True)
        self.names.setCaseSensitivity(Qt.CaseSensitivity.CaseInsensitive)
    def headerData(self,section,orientation,role=Qt.ItemDataRole.DisplayRole):
        if role==Qt.ItemDataRole.DisplayRole and orientation==Qt.Orientation.Horizontal and 0<=section<4:
            return ("Nome","Tamanho","Tipo","Modificação")[section]
        return super().headerData(section,orientation,role)

    def lessThan(self,left,right):
        model=self.sourceModel()
        a=model.fileInfo(left); b=model.fileInfo(right)
        if a.isDir()!=b.isDir():
            return a.isDir() if self.sortOrder()==Qt.SortOrder.AscendingOrder else b.isDir()
        column=left.column()
        if column==1 and a.size()!=b.size(): return a.size()<b.size()
        if column==2 and kind(a)!=kind(b): return kind(a).casefold()<kind(b).casefold()
        if column==3 and a.lastModified()!=b.lastModified(): return a.lastModified()<b.lastModified()
        return self.names.compare(a.fileName(),b.fileName())<0

    def data(self,index,role=Qt.ItemDataRole.DisplayRole):
        if index.isValid() and role==Qt.ItemDataRole.ToolTipRole:
            return self.sourceModel().filePath(self.mapToSource(index))
        if role==Qt.ItemDataRole.DisplayRole and index.isValid() and index.column()>0:
            info=source_info(index)
            if index.column()==1: return "—" if info.isDir() else LOCALE.formattedDataSize(info.size())
            if index.column()==2: return kind(info)
            if index.column()==3: return LOCALE.toString(info.lastModified(),"d MMM yyyy")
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

class FileInspector(QFrame):
    """Metadata for the selection. Never open or decode a file on selection."""
    def __init__(self,owner):
        from PyQt6.QtCore import QMimeDatabase
        super().__init__()
        self.owner=owner
        self.mime=QMimeDatabase()
        self.setObjectName("fileInspector")
        self.setFixedWidth(208)
        outside=QVBoxLayout(self)
        outside.setContentsMargins(12,5,9,7);outside.setSpacing(1)
        banner=QHBoxLayout()
        label=QLabel("Informação")
        label.setObjectName("section")
        banner.addWidget(label,1)
        close=tool("close","","Fechar informação",owner.toggleInspector)
        close.setObjectName("fileSmall")
        close.setFixedSize(30,30)
        banner.addWidget(close)
        outside.addLayout(banner)
        self.scroll=QScrollArea();self.scroll.setWidgetResizable(True)
        self.scroll.setAccessibleName("Detalhes do item");self.scroll.setFrameShape(QFrame.Shape.NoFrame)
        self.scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        self.scroll.setStyleSheet("QScrollArea {border:0;background:transparent;} QScrollArea > QWidget > QWidget {background:transparent;}")
        inside=QWidget();body=QVBoxLayout(inside);body.setContentsMargins(2,0,2,2);body.setSpacing(3)
        body.setSizeConstraint(QLayout.SizeConstraint.SetMinAndMaxSize)
        self.scroll.setWidget(inside);outside.addWidget(self.scroll,1)
        self.mark=QLabel()
        self.mark.setMinimumHeight(48)
        self.mark.setObjectName("fileMark")
        body.addWidget(self.mark)
        self.name=QLabel()
        self.name.setTextFormat(Qt.TextFormat.PlainText)
        self.name.setObjectName("fileName")
        self.name.setWordWrap(True)
        self.name.setMinimumHeight(self.name.fontMetrics().height()+4)
        self.name.setTextInteractionFlags(Qt.TextInteractionFlag.TextSelectableByMouse)
        self.name.setSizePolicy(QSizePolicy.Policy.Ignored,QSizePolicy.Policy.Preferred)
        body.addWidget(self.name)
        self.rows={}
        for text in ("Tipo","Tamanho","Modificado"):
            legend=QLabel(text)
            legend.setObjectName("fileLegend")
            value=QLabel()
            value.setTextFormat(Qt.TextFormat.PlainText)
            value.setSizePolicy(QSizePolicy.Policy.Ignored,QSizePolicy.Policy.Preferred)
            value.setObjectName("fileValue")
            legend.setMinimumHeight(20)
            value.setMinimumHeight(19)
            body.addWidget(legend)
            body.addWidget(value)
            self.rows[text]=legend,value
        body.addStretch()
        self.peek=tool("display","  Pré-visualizar","Pré-visualizar seleção · Espaço",lambda:owner.perform("preview"))
        self.peek.setFixedHeight(31);body.addWidget(self.peek)
        self.copy=tool("copy","  Copiar caminho","Copiar caminho completo",self.copyPath)
        self.copy.setMinimumHeight(31);body.addWidget(self.copy)
        self.target=None

    def copyPath(self):
        if self.target is not None: app.clipboard().setText(str(self.target))

    def showPaths(self,paths,folder):
        from datetime import datetime
        from PyQt6.QtCore import QFileInfo,QLocale,QMimeDatabase
        from stat import S_ISLNK,S_ISDIR,S_ISREG
        self.target=(paths[0] if paths else folder) if len(paths)<2 else None
        values={}
        if self.target is None:
            title=f"{len(paths)} itens"
            image=glyph("copy")
            values["Tipo"]="Seleção múltipla"
        else:
            p=self.target
            title=self.owner.title() if p==self.owner.path else p.name or str(p)
            try:
                st=p.lstat()
                if S_ISLNK(st.st_mode):
                    image=glyph("next"); kind="Ligação simbólica"
                elif S_ISDIR(st.st_mode):
                    image=place_icon(None) if p==HOME else glyph("files"); kind="Pasta"
                elif S_ISREG(st.st_mode):
                    image=self.owner.icons.icon(QFileInfo(str(p)))
                    mime=self.mime.mimeTypeForFile(str(p),QMimeDatabase.MatchMode.MatchExtension).name()
                    common={"text/csv":"Tabela CSV","text/plain":"Documento de texto","text/markdown":"Documento Markdown",
                            "application/pdf":"Documento PDF","application/zip":"Arquivo ZIP",
                            "application/json":"Documento JSON"}
                    group=mime.split("/",1)[0]
                    typename={"image":"Imagem","audio":"Áudio","video":"Vídeo","text":"Texto"}.get(group,"Ficheiro")
                    kind=common.get(mime,typename+(" "+p.suffix[1:].upper() if p.suffix else ""))
                    values["Tamanho"]=QLocale("pt_PT").formattedDataSize(st.st_size)
                else:
                    image=glyph("devices"); kind="Item do sistema"
                values["Tipo"]=kind
                values["Modificado"]=datetime.fromtimestamp(st.st_mtime).strftime("%d/%m/%Y · %H:%M")
            except (OSError,ValueError,OverflowError):
                image=glyph("folder"); values["Tipo"]="Indisponível"
        self.peek.setVisible(len(paths)==1)
        self.copy.setEnabled(self.target is not None)
        self.copy.setToolTip(str(self.target) if self.target is not None else "Seleciona um item")
        self.mark.setPixmap(image.pixmap(QSize(42,42),self.devicePixelRatioF()))
        available=max(80,self.width()-32)
        self.name.setText(title)
        self.name.setToolTip(title)
        for key,(legend,value) in self.rows.items():
            text=values.get(key,"")
            legend.setVisible(bool(text))
            value.setVisible(bool(text))
            value.setText(value.fontMetrics().elidedText(text,Qt.TextElideMode.ElideRight,available))
            value.setToolTip(text)

class Page(QWidget):
    def __init__(self,path):
        super().__init__()
        self.thumbs=thumbnails()
        self.path=None
        self.history=[]
        self.inspectorOpen=False
        self.railCompact=None
        self.railExpanded=None  # adaptive until explicitly toggled
        self.headingCompact=None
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
        layout.setContentsMargins(0,0,0,0)
        layout.setSpacing(0)
        main=QHBoxLayout()
        main.setSpacing(0)
        from art import cached_icon,aliases
        self.rail=QFrame();self.rail.setObjectName("filesRail")

        side=QVBoxLayout(self.rail);self.railBody=side
        side.setSpacing(0);side.setContentsMargins(6,0,6,6)
        self.railGlyph=lambda name:cached_icon("rail-folder" if aliases.get(name,name)=="files" else aliases.get(name,name),False,rail_ink(self.palette(),self.window().isActiveWindow()))
        self.railSwitch=tool("panel-right","","Expandir locais",self.toggleRail)
        self.railSwitch.setFixedSize(32,28); self.railSwitch.setIcon(self.railGlyph("panel-right"))
        self.railSwitch.setParent(self.rail);self.railSwitch.hide()
        self.fastPlaces=[]
        for title,ico,fn in [("Recentes","history",self.recentMenu),("Partilhado","rail-folder",lambda:self.go(HOME/"Público"))]:
            if title=="Partilhado":(HOME/"Público").mkdir(exist_ok=True)
            b=tool(ico,"  "+title,title,fn);b.setObjectName("place");b.setIcon(self.railGlyph(ico));b.setIconSize(QSize(16,16));b.setFixedHeight(29)
            side.addWidget(b);self.fastPlaces.append((b,title))
        side.addSpacing(9)

        compact=QApplication.primaryScreen().geometry().height()<740
        def section(title):
            caption=QLabel(title)
            caption.setObjectName("section")
            side.addWidget(caption)
        section("Favoritos")
        self.places={}
        self.placeLabels=[]
        self.rarePlaces=[]
        for title,ico,p in [("Início","user-home",HOME),("Ambiente","display",data.DESK),("Documentos","folder-documents",HOME/"Documentos"),
                           ("Transferências","folder-downloads",HOME/"Transferências"),
                           ("Imagens","folder-pictures",HOME/"Imagens"),("Música","folder-music",HOME/"Música"),
                           ("Vídeos","folder-videos",HOME/"Vídeos"),("Computador","computer",Path("/"))]:
            if p.parent==HOME:
                p.mkdir(exist_ok=True)
            if p==Path("/"):
                self.favoriteRegion=QWidget()
                self.favoriteRegion.setSizePolicy(QSizePolicy.Policy.Ignored,QSizePolicy.Policy.Preferred)
                self.favoriteSlot=QVBoxLayout(self.favoriteRegion)
                self.favoriteSlot.setSpacing(1); self.favoriteSlot.setContentsMargins(0,0,0,0)
                side.addWidget(self.favoriteRegion)
                side.addSpacing(6)
                section("Localizações")
            b=tool(ico,"  "+title,str(p),lambda d=p:self.go(d))
            b.setObjectName("place")
            b.setFixedWidth(149)
            b.setFixedHeight(29 if compact else 34)
            b.setIcon(self.railGlyph(ico))
            b.setIconSize(QSize(16,16));b.setToolTip(title)
            if p in (HOME/"Música",HOME/"Vídeos"):self.rarePlaces.append(b)
            side.addWidget(b)
            self.places[p]=b
            self.placeLabels.append((b,title))
        trash=tool("trash","  Reciclagem","Reciclagem",lambda:subprocess.Popen(["vetra","trash"]))
        trash.setObjectName("place")
        trash.setIcon(self.railGlyph("trash"));trash.setIconSize(QSize(16,16))
        trash.setFixedHeight(29 if compact else 34)
        side.addWidget(trash)
        self.placeLabels.append((trash,"Reciclagem"))
        side.addSpacing(8);section("Etiquetas")
        self.tagButtons=[]
        for title,color in self.colors:
            b=tool("tag","  "+title,"Etiqueta: "+title,lambda t=title:self.tagMenu(t));b.setObjectName("place")
            b.setIcon(self.colorMark(color));b.setFixedHeight(27);b.setIconSize(QSize(15,15));side.addWidget(b);self.tagButtons.append((b,title))
        self.sideSections=[side.itemAt(i).widget() for i in range(side.count()) if isinstance(side.itemAt(i).widget(),QLabel)]
        side.addStretch()
        self.pinMenu=tool("folder","","Locais e favoritos",self.openPlaces)
        self.pinMenu.setIcon(self.railGlyph("folder"));self.pinMenu.setIconSize(QSize(16,16))
        self.pinMenu.setAccessibleName("Locais e favoritos");self.pinMenu.setFixedSize(32,29)
        side.addWidget(self.pinMenu)
        if not compact:
            from PyQt6.QtWidgets import QProgressBar
            self.capacity=QProgressBar()
            self.capacity.setRange(0,1000)
            self.capacity.setFixedSize(134,3)
            self.capacity.setTextVisible(False)
            self.space=QLabel()
            self.space.setObjectName("hint")
            side.addWidget(self.space)
            side.addWidget(self.capacity,0,Qt.AlignmentFlag.AlignHCenter)
            side.addSpacing(0)
            self.storage()
        main.addWidget(self.rail)
        sheet=QFrame()
        sheet.setObjectName("browser")
        main.addWidget(sheet,1)
        body=QVBoxLayout(sheet)
        body.setContentsMargins(3,10,3,3)
        body.setSpacing(5)
        self.toolbar=QWidget();self.toolbar.setObjectName("windowTools")
        self.toolbar.setSizePolicy(QSizePolicy.Policy.Preferred,QSizePolicy.Policy.Fixed)
        self.search=QLineEdit()
        self.search.addAction(glyph("search"),QLineEdit.ActionPosition.LeadingPosition)
        self.search.setObjectName("fileSearch");self.search.setFixedHeight(29)
        self.search.setClearButtonEnabled(True)
        self.search.setAccessibleName("Filtrar esta pasta")
        self.search.setPlaceholderText("Filtrar esta pasta")
        self.search.textChanged.connect(self.search_files)
        self.searchNativeWidth=148 if compact else 182
        self.search.setFixedWidth(self.searchNativeWidth)
        self.commands=QHBoxLayout(self.toolbar)
        self.commands.setContentsMargins(0,0,0,0);self.commands.setSpacing(3)
        self.createAnchor=tool("add","  Novo","Criar pasta ou nota",self.createMenu)
        self.createAnchor.setObjectName("newObject");self.createAnchor.setFixedHeight(30)
        # A single tactile primary action. Keep the approved Vetra folder/app art.
        self.createAnchor.setIcon(self.railGlyph("add"));self.createAnchor.setIconSize(QSize(15,15))
        self.createAnchor.setAccessibleName("Novo");self.createAnchor.setText("");self.createAnchor.setFixedSize(30,29)
        self.createAnchor.setIcon(glyph("add"))
        self.commands.addStretch(1)
        self.sortAnchor=tool("list","  Ordenar","Ordenação e densidade da vista",self.sortMenu)
        self.sortAnchor.setObjectName("orderFiles");self.sortAnchor.setFixedHeight(30)
        self.sortAnchor.setText("");self.sortAnchor.setFixedSize(30,29)
        # Tools join intrinsic groups after all actions have been constructed.

        self.tight=False
        switch=Capsule();switch.setObjectName("fileSwitch");switch.setAccessibleName("Modo de visualização")
        switch.setFixedSize(136,32)
        self.viewSwitch=switch
        modes=QHBoxLayout(switch);modes.setContentsMargins(3,2,3,2);modes.setSpacing(0)
        self.mode=QButtonGroup(self)
        for n,(ico,text) in enumerate([("view-list-icons","Ícones"),("view-list-details","Lista"),("columns","Colunas"),("gallery","Galeria")]):
            b=tool(ico,"",text,lambda i=n:self.showView(i))
            b.setAccessibleName(text);b.setIcon(mark(ico))
            b.setCheckable(True)
            b.setObjectName("view")
            b.setFixedSize(32,26)
            b.setIconSize(QSize(15,15))
            b.setStyleSheet("QPushButton#view {padding:2px;border-radius:11px;border:1px solid transparent;}"
                           "QPushButton#view:checked {background:palette(alternate-base);}"
                           "QPushButton#view:hover:!checked {background:palette(mid);}"
                           "QPushButton#view:focus {border:1px solid palette(placeholder-text);}")
            self.mode.addButton(b,n)
            b.setChecked(n==0)
            modes.addWidget(b)
        self.commands.addWidget(switch)
        self.infoToggle=tool("panel-right","","Informação do item · Ctrl+I",self.toggleInspector)
        self.infoToggle.setObjectName("view")
        self.infoToggle.setCheckable(True)
        self.infoToggle.setFixedSize(31,30); self.infoToggle.setStyleSheet("padding:5px;")
        self.sortGroup=capsule(self.toolbar,[self.sortAnchor]);self.commands.addWidget(self.sortGroup)
        self.searchToggle=tool("search","","Pesquisar nesta pasta · Ctrl+F",self.toggleSearch);self.searchToggle.setFixedSize(30,28)
        self.searchGroup=capsule(self.toolbar,[self.searchToggle]);self.search.hide()
        self.search.editingFinished.connect(lambda:QTimer.singleShot(0,self.foldSearch))
        self.search.installEventFilter(self)
        self.searchOpen=False
        self.stack=QStackedWidget()
        grid=QListView();grid.thumbs=self.thumbs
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
        columns=QColumnView();columns.setResizeGripsVisible(True);columns.setAccessibleName("Colunas")
        gallery=Gallery(self.thumbs);gallery.setItemDelegate(EntryDelegate(gallery,True))
        self.views=[grid,details,columns,gallery]
        grid.setItemDelegate(EntryDelegate(grid,True))
        details.setItemDelegate(EntryDelegate(details))
        details.setSelectionBehavior(QTreeView.SelectionBehavior.SelectRows)
        details.setUniformRowHeights(True)
        grid.setUniformItemSizes(True)
        details.setAllColumnsShowFocus(False)
        grid.setVerticalScrollMode(QListView.ScrollMode.ScrollPerPixel)
        details.setVerticalScrollMode(QTreeView.ScrollMode.ScrollPerPixel)
        grid.setObjectName("fileGrid")
        details.setObjectName("fileGrid")
        grid.setTextElideMode(Qt.TextElideMode.ElideMiddle)
        for view in self.views:
            view.setModel(self.filter)
            view.setMouseTracking(True)
            view.setAccessibleName(("Ficheiros em grelha","Ficheiros em lista","Ficheiros em colunas","Ficheiros em galeria")[self.views.index(view)])
            view.setStyleSheet("QAbstractItemView {background:palette(base);border:0;padding:0;}"
                               "QHeaderView::section {color:palette(placeholder-text);background:palette(base);"
                               "border:0;border-bottom:1px solid palette(midlight);padding:4px 8px;text-align:left;}")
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
        # A shared selection persists across grid and list; no duplicate model.
        for v in (grid,gallery):v.setSelectionModel(details.selectionModel())
        self.thumbs.changed.connect(grid.viewport().update)
        self.stack.setCurrentIndex(0)
        header=details.header()
        header.setDefaultAlignment(Qt.AlignmentFlag.AlignLeft|Qt.AlignmentFlag.AlignVCenter)
        header.setStretchLastSection(False)
        header.moveSection(header.visualIndex(3),1)
        header.setSectionResizeMode(0,QHeaderView.ResizeMode.Stretch)
        for col in (1,2,3):header.setSectionResizeMode(col,QHeaderView.ResizeMode.Interactive)
        details.setColumnWidth(1,82);details.setColumnWidth(2,118);details.setColumnWidth(3,126)
        self.detailWidth=None
        self.densityGrid=None
        details.sortByColumn(0,Qt.SortOrder.AscendingOrder)
        contentRow=QHBoxLayout()
        contentRow.setSpacing(12)
        contentRow.addWidget(self.stack,1)
        self.inspector=FileInspector(self)
        self.inspector.hide()
        contentRow.addWidget(self.inspector)
        body.addLayout(contentRow,1)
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
        # The path/status accessory is available on request, not pinned in every window.
        self.views[0].selectionModel().selectionChanged.connect(self.count)
        self.views[2].selectionModel().selectionChanged.connect(self.count)
        self.stack.currentChanged.connect(self.count)
        self.fs.directoryLoaded.connect(lambda _:self.count())
        self.filter.rowsInserted.connect(lambda *_:QTimer.singleShot(0,self.count))
        self.filter.rowsRemoved.connect(lambda *_:QTimer.singleShot(0,self.count))
        self.views[1].header().sortIndicatorChanged.connect(lambda *_: self.sortLabel())
        from explorer_features import ExplorerFeatures
        self.features=ExplorerFeatures(self)
        self.commands.removeWidget(self.features.more)
        self.tagsAnchor=tool("tag","","Atribuir etiqueta",self.assignTags);self.tagsAnchor.setIcon(mark("tag"));self.tagsAnchor.setFixedSize(28,28)
        self.infoToggle.setFixedSize(29,28);self.features.more.setFixedSize(30,28)
        self.actionGroup=capsule(self.toolbar,[self.infoToggle,self.tagsAnchor,self.features.more])
        self.commands.addWidget(self.actionGroup);self.commands.addWidget(self.searchGroup);self.commands.addWidget(self.search)
        self.createAnchor.setParent(self.toolbar);self.createAnchor.hide()
        self.auxFooter=QWidget();self.auxFooter.setLayout(row);body.addWidget(self.auxFooter)
        self.auxFooter.hide()
        
        self.resizeInk=None
        self.inkWindow=None
        self.go(path)

    def eventFilter(self,watched,event):
        if watched is self.search and event.type()==QEvent.Type.KeyPress and event.key()==Qt.Key.Key_Escape:
            self.search.clear();self.stack.currentWidget().setFocus();self.foldSearch();return True
        if watched is getattr(self,"inkWindow",None) and event.type() in (QEvent.Type.WindowActivate,QEvent.Type.WindowDeactivate,QEvent.Type.PaletteChange):
            QTimer.singleShot(0,self.refreshRailInk)
        return super().eventFilter(watched,event)

    colors=(("Vermelho","#f2372a"),("Laranja","#ff9500"),("Amarelo","#ffce00"),("Verde","#34c653"),("Azul","#087fff"))
    @staticmethod
    def colorMark(c):
        from PyQt6.QtGui import QPixmap,QPainter,QColor
        pic=QPixmap(60,60);pic.fill(Qt.GlobalColor.transparent)
        p=QPainter(pic);p.setRenderHint(QPainter.RenderHint.Antialiasing);p.setPen(Qt.PenStyle.NoPen);p.setBrush(QColor(c));p.drawEllipse(9,9,42,42);p.end();return QIcon(pic)
    def recentMenu(self):
        m=QMenu(self);records=data.read_json(data.STATE/"recent.json",[])
        for r in records[:12] if isinstance(records,list) else []:
            if isinstance(r,list) and r and isinstance(r[0],str):
                path=Path(r[0])
                if path.exists():m.addAction(path.name,lambda checked=False,p=path:self.features.reveal(p))
        if m.isEmpty():m.addAction("Sem ficheiros recentes").setEnabled(False)
        m.exec(self.fastPlaces[0][0].mapToGlobal(self.fastPlaces[0][0].rect().topRight()));m.deleteLater()
    def tagMenu(self,tag):
        m=QMenu(self);paths=data.prefs().get("filetags:"+tag,[])
        for name in paths[:200] if isinstance(paths,list) else []:
            if not isinstance(name,str):continue
            pp=Path(name)
            if pp.exists():m.addAction(pp.name,lambda checked=False,p=pp:self.features.reveal(p))
        if m.isEmpty():m.addAction("Sem itens com esta etiqueta").setEnabled(False)
        btn=next(b for b,t in self.tagButtons if t==tag)
        m.exec(btn.mapToGlobal(btn.rect().topRight()));m.deleteLater()
    def assignTags(self):
        selected=[str(p) for p in self.selected()]
        if not selected:return
        m=QMenu(self);m.addSection("Etiquetas")
        for title,col in self.colors:
            old=data.prefs().get("filetags:"+title,[]);old=[x for x in old if isinstance(x,str)] if isinstance(old,list) else []
            a=m.addAction(self.colorMark(col),title);a.setCheckable(True);a.setChecked(all(x in old for x in selected))
            def setTag(on,t=title):
                from finder_controls import tag_selection
                tag_selection(t,selected,on)
            a.triggered.connect(setTag)
        m.exec(self.tagsAnchor.mapToGlobal(self.tagsAnchor.rect().bottomLeft()));m.deleteLater()
    def toggleSearch(self):
        self.searchOpen=True;self.searchGroup.hide();self.search.show();self.fitCommands();self.search.setFocus();self.search.selectAll()
    def foldSearch(self):
        if self.search.text() or self.search.hasFocus():return
        self.searchOpen=False;self.search.hide();self.searchGroup.show();self.fitCommands()
    def toggleBars(self):
        self.auxFooter.setVisible(not self.auxFooter.isVisible());pathStrip.setVisible(self.auxFooter.isVisible())
    def refreshRailInk(self):
        if not self.isVisible():return
        ink=rail_ink(self.palette(),self.window().isActiveWindow())
        if self.resizeInk==ink:return
        self.resizeInk=ink
        names=("user","display","writer","download","photos","media","play","devices","trash")
        for (button,_),name in zip(self.placeLabels,names):button.setIcon(self.railGlyph(name))
        self.railSwitch.setIcon(self.railGlyph("panel-right"));self.pinMenu.setIcon(self.railGlyph("folder"))
        for button in self.favoriteRegion.findChildren(QPushButton):button.setIcon(self.railGlyph("folder"))


    def toggleRail(self):
        self.railExpanded=self.rail.width()==COLLAPSED_WIDTH
        self.railCompact=None; self.adaptLayout()

    def openPlaces(self):
        m=QMenu(self)
        for loc,b in self.places.items():
            a=m.addAction(b.accessibleName(),lambda checked=False,p=loc:self.go(p))
            a.setToolTip(str(loc))
        if hasattr(self,"features"):
            pins=self.features.bookmarks()
            if pins:
                m.addSection("Favoritos")
                for path in pins:
                    a=m.addAction(path.name or str(path),lambda checked=False,p=path:self.features.visit(p))
                    a.setToolTip(str(path))
            m.addSeparator()
            m.addAction("Adicionar ou remover favorito",lambda:self.features.toggle_favorite())
        m.exec(self.pinMenu.mapToGlobal(self.pinMenu.rect().topRight()));m.deleteLater()

    def showView(self,index):
        self.stack.setCurrentIndex(index)
        if index==3:self.views[3].updateImage()
        self.mode.button(index).setChecked(True)
        self.adaptLayout()
        self.views[index].setFocus()

    def sortLabel(self):
        h=self.views[1].header()
        section=h.sortIndicatorSection()
        names=("Nome","Tamanho","Tipo","Modificação")
        order="crescente" if h.sortIndicatorOrder()==Qt.SortOrder.AscendingOrder else "decrescente"
        self.sortAnchor.setToolTip("Ordenar por "+names[section]+" · "+order+" / Densidade")

    def sortMenu(self):
        m=QMenu(self)
        h=self.views[1].header()
        col=h.sortIndicatorSection(); order=h.sortIndicatorOrder()
        m.addSection("Ordenar por")
        for idx,text in ((0,"Nome"),(3,"Modificação"),(2,"Tipo"),(1,"Tamanho")):
            a=m.addAction(text);a.setCheckable(True);a.setChecked(col==idx)
            a.triggered.connect(lambda checked=False,i=idx:self.views[1].sortByColumn(i,order))
        m.addSeparator()
        d=m.addAction("Ordem decrescente");d.setCheckable(True);d.setChecked(order==Qt.SortOrder.DescendingOrder)
        d.triggered.connect(lambda checked:self.views[1].sortByColumn(col,Qt.SortOrder.DescendingOrder if checked else Qt.SortOrder.AscendingOrder))
        m.addSeparator()
        compact=m.addAction("Espaçamento compacto");compact.setCheckable(True);compact.setChecked(self.tight)
        compact.triggered.connect(self.setDensity)
        m.exec(self.sortAnchor.mapToGlobal(self.sortAnchor.rect().bottomLeft()));m.deleteLater()

    def setDensity(self,tight):
        self.tight=bool(tight)
        for v in (self.views[0],self.views[1],self.views[3]):
            v.itemDelegate().tight=self.tight
            v.doItemsLayout();v.viewport().update()
        self.adaptLayout()

    def storage(self):
        import shutil
        usage=shutil.disk_usage(HOME)
        self.capacity.setValue(round(1000*usage.used/usage.total))
        self.space.setText(f"{usage.free/2**30:.1f} GiB livres".replace(".",","))
        self.space.setToolTip(f"{usage.free/2**30:.1f} GiB livres de {usage.total/2**30:.1f} GiB".replace(".",",")+" · "+str(HOME))

    def createMenu(self):
        b=self.createAnchor
        menu=QMenu(self)
        menu.addAction(glyph("folder"),"Nova pasta",self.mkdir)
        menu.addAction(glyph("notes"),"Nova nota",lambda:subprocess.Popen(["vetra","notes",str(self.path)]))
        menu.addSeparator()
        menu.addAction(glyph("paste"),"Colar",lambda:self.perform("paste"))
        menu.exec(b.mapToGlobal(b.rect().bottomLeft()))
        menu.deleteLater()

    def resizeEvent(self,e):
        super().resizeEvent(e)
        if hasattr(self,"empty"):
            self.empty.setGeometry(self.stack.rect())
            self.adaptLayout()

    def showEvent(self,event):
        super().showEvent(event)
        owner=self.window()
        if self.inkWindow is not owner:
            if self.inkWindow is not None:self.inkWindow.removeEventFilter(self)
            owner.installEventFilter(self);self.inkWindow=owner
        QTimer.singleShot(0,self.refreshRailInk)
        # Initial resize can arrive before visibility, including after switching tabs.
        QTimer.singleShot(0,self.adaptLayout)

    def fitCommands(self):
        # A QLayout may not be reparented from inside its own resize dispatch.
        if getattr(self,"_fitPending",False):return
        self._fitPending=True;QTimer.singleShot(0,self._fitCommands)
    def _fitCommands(self):
        self._fitPending=False
        if "navGroup" not in globals() or tabs.currentWidget() is not self:return
        # The title can elide; buttons and the QLineEdit's own trailing action
        # must never overlap. Reserve the active page's intrinsic width only.
        needed=self.commands.minimumSize().width()
        chrome=win.caption.layout().contentsMargins()
        fixed=(win.caption.rail.width()+win.caption.sideGap.width()+navGroup.width()
               +chrome.left()+chrome.right()+24)
        two=self.width()<needed+fixed+28
        # Morph to a native second toolbar row at the true packing threshold,
        # without resorting to 16px buttons or removing actions. The actual
        # per-tab toolbar widgets and their shortcuts stay the same objects.
        if getattr(toolPages,"_secondRow",False)!=two:
            toolPages._secondRow=two
            keepFocus=self.searchOpen and self.search.hasFocus()
            (header if two else column).removeWidget(toolPages)
            if two:column.insertWidget(0,toolPages)
            else:header.addWidget(toolPages,8)
            toolPages.show()
            if keepFocus:self.search.setFocus()
        toolPages.setMinimumWidth(needed)
        win.caption.title.setVisible(two or self.width()>=520)
    def adaptLayout(self):
        narrow=self.width()<825
        small=self.width()<700
        if not hasattr(self,"views"):return
        collapsed=(self.width()<800) if self.railExpanded is None else not self.railExpanded
        sideWidth=max(SIDE_WIDTH,min(190,round(self.width()*.167)))-3
        pane=self.width()-(COLLAPSED_WIDTH if collapsed else sideWidth)-(225 if self.inspectorOpen and not narrow else 0)-42
        # Two meaningful additional columns fit at compact widths; never hide the name.
        footprint=(pane<620,pane<465)
        if self.detailWidth!=footprint:
            self.detailWidth=footprint
            self.views[1].setColumnHidden(2,footprint[0]);self.views[1].setColumnHidden(1,footprint[1])
            self.views[1].setColumnWidth(3,103 if small else 126)
        grid=self.views[0]
        cell=94 if self.tight else 113
        density=(cell,85 if self.tight else 99)
        if density!=self.densityGrid:
            self.densityGrid=density;grid.setGridSize(QSize(*density))
        if self.headingCompact!=small:
            self.headingCompact=small
            self.search.setFixedWidth(100 if small else self.searchNativeWidth)
            self.tagsAnchor.setVisible(not small);self.actionGroup.setFixedWidth((63 if small else 105));self.sortGroup.setFixedWidth(34 if small else 45);self.searchGroup.setFixedWidth(34 if small else 38)
            self.viewSwitch.setFixedWidth(100 if small else 136)
            for i in range(4):self.mode.button(i).setFixedWidth(23 if small else 32)
            self.commands.setSpacing(3 if small else 11)
        # This toolbar shares space with real window controls. Keep the path
        # useful at small sizes, instead of reserving desktop-width spacers.
        if self.isVisible() and hasattr(self.window(),"caption"):
            self.window().caption.title.setVisible(self.width()>=520)
            self.window().caption.title.setText(self.title()+(" — Local" if self.width()>=700 else ""))
        short=self.height()<480
        railState=(collapsed,short,sideWidth)
        if self.railCompact!=railState:
            self.railCompact=railState
            self.rail.setFixedWidth(COLLAPSED_WIDTH if collapsed else sideWidth)
            self.railSwitch.hide()
            self.railSwitch.setAccessibleName("Expandir locais" if collapsed else "Recolher locais")
            self.railSwitch.setToolTip(self.railSwitch.accessibleName())
            self.railSwitch.setText("" if collapsed else "   Locais")
            self.railSwitch.setFixedWidth(32 if collapsed else sideWidth-13)
            tagRoom=self.height()>=450
            for b,title in self.fastPlaces+self.placeLabels+self.tagButtons:
                b.setVisible(not (self.height()<610 and b in self.rarePlaces) and not ((b,title) in self.tagButtons and (not tagRoom or collapsed)))
                b.setText("" if collapsed else "  "+title)
                b.setFixedWidth(32 if collapsed else sideWidth-13)
                b.setFixedHeight(max(b.fontMetrics().height()+5,24 if short else 28))
                b.setAccessibleName(title);b.setToolTip(title)
                b.setProperty("compact",collapsed)
                inkSize=11 if data.prefs().get("large") else 9
                b.setStyleSheet("text-align:center;padding:0;" if collapsed else f"font-size:{inkSize}pt;text-align:left;padding:0 2px 0 6px;")
                b.style().unpolish(b);b.style().polish(b)
            self.pinMenu.setText("" if collapsed else "  Mais locais")
            self.pinMenu.setFixedWidth(32 if collapsed else sideWidth-13)
            self.pinMenu.setStyleSheet("padding:0;text-align:center;" if collapsed else "text-align:left;padding:0 6px 0 8px;")
            self.favoriteRegion.setVisible(not collapsed and not short)
            for label in self.sideSections:label.setVisible(not collapsed and not short and (label.text()!="Etiquetas" or tagRoom))
            if hasattr(self,"capacity"):
                self.capacity.hide();self.space.hide()
            self.pinMenu.hide()
        if self.isVisible() and hasattr(self.window(),"setSidebarExtent"):
            self.window().setSidebarExtent(self.rail.width())
        self.fitCommands()
        if self.inspectorOpen:
            # Compact mode swaps only the list area; history/selection stay intact.
            self.stack.setVisible(self.width()>=825)
            self.inspector.setMinimumWidth(0 if narrow else 208)
            self.inspector.setMaximumWidth(16777215 if narrow else 208)
            self.inspector.setSizePolicy(QSizePolicy.Policy.Expanding if narrow else QSizePolicy.Policy.Fixed,
                                         QSizePolicy.Policy.Preferred)
        else:
            self.stack.show()
        self.inspector.setVisible(self.inspectorOpen)

    def toggleInspector(self):
        self.inspectorOpen=not self.inspectorOpen
        self.infoToggle.setChecked(self.inspectorOpen)
        self.adaptLayout()
        self.count()
        if not self.inspectorOpen: self.stack.currentWidget().setFocus()


    def selected(self):
        rows=self.stack.currentWidget().selectionModel().selectedIndexes()
        return [Path(self.fs.filePath(self.filter.mapToSource(i))) for i in rows if i.column()==0]

    def context(self,view,at):
        idx=view.indexAt(at)
        if idx.isValid() and not view.selectionModel().isSelected(idx): view.setCurrentIndex(idx)
        elif not idx.isValid(): view.clearSelection()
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

    def can_undo(self):
        from file_jobs import queue
        return not queue().job and bool(data.commands().undo_label())

    def undo_label(self):
        desc=data.commands().undo_label()
        return "Desfazer "+desc if desc else "Nada para desfazer"

    def perform(self,action):
        return data.safely(self,lambda:self.apply_operation(action))

    def apply_operation(self,action):
        from file_jobs import queue
        from file_ops import name_ok
        paths=self.selected()
        if action=="new":return self.mkdir()
        if action in ("copy","cut"):
            if paths:data.clipboard(paths,action=="cut")
            if paths:self.status.setText(f"{len(paths)} item(ns) na área de transferência")
            return
        if action in ("paste","duplicate","rename","trash","undo","zip"):
            if queue().job:raise ValueError("Há uma operação em curso.")
            clip=None; op=action; name=None
            if action=="paste":
                clip=data.clip_items();paths,move=clip
                if not paths:return
                op="move" if move else "copy"
            if action=="undo":
                if not self.can_undo():return
            elif not paths:return
            if op=="rename":
                if len(paths)!=1:raise ValueError("Seleciona um único item para mudar o nome.")
                name,ok=QInputDialog.getText(self,"Mudar nome","Novo nome",text=paths[0].name)
                if not ok:return
                name_ok(name)
            if op=="trash" and len(paths)>1:
                if QMessageBox.question(self,"Reciclagem",f"Mover {len(paths)} itens para a Reciclagem?",QMessageBox.StandardButton.Yes|QMessageBox.StandardButton.No,QMessageBox.StandardButton.No)!=QMessageBox.StandardButton.Yes:return
            folder=self.path;cmd=data.commands()
            self.status.setText("A processar os ficheiros…")
            def complete(results,error):
                if clip and clip[1] and results and not error:
                    try:
                        if data.clip_items()==clip:app.clipboard().clear()
                    except (ValueError,OSError):pass
                if error:QMessageBox.warning(self,"Ficheiros",error)
                else:self.status.setText(f"Concluído · {len(results)} item(ns)" if results else "Sem alterações")
            queue().start(lambda:cmd.run(op,paths,folder,name),complete)
            return
        if not paths:return
        if action=="open":
            if paths[0].is_dir(): self.go(paths[0])
            else: subprocess.Popen(["vetra","open",str(paths[0])])
        elif action=="extract": self.go(data.unpack(paths[0]))
        elif action=="history": subprocess.Popen(["vetra","history",str(paths[0])])
        elif action=="preview":
            from explorer_features import quick_preview
            quick_preview(self,paths[0])

    def open_item(self,idx):
        path=Path(self.fs.filePath(self.filter.mapToSource(idx.siblingAtColumn(0))))
        if path.is_dir():
            self.go(path)
        else:
            subprocess.Popen(["vetra","open",str(path)])

    def count(self):
        n=self.filter.rowCount(self.views[0].rootIndex())
        paths=self.selected()
        selected=len(paths)
        if hasattr(self,"tagsAnchor"):self.tagsAnchor.setEnabled(bool(selected))
        if self.inspectorOpen: self.inspector.showPaths(paths,self.path)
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
        self.features.remember_selection()
        self.path=path.resolve()
        parent_place=max((p for p in self.places if self.path.is_relative_to(p)),
                         key=lambda p:len(p.parts),default=None)
        for directory,b in self.places.items():
            b.setProperty("here",directory==parent_place)
            b.style().unpolish(b)
            b.style().polish(b)
        if record:
            self.history=self.history[:self.cursor+1]+[self.path]
            self.cursor+=1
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
        self.features.after_go()

    def title(self):
        return "Início" if self.path==HOME else self.path.name or "Computador"

    def step(self,delta):
        if 0<=self.cursor+delta<len(self.history):
            self.cursor+=delta
            self.go(self.history[self.cursor],False)

    def mkdir(self):
        from file_jobs import queue
        if queue().job:
            QMessageBox.information(self,"Ficheiros","Há uma operação em curso.");return
        name,ok=QInputDialog.getText(self,"Nova pasta","Nome")
        if ok:return data.safely(self,lambda:data.commands().run("new",folder=self.path,name=name))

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
win.caption.setFixedHeight(48)
toolPages=QStackedWidget()
toolPages.setSizePolicy(QSizePolicy.Policy.Ignored,QSizePolicy.Policy.Fixed)
toolPages.setFixedHeight(34)
host=QWidget()
column=QVBoxLayout(host)
column.setContentsMargins(0,0,0,0);column.setSpacing(0)
column.addWidget(strip)
column.addWidget(tabs,1)
win.content(host)
def update_path(*_):
    page=tabs.currentWidget()
    if page is None or page.path is None: return
    # Advertise the active tab to native task switchers; keep the caption quiet.
    win.setWindowTitle("Ficheiros · "+page.title())
    win.caption.title.setText(page.title()+(" — Local" if page.width()>=700 else ""))
    toolPages.setCurrentWidget(page.toolbar)
    if "navGroup" in globals():page.fitCommands()
    if "pathStrip" in globals():pathStrip.setVisible(page.auxFooter.isVisible())
    win.setSidebarExtent(page.rail.width())
    prev.setEnabled(page.cursor>0)
    forward.setEnabled(page.cursor+1<len(page.history))
    up.setEnabled(page.path!=Path("/"))
    crumbs.setPath(page.path)
    win.caption.title.setToolTip(str(page.path))
tabs.currentChanged.connect(update_path)
prev=tool("back","","Anterior",lambda:tabs.currentWidget().step(-1))
forward=tool("next","","Seguinte",lambda:tabs.currentWidget().step(1))
up=tool("up","","Subir",lambda:tabs.currentWidget().go(tabs.currentWidget().path.parent))
crumbs=Crumbs()
address=crumbs.edit
crumbs.navigate.connect(lambda p:tabs.currentWidget().go(p))
crumbs.backToFiles.connect(lambda:tabs.currentWidget().stack.currentWidget().setFocus())
def focus_path():
    tabs.currentWidget().auxFooter.show();pathStrip.show();crumbs.editPath()
for b in (prev,forward):
    b.setFixedSize(33,28)
prev.setIcon(mark("nav-back"));forward.setIcon(mark("nav-forward"))
navGroup=capsule(win.caption,[prev,forward]);header.insertWidget(header.indexOf(win.caption.title),navGroup)
header.insertSpacing(header.indexOf(win.caption.title),4)
header.addWidget(toolPages,8)
# Breadcrumb trail remains fully keyboard-editable, in the native path bar.
pathStrip=QWidget();pathStrip.setObjectName("filePathBar")
pathLine=QHBoxLayout(pathStrip);pathLine.setContentsMargins(9,0,7,0);pathLine.setSpacing(1)
up.setFixedSize(26,26);pathLine.addWidget(up);pathLine.addWidget(crumbs,1)
column.addWidget(pathStrip);pathStrip.hide()
# The caption already includes layout stretches and a dedicated control rail.
# Fixed spacers cost almost a full path component at 640-wide guest modes.
def new_tab(path=HOME):
    p=Page(path)
    toolPages.addWidget(p.toolbar)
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
        toolPages.removeWidget(page.toolbar);page.toolbar.deleteLater()
        tabs.removeWidget(page)
        strip.removeTab(i)
        strip.setVisible(strip.count()>1)
        tabs.setCurrentIndex(strip.currentIndex())
        page.deleteLater()
newTabButton=tool("list-add","","Novo separador   Ctrl+T",new_tab);newTabButton.setFixedSize(28,27)
pathLine.addWidget(newTabButton)
initial=Path(sys.argv[1]) if len(sys.argv)>1 and sys.argv[1]!="--search" else HOME
new_tab(initial if initial.is_dir() else HOME)
for key,fn in [("Ctrl+T",new_tab),("Ctrl+W",lambda:close_tab(tabs.currentIndex())),
               ("Ctrl+Tab",lambda:strip.setCurrentIndex((strip.currentIndex()+1)%strip.count())),
               ("Ctrl+L",focus_path),
               ("Ctrl+Shift+F",lambda:tabs.currentWidget().features.find()),
               ("Ctrl+D",lambda:tabs.currentWidget().features.toggle_favorite()),
               ("Ctrl+H",lambda:tabs.currentWidget().features.toggle_hidden()),
               ("Ctrl+Return",lambda:tabs.currentWidget().features.new_child_tab()),
               ("Ctrl+Shift+Tab",lambda:strip.setCurrentIndex((strip.currentIndex()-1)%strip.count())),
               ("Alt+Up",lambda:tabs.currentWidget().go(tabs.currentWidget().path.parent)),
               ("Ctrl+I",lambda:tabs.currentWidget().toggleInspector()),
               ("Ctrl+F",lambda:tabs.currentWidget().toggleSearch()),
               ("Ctrl+Shift+P",lambda:tabs.currentWidget().toggleBars()),
               ("Alt+Left",lambda:tabs.currentWidget().step(-1)),
               ("Alt+Right",lambda:tabs.currentWidget().step(1))]:
    QShortcut(QKeySequence(key),win,activated=fn)
s=app.primaryScreen().availableGeometry()
win.resize(min(850,s.width()-38),min(540,s.height()-34))
win.show()
if len(sys.argv)>1 and sys.argv[1]=="--search":
    tabs.currentWidget().search.setText(sys.argv[2] if len(sys.argv)>2 else "")
    tabs.currentWidget().toggleSearch()
sys.exit(app.exec())
