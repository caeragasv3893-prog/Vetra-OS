"""Small XLSX editor: edit a bounded view, export a copy of the workbook."""
import re
from datetime import date, datetime, time
from PyQt6.QtCore import QObject, Qt, QSignalBlocker, pyqtSignal
from PyQt6.QtWidgets import QComboBox, QLineEdit, QTableWidget, QTableWidgetItem
from openpyxl import Workbook, load_workbook
from openpyxl.cell.cell import MergedCell
from openpyxl.utils import get_column_letter
from openpyxl.utils.exceptions import IllegalCharacterError


def cell_text(value):
    if value is None: return ""
    if isinstance(value, bool): return "VERDADEIRO" if value else "FALSO"
    if isinstance(value, (date, time)): return value.isoformat()
    return str(value)


def set_value(cell, text):
    # Editing text identifiers never silently turns 00012 into the number 12.
    if text == cell_text(cell.value): return False
    if text.startswith("'"):
        cell.value = text[1:]
        cell.data_type = "s"
    elif text == "": cell.value = None
    elif text.startswith("="): cell.value = text
    elif cell.data_type in ("s", "inlineStr"):
        cell.value = text
        cell.data_type = "s"
    elif text.upper() in ("VERDADEIRO", "FALSO", "TRUE", "FALSE"):
        cell.value = text.upper() in ("VERDADEIRO", "TRUE")
    elif isinstance(cell.value, (date, time)):
        try: cell.value = type(cell.value).fromisoformat(text)
        except ValueError: cell.value = text
    elif re.fullmatch(r"[+-]?(0|[1-9]\d{0,14})", text): cell.value = int(text)
    elif re.fullmatch(r"[+-]?(0|[1-9]\d*)[.,]\d+", text) and len(text)<=16:
        cell.value = float(text.replace(",", "."))
    else: cell.value = text
    return True


def tables():
    from __main__ import column, row, label, warn
    class Changes(QObject):
        edited = pyqtSignal()
    bar = row()
    sheet_combo = QComboBox()
    sheet_combo.setAccessibleName("Folha de cálculo")
    bar.addWidget(sheet_combo)
    location = label("A1","hint")
    location.setMinimumWidth(33);location.setAlignment(Qt.AlignmentFlag.AlignCenter)
    bar.addWidget(location)
    line = QLineEdit()
    line.setAccessibleName("Valor da célula")
    line.setPlaceholderText("Valor ou fórmula")
    bar.addWidget(line,1)
    grid = QTableWidget(150,26)
    grid.setObjectName("sheetCells")
    grid.setHorizontalHeaderLabels([get_column_letter(c) for c in range(1,27)])
    grid.verticalHeader().setDefaultSectionSize(27)
    grid.horizontalHeader().setDefaultSectionSize(94)
    grid.setAlternatingRowColors(False)
    grid.setStyleSheet("""
        QTableWidget#sheetCells {background:palette(base);color:palette(text);gridline-color:palette(alternate-base);border:1px solid transparent;border-radius:9px;}
        QTableWidget#sheetCells:focus {border-color:palette(highlight);}
        QMainWindow[vetraContrast="true"] QTableWidget#sheetCells {border-color:palette(window-text);}
        QTableWidget#sheetCells QHeaderView::section {background:palette(window);color:palette(placeholder-text);font-weight:550;padding:4px;
            border:0;border-bottom:1px solid palette(alternate-base);border-right:1px solid palette(alternate-base);}
    """)
    grid.setWordWrap(False)
    grid.setShowGrid(True)
    column.addWidget(grid,1)
    changes = Changes(grid)
    book = Workbook()
    book.active.title = "Folha 1"
    def active(): return book[sheet_combo.currentText()]
    def update_line(*_):
        r, c = grid.currentRow(), grid.currentColumn()
        if r<0 or c<0: return
        cell = active().cell(r+1,c+1)
        location.setText(f"{get_column_letter(c+1)}{r+1}")
        line.setText(cell_text(cell.value))
        line.setReadOnly(isinstance(cell,MergedCell))
    def display(*_):
        if not sheet_combo.currentText(): return
        with QSignalBlocker(grid):
            grid.clearContents()
            sheet=active()
            # Iterate only the visible cell range. Leave offscreen data, formulas,
            # widths, styles and untouched worksheets in the original workbook.
            for row_cells in sheet.iter_rows(min_row=1,max_row=min(150,sheet.max_row),
                                             min_col=1,max_col=min(26,sheet.max_column)):
                for cell in row_cells:
                    if cell.value is None and not isinstance(cell,MergedCell): continue
                    item=QTableWidgetItem(cell_text(cell.value))
                    if cell.value is not None:
                        font=grid.font()
                        font.setBold(bool(cell.font.bold));font.setItalic(bool(cell.font.italic));item.setFont(font)
                        if isinstance(cell.value,(int,float,date,time)) and not isinstance(cell.value,bool):
                            item.setTextAlignment(Qt.AlignmentFlag.AlignRight|Qt.AlignmentFlag.AlignVCenter)
                    if isinstance(cell,MergedCell): item.setFlags(item.flags() & ~Qt.ItemFlag.ItemIsEditable)
                    grid.setItem(cell.row-1,cell.column-1,item)
            grid.setCurrentCell(0,0)
        update_line()
    def change(item):
        cell=active().cell(item.row()+1,item.column()+1)
        if isinstance(cell,MergedCell): return
        previous=cell.value
        try:
            if len(item.text())>32767:raise ValueError("Uma célula XLSX admite até 32 767 caracteres.")
            if set_value(cell,item.text()): changes.edited.emit()
        except (ValueError,TypeError,IllegalCharacterError) as err:
            with QSignalBlocker(grid):item.setText(cell_text(previous))
            message="O conteúdo contém caracteres que o formato XLSX não permite." if isinstance(err,IllegalCharacterError) else err
            warn(message)
        update_line()
    def commit_line():
        if not line.isModified() or grid.currentRow()<0 or line.isReadOnly(): return
        line.setModified(False)
        grid.setItem(grid.currentRow(),grid.currentColumn(),QTableWidgetItem(line.text()))
    def enter():
        commit_line()
        grid.setFocus()
    def rebuild():
        visible=[s.title for s in book.worksheets if s.sheet_state=="visible"]
        with QSignalBlocker(sheet_combo):
            sheet_combo.clear()
            sheet_combo.addItems(visible)
            if book.active and book.active.title in visible:
                sheet_combo.setCurrentText(book.active.title)
        display()
    def read(path):
        nonlocal book
        candidate=load_workbook(path,data_only=False,keep_links=True)
        if not any(s.sheet_state=="visible" for s in candidate.worksheets):
            candidate.close()
            raise ValueError("Não existem folhas de cálculo visíveis.")
        previous,book=book,candidate
        try: rebuild()
        except Exception:
            book=previous; candidate.close(); rebuild(); raise
        previous.close()
    def save(path):
        commit_line()
        book.save(path)
    grid.itemChanged.connect(change)
    grid.currentCellChanged.connect(update_line)
    sheet_combo.currentIndexChanged.connect(display)
    line.textEdited.connect(lambda *_: changes.edited.emit())  # Warn even if the window closes before focus leaves.
    line.editingFinished.connect(commit_line)
    line.returnPressed.connect(enter)
    rebuild()
    return changes.edited,read,save
