"""Lightweight document tools. Exports never silently overwrite the imported file."""
from pathlib import Path
import tempfile
import os
from PyQt6.QtCore import Qt
from PyQt6.QtGui import QFont,QTextCharFormat
from PyQt6.QtWidgets import (QTextEdit,QTableWidget,QTableWidgetItem,QFileDialog,QLabel,
    QLineEdit,QMessageBox,QHeaderView,QSpinBox,QListWidget,QVBoxLayout,QWidget)
from __main__ import column,win,name,args,button,label,row,warn,shortcut
from data import HOME,notify,preserve,remember

def writer():
    bar=row()
    edit=QTextEdit()
    edit.setStyleSheet("font:12pt 'Noto Sans';padding:25px;border:1px solid #aeb8c9;")
    edit.setAcceptRichText(False)
    column.addWidget(edit,1)
    def bold(): edit.setFontWeight(QFont.Weight.Normal if edit.fontWeight()>500 else QFont.Weight.Bold)
    for title,fn in [("Negrito",bold),("Itálico",lambda:edit.setFontItalic(not edit.fontItalic())),
                     ("Sublinhado",lambda:edit.setFontUnderline(not edit.fontUnderline())),
                     ("Centrar",lambda:edit.setAlignment(Qt.AlignmentFlag.AlignCenter)),
                     ("Esquerda",lambda:edit.setAlignment(Qt.AlignmentFlag.AlignLeft))]:
        bar.addWidget(button(title,fn))
    size=QSpinBox()
    size.setRange(8,80)
    size.setValue(12)
    size.valueChanged.connect(lambda n:edit.setFontPointSize(float(n)))
    bar.addWidget(size)
    bar.addStretch()
    shortcut("Ctrl+B",bold)
    def read(path):
        from docx import Document
        doc=Document(path)
        edit.clear()
        c=edit.textCursor()
        for i,p in enumerate(doc.paragraphs):
            if i: c.insertBlock()
            for r in p.runs:
                fmt=QTextCharFormat()
                fmt.setFontWeight(QFont.Weight.Bold if r.bold else QFont.Weight.Normal)
                fmt.setFontItalic(bool(r.italic))
                fmt.setFontUnderline(bool(r.underline))
                if r.font.size: fmt.setFontPointSize(r.font.size.pt)
                c.insertText(r.text,fmt)
    def save(path):
        from docx import Document
        from docx.shared import Pt
        doc=Document()
        block=edit.document().begin()
        while block.isValid():
            p=doc.add_paragraph()
            if block.blockFormat().alignment() & Qt.AlignmentFlag.AlignHCenter: p.alignment=1
            it=block.begin()
            while not it.atEnd():
                f=it.fragment()
                if f.isValid():
                    r=p.add_run(f.text())
                    fmt=f.charFormat()
                    r.bold=fmt.fontWeight()>500
                    r.italic=fmt.fontItalic()
                    r.underline=fmt.fontUnderline()
                    r.font.size=Pt(fmt.fontPointSize() or 12)
                it+=1
            block=block.next()
        doc.save(path)
    return edit.textChanged,read,save

def tables():
    grid=QTableWidget(150,26)
    grid.setHorizontalHeaderLabels(list("ABCDEFGHIJKLMNOPQRSTUVWXYZ"))
    line=QLineEdit()
    line.setPlaceholderText("Valor ou fórmula para exportar")
    column.addWidget(line)
    column.addWidget(grid,1)
    grid.currentCellChanged.connect(lambda r,c,*_:line.setText(grid.item(r,c).text() if grid.item(r,c) else ""))
    def enter():
        if grid.currentRow()>=0: grid.setItem(grid.currentRow(),grid.currentColumn(),QTableWidgetItem(line.text()))
    line.returnPressed.connect(enter)
    def read(path):
        import openpyxl
        book=openpyxl.load_workbook(path,read_only=True)
        try:
            sheet=book.active
            if (sheet.max_row or 0)>150 or (sheet.max_column or 0)>26:
                raise ValueError("A primeira folha excede 150 linhas ou 26 colunas.")
            grid.clearContents()
            for r,values in enumerate(sheet.iter_rows(max_row=150,max_col=26,values_only=True)):
                for c,v in enumerate(values):
                    if v is not None: grid.setItem(r,c,QTableWidgetItem(str(v)))
        finally: book.close()
    def save(path):
        from openpyxl import Workbook
        book=Workbook()
        sheet=book.active
        for r in range(grid.rowCount()):
            for c in range(grid.columnCount()):
                cell=grid.item(r,c)
                if cell and cell.text():
                    v=cell.text()
                    try: v=float(v.replace(",","."))
                    except ValueError: pass
                    sheet.cell(r+1,c+1,v)
        book.save(path)
    return grid.itemChanged,read,save

