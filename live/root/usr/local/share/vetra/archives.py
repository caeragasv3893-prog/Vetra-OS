"""Browse a ZIP and extract the whole archive or an explicit selection."""
from pathlib import Path
import zipfile
from PyQt6.QtCore import Qt,QLocale
from PyQt6.QtWidgets import QAbstractItemView,QFileDialog,QLineEdit,QTreeWidget,QTreeWidgetItem,QHeaderView
from data import HOME,pack,unpack,safely


def start():
    from __main__ import column,row,button,label,win,shortcut,args
    from art import icon
    from app_surfaces import apply_desk,Heading,text
    apply_desk(win);column.setContentsMargins(18,8,18,14);column.setSpacing(12)
    bar=row();headline=Heading("Arquivo","Gestão de ficheiros ZIP");bar.addWidget(headline,1)
    search=QLineEdit();search.setClearButtonEnabled(True);search.setObjectName("archiveSearch")
    search.setPlaceholderText("Filtrar por nome ou pasta");search.setAccessibleName("Filtrar conteúdo do arquivo")
    tree=QTreeWidget();tree.setObjectName("archiveContents")
    tree.setHeaderLabels(("Nome","Pasta","Tamanho"));tree.setRootIsDecorated(False)
    tree.setSelectionMode(QAbstractItemView.SelectionMode.ExtendedSelection)
    tree.header().setSectionResizeMode(0,QHeaderView.ResizeMode.Stretch)
    tree.header().setSectionResizeMode(1,QHeaderView.ResizeMode.Stretch)
    tree.header().setSectionResizeMode(2,QHeaderView.ResizeMode.ResizeToContents)
    tree.setIndentation(0);tree.setUniformRowHeights(True);tree.setAlternatingRowColors(False)
    tree.setSortingEnabled(False)
    column.addWidget(search);column.addWidget(tree,1)
    status=label("Abre um ZIP ou cria um a partir dos teus ficheiros.","hint");foot=row();foot.addWidget(status,1)
    current=None
    def load(path=None):
        nonlocal current
        if not path:path=QFileDialog.getOpenFileName(win,"Abrir arquivo",str(HOME),"Arquivos ZIP (*.zip);;Todos (*)")[0]
        if not path:return
        path=Path(path)
        with zipfile.ZipFile(path) as z:
            infos=z.infolist()
            if len(infos)>6000:raise ValueError("O arquivo excede 6000 entradas.")
            rows=[]
            for item in infos:
                member=Path(item.filename.rstrip("/"))
                entry=QTreeWidgetItem((member.name,"/ " if str(member.parent)=="." else str(member.parent),
                                       "—" if item.is_dir() else QLocale("pt_PT").formattedDataSize(item.file_size)))
                entry.setToolTip(0,item.filename)
                entry.setTextAlignment(2,Qt.AlignmentFlag.AlignRight|Qt.AlignmentFlag.AlignVCenter)
                entry.setData(0,Qt.ItemDataRole.UserRole,item.filename)
                entry.setIcon(0,icon("folder" if item.is_dir() else "notes"))
                rows.append(entry)
        tree.clear();tree.addTopLevelItems(rows);current=path;search.clear()
        win.setWindowTitle("Arquivo · "+path.name)
        size=QLocale("pt_PT").formattedDataSize(path.stat().st_size)
        headline.set(path.name,f"Arquivo ZIP   ·   {len(infos)} entradas   ·   {size}")
        filter_entries()
    def selected():
        return [r.data(0,Qt.ItemDataRole.UserRole) for r in tree.selectedItems() if not r.isHidden()]
    def filter_entries(*_):
        q=search.text().strip().casefold();visible=0
        for n in range(tree.topLevelItemCount()):
            r=tree.topLevelItem(n);matches=q in r.data(0,Qt.ItemDataRole.UserRole).casefold()
            r.setHidden(not matches)
            if matches:visible+=1
        status.setText(f"{visible} de {tree.topLevelItemCount()} entradas" if current else "Abre um ZIP ou cria um a partir dos teus ficheiros.")
        update_actions()
    def update_actions(*_):
        extract_all.setEnabled(bool(current and tree.topLevelItemCount()))
        only.setEnabled(bool(current and selected()))
    def create():
        names=QFileDialog.getOpenFileNames(win,"Comprimir ficheiros",str(HOME))[0]
        if names:load(pack([Path(p) for p in names]))
    def extract(subset=False):
        if not current:return
        choose=selected() if subset else None
        if subset and not choose:return
        directory=QFileDialog.getExistingDirectory(win,"Extrair para uma nova pasta dentro de…",str(current.parent))
        if not directory:return
        dest=unpack(current,Path(directory),choose)
        status.setText("Extraído · "+dest.name)
        status.setToolTip(str(dest))
    bar.addWidget(button("Abrir",lambda:safely(win,load),"folder"))
    bar.addWidget(button("Criar ZIP",lambda:safely(win,create),"add"))
    only=button("Extrair seleção",lambda:safely(win,lambda:extract(True)));foot.addWidget(only)
    extract_all=button("Extrair tudo",lambda:safely(win,extract),"archive",True);foot.addWidget(extract_all)
    tree.itemSelectionChanged.connect(update_actions);search.textChanged.connect(filter_entries)
    shortcut("Ctrl+O",lambda:safely(win,load));shortcut("Ctrl+F",lambda:(search.setFocus(),search.selectAll()))
    update_actions()
    if args:safely(win,lambda:load(args[0]))
