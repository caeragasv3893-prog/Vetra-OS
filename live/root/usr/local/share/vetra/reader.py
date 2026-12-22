"""PDF reading desk. Qt renders at the current display scale and viewport size."""
from pathlib import Path
from PyQt6.QtCore import Qt, QModelIndex, QPointF, QSignalBlocker, QTimer
from PyQt6.QtGui import QKeySequence,QShortcut
from PyQt6.QtWidgets import QApplication,QComboBox,QFileDialog,QHBoxLayout,QLineEdit,QSpinBox,QWidget
from PyQt6.QtPdf import QPdfDocument,QPdfSearchModel
from PyQt6.QtPdfWidgets import QPdfView


def start():
    from __main__ import column,row,button,label,win,warn,shortcut,args,HOME
    import data
    from app_surfaces import apply_desk,Heading
    from page_index import Rail
    apply_desk(win);column.setContentsMargins(17,8,17,14);column.setSpacing(10)
    toolbar=row()
    heading=Heading("Documentos","Leitor de PDF");toolbar.addWidget(heading,1)
    view=QPdfView(win)
    view.setObjectName("pdfPaper")
    view.setPageMode(QPdfView.PageMode.MultiPage)
    view.setZoomMode(QPdfView.ZoomMode.FitToWidth)
    rail=Rail(win)
    nav=view.pageNavigator()
    document=None
    search=QPdfSearchModel(view)
    view.setSearchModel(search)
    current=-1
    def tool(title,mark,call):
        b=button("",call,mark);b.setObjectName("deskTool");b.setFixedSize(30,30)
        b.setToolTip(title); b.setAccessibleName(title)
        return b
    def go(n):
        if document and 0<=n<document.pageCount():
            nav.jump(n,QPointF(),0.0)
    prev=tool("Página anterior","back",lambda:go(nav.currentPage()-1))
    nxt=tool("Página seguinte","next",lambda:go(nav.currentPage()+1))
    controls=row()
    toggle=tool("Mostrar ou ocultar miniaturas","panel-right",lambda:rail.setVisible(not rail.isVisible()))
    controls.addWidget(toggle);controls.addWidget(prev)
    page=QSpinBox()
    page.setObjectName("pdfPage")
    page.setAccessibleName("Ir para a página")
    page.setKeyboardTracking(False)
    page.setRange(1,1)
    controls.addWidget(page)
    controls.addWidget(nxt)
    zoom=QComboBox()
    zoom.setObjectName("pdfZoom")
    zoom.setAccessibleName("Escala de leitura")
    zoom.addItems(("Largura","Página inteira","50%","75%","100%","125%","150%","200%"))
    def set_zoom(i):
        if i<2: view.setZoomMode((QPdfView.ZoomMode.FitToWidth,QPdfView.ZoomMode.FitInView)[i])
        else:
            view.setZoomMode(QPdfView.ZoomMode.Custom)
            view.setZoomFactor((.5,.75,1,1.25,1.5,2)[i-2])
    zoom.currentIndexChanged.connect(set_zoom)
    controls.addWidget(zoom);controls.addStretch()
    strip=QWidget()
    findbar=QHBoxLayout(strip); findbar.setContentsMargins(0,0,0,0)
    query=QLineEdit(); query.setObjectName("pdfQuery")
    query.setPlaceholderText("Procurar no documento"); query.setClearButtonEnabled(True)
    findbar.addWidget(query,1)
    result=label("","hint"); findbar.addWidget(result)
    def show_find():
        strip.show();query.setFocus();query.selectAll()
    def hide_find():
        strip.hide();query.clear();view.setFocus()
    def report(*_):
        n=search.rowCount(QModelIndex())
        result.setText((f"{current+1} de {n}" if 0<=current<n else f"{n} resultado"+("" if n==1 else "s")) if query.text() else "")
    def match(step):
        nonlocal current
        n=search.rowCount(QModelIndex())
        if not n: return
        current=((0 if step>0 else n-1) if current<0 else (current+step)%n)
        dest=search.resultAtIndex(current)
        nav.jump(dest)
        view.setCurrentSearchResultIndex(current)
        report()
    def changed(text):
        nonlocal current
        current=-1
        view.setCurrentSearchResultIndex(-1)
        search.setSearchString(text)
        report()
    query.textChanged.connect(changed)
    query.returnPressed.connect(lambda:match(1))
    search.rowsInserted.connect(report); search.modelReset.connect(report)
    for title,key,fn in [("Resultado anterior","back",lambda:match(-1)),("Resultado seguinte","next",lambda:match(1)),("Fechar pesquisa","close",hide_find)]:
        findbar.addWidget(tool(title,key,fn))
    close_search=QShortcut(QKeySequence("Esc"),strip,activated=hide_find)
    close_search.setContext(Qt.ShortcutContext.WidgetWithChildrenShortcut)
    controls.addWidget(tool("Pesquisar · Ctrl+F","search",show_find))
    open_button=button("Abrir",lambda:choose(),"folder",True);toolbar.addWidget(open_button)
    column.addWidget(strip);strip.hide()
    desk=row();desk.setSpacing(10);desk.addWidget(rail);desk.addWidget(view,1)
    column.setStretchFactor(desk,1)
    rail.clicked.connect(lambda index:go(index.row()))
    rail.activated.connect(lambda index:go(index.row()))
    finished=False
    def finish():
        nonlocal document,finished
        if finished:return True
        finished=True
        rail.finish()
        # Release consumers first. The view owns the active document; let Qt
        # tear down the view/rendering machinery before its child document.
        # Closing the document here would invalidate it before that teardown.
        view.setSearchModel(None)
        search.setDocument(None)
        view.setDocument(None)
        view.deleteLater()
        document=None
        return True
    win.on_close=finish
    # Application/session exit need not send a close event to the window.
    QApplication.instance().aboutToQuit.connect(finish)
    status=label("Abre um PDF para começar.","hint");column.addWidget(status)
    def sync(*_):
        total=document.pageCount() if document else 0
        n=max(0,nav.currentPage())
        with QSignalBlocker(page):
            page.setRange(1,max(1,total)); page.setValue(n+1);page.setSuffix(f" / {total}" if total else "")
        prev.setEnabled(n>0 and total>0);nxt.setEnabled(n+1<total)
        page.setEnabled(bool(total));rail.current(n)
    page.valueChanged.connect(lambda value:go(value-1))
    nav.currentPageChanged.connect(sync)
    def choose(path=None):
        nonlocal document,current
        if not path: path=QFileDialog.getOpenFileName(win,"Abrir PDF",str(HOME),"Documentos PDF (*.pdf);;Todos (*)")[0]
        if not path: return
        candidate=QPdfDocument(view)
        error=candidate.load(str(path))
        if error!=QPdfDocument.Error.None_ or candidate.pageCount()<1:
            candidate.close();candidate.deleteLater()
            warn("Não foi possível abrir o PDF. O documento anterior não foi fechado.")
            return
        old,document=document,candidate
        query.clear();current=-1
        search.setDocument(document);view.setDocument(document)
        if old: old.close();old.deleteLater()
        file=Path(path);rail.resetDocument(file,document.pageCount())
        go(0);sync()
        win.setWindowTitle("Documentos · "+file.name)
        heading.set(file.stem,f"PDF   ·   {document.pageCount()} página"+("" if document.pageCount()==1 else "s"))
        status.setText(file.name);status.hide()
        try:data.remember(file,"pdf")
        except OSError:pass
    shortcut("Ctrl+O",choose);shortcut("Ctrl+F",show_find)
    shortcut("F3",lambda:match(1));shortcut("Shift+F3",lambda:match(-1))
    shortcut("Ctrl+L",lambda:(page.setFocus(),page.selectAll()))
    shortcut("PgDown",lambda:go(nav.currentPage()+1));shortcut("PgUp",lambda:go(nav.currentPage()-1))
    sync()
    if args: QTimer.singleShot(0,lambda:choose(args[0]))