def slides():
    from PyQt6.QtCore import QObject,pyqtSignal
    class Changes(QObject):
        edited=pyqtSignal()
    changes=Changes(win)
    left=row()
    nav=QListWidget()
    nav.setFixedWidth(160)
    left.addWidget(nav)
    body=QVBoxLayout()
    left.addLayout(body,1)
    title=QLineEdit()
    title.setPlaceholderText("Título do diapositivo")
    title.setStyleSheet("font-size:21pt;padding:14px;")
    text=QTextEdit()
    text.setPlaceholderText("Texto")
    text.setStyleSheet("font-size:15pt;padding:16px;")
    body.addWidget(title)
    body.addWidget(text)
    slides=[["",""]]
    def pick(i):
        if i<0: return
        title.blockSignals(True)
        text.blockSignals(True)
        title.setText(slides[i][0])
        text.setPlainText(slides[i][1])
        title.blockSignals(False)
        text.blockSignals(False)
    def update():
        i=nav.currentRow()
        if i<0: return
        slides[i]=[title.text(),text.toPlainText()]
        nav.item(i).setText(str(i+1)+"   "+(title.text() or "Sem título"))
        changes.edited.emit()
    def refresh(i):
        nav.clear()
        nav.addItems([str(j+1)+"   "+(s[0] or "Sem título") for j,s in enumerate(slides)])
        nav.setCurrentRow(i)
    def add():
        slides.append(["",""])
        refresh(len(slides)-1)
        changes.edited.emit()
    def remove():
        if len(slides)>1:
            slides.pop(nav.currentRow())
            refresh(0)
            changes.edited.emit()
    nav.currentRowChanged.connect(pick)
    title.textChanged.connect(update)
    text.textChanged.connect(update)
    refresh(0)
    controls=row()
    controls.addWidget(button("Adicionar diapositivo",add,"add"))
    controls.addWidget(button("Remover",remove,"trash"))
    def read(path):
        from pptx import Presentation
        incoming=[]
        for slide in Presentation(path).slides:
            fields=[s.text for s in slide.shapes if s.has_text_frame]
            incoming.append([fields[0] if fields else "","\n".join(fields[1:])])
        slides[:]=incoming or [["",""]]
        refresh(0)
    def save(path):
        from pptx import Presentation
        doc=Presentation()
        for header,content in slides:
            slide=doc.slides.add_slide(doc.slide_layouts[1])
            slide.shapes.title.text=header
            slide.placeholders[1].text=content
        doc.save(path)
    return changes.edited,read,save

def office():
    ext={"tables":"xlsx","slides":"pptx","writer":"docx"}[name]
    menu=row()
    signal,read,write={"tables":tables,"slides":slides,"writer":writer}[name]()
    dirty=False
    source=None
    status=label({"tables":"Primeira folha · 150 × 26 · As fórmulas são calculadas num leitor compatível.",
                  "writer":"DOCX · Texto e formatação básica. Imagens e tabelas não são importadas.",
                  "slides":"PPTX · Título e corpo de texto. O desenho original não é importado."}[name])
    column.addWidget(status)
    def mark(*_):
        nonlocal dirty
        dirty=True
    signal.connect(mark)
    def save():
        nonlocal dirty
        dest=QFileDialog.getSaveFileName(win,"Exportar cópia",str(HOME/"Documentos"/("Novo."+ext)),f"{ext.upper()} (*.{ext})")[0]
        if not dest: return False
        path=Path(dest).with_suffix("."+ext)
        if path.resolve()==source:
            warn("Escolhe outro nome para preservar o original.")
            return False
        if path.exists() and path!=Path(dest):
            warn("Já existe um ficheiro com essa extensão.")
            return False
        tmp=None
        try:
            with tempfile.NamedTemporaryFile(dir=path.parent,suffix="."+ext,delete=False) as f: tmp=Path(f.name)
            write(tmp)
            preserve(path)
            os.replace(tmp,path)
            dirty=False
            notify("Exportado · "+path.name)
            remember(path,name)
            return True
        except Exception as exc:
            warn(exc)
            return False
        finally:
            if tmp: tmp.unlink(missing_ok=True)
    def allow():
        if not dirty: return True
        q=QMessageBox(QMessageBox.Icon.Question,"Documento","Exportar as alterações?",parent=win)
        yes=q.addButton("Exportar",QMessageBox.ButtonRole.AcceptRole)
        no=q.addButton("Descartar",QMessageBox.ButtonRole.DestructiveRole)
        q.addButton("Cancelar",QMessageBox.ButtonRole.RejectRole)
        q.exec()
        return q.clickedButton()==no or (q.clickedButton()==yes and save())
    def load(file=None):
        nonlocal dirty,source
        if not allow(): return
        file=file or QFileDialog.getOpenFileName(win,"Abrir documento",str(HOME),f"{ext.upper()} (*.{ext})")[0]
        if not file: return
        try:
            import zipfile
            with zipfile.ZipFile(file) as z:
                if sum(i.file_size for i in z.infolist())>80000000: raise ValueError("Documento demasiado grande.")
            read(file)
            dirty=False
            source=Path(file).resolve()
            win.caption.title.setText(source.name)
            remember(source,name)
        except Exception as exc: warn(exc)
    menu.addWidget(button("Abrir",load,"folder"))
    menu.addStretch()
    menu.addWidget(button("Exportar "+ext.upper(),save,primary=True))
    shortcut("Ctrl+O",load)
    shortcut("Ctrl+S",save)
    win.on_close=allow
    if args: load(args[0])
