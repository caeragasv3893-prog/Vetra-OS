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
    edit.setStyleSheet("QTextEdit {font-size:12pt;background:palette(base);color:palette(text);padding:24px;border:1px solid transparent;border-radius:11px;} QTextEdit:focus {border-color:palette(highlight);} QMainWindow[vetraContrast=true] QTextEdit {border-color:palette(window-text);}")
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
            from docx.enum.text import WD_ALIGN_PARAGRAPH as Align
            fmt=c.blockFormat()
            alignment={Align.CENTER:Qt.AlignmentFlag.AlignHCenter, Align.RIGHT:Qt.AlignmentFlag.AlignRight,
                       Align.JUSTIFY:Qt.AlignmentFlag.AlignJustify}.get(p.alignment,Qt.AlignmentFlag.AlignLeft)
            fmt.setAlignment(alignment)
            c.setBlockFormat(fmt)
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
            alignment=block.blockFormat().alignment()
            if alignment & Qt.AlignmentFlag.AlignHCenter: p.alignment=1
            elif alignment & Qt.AlignmentFlag.AlignRight: p.alignment=2
            elif alignment & Qt.AlignmentFlag.AlignJustify: p.alignment=3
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
    from sheets import tables as build
    return build()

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
    from app_surfaces import apply_desk,Heading
    apply_desk(win);column.setContentsMargins(18,8,18,14);column.setSpacing(10)
    menu=row()
    category={"tables":"Livro de cálculo","slides":"Apresentação","writer":"Documento de texto"}[name]
    heading=Heading("Sem título",category+"   ·   "+ext.upper());menu.addWidget(heading,1)
    signal,read,write={"tables":tables,"slides":slides,"writer":writer}[name]()
    dirty=False
    source=None
    status=label({"tables":"Edita até A1:Z150 por folha. A cópia mantém as outras células. As fórmulas são calculadas num leitor compatível.",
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
            try:
                notify("Exportado · "+path.name)
                remember(path,name)
            except OSError: pass  # The document itself has already been saved.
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
        cancel=q.addButton("Cancelar",QMessageBox.ButtonRole.RejectRole)
        q.setDefaultButton(cancel)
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
            heading.set(source.stem,category+"   ·   "+ext.upper())
            win.setWindowTitle({"tables":"Tabelas","slides":"Slides","writer":"Escrever"}[name]+" · "+source.name)
            remember(source,name)
        except Exception as exc: warn(exc)
    menu.addWidget(button("Abrir",load,"folder"))
    menu.addWidget(button("Exportar "+ext.upper(),save,primary=True))
    shortcut("Ctrl+O",load)
    shortcut("Ctrl+S",save)
    win.on_close=allow
    if args: load(args[0])
