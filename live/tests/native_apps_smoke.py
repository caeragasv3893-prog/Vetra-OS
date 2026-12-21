"""Real Qt native application smoke tests. Run in an isolated graphical session:
  xvfb-run -a python3 live/tests/native_apps_smoke.py --screenshots /tmp/vetra-app-shots
Requires the same PyQt6 multimedia/PDF, python-docx and openpyxl as the image.
Test data, preferences, clipboard history and user documents are never borrowed.
"""
import os,sys,runpy,zipfile,wave,traceback
from datetime import datetime
from pathlib import Path
from unittest.mock import patch
from PyQt6.QtCore import Qt,QTimer,QModelIndex
from PyQt6.QtWidgets import QApplication,QFileDialog,QMessageBox,QTableWidget,QComboBox,QSpinBox,QLineEdit,QTreeWidget,QListWidget,QPushButton,QLabel
from PyQt6.QtTest import QTest
from PyQt6.QtGui import QPdfWriter,QPainter
if "--case" not in sys.argv:
    import argparse, subprocess, tempfile
    parser=argparse.ArgumentParser()
    parser.add_argument("--screenshots",type=Path)
    options=parser.parse_args()
    tests=("tables","writer","pdf","archive","media")
    with tempfile.TemporaryDirectory(prefix="vetra-app-smoke-") as work:
        root=Path(work)
        home=root/"home";home.mkdir()
        run=root/"run";run.mkdir(mode=0o700)
        shots=options.screenshots.resolve() if options.screenshots else root/"screens"
        base=Path(__file__).resolve().parents[1]
        source=base if (base/"apps.py").is_file() else base/"root/usr/local/share/vetra"
        env=dict(os.environ, HOME=str(home),XDG_CACHE_HOME=str(root/"cache"),XDG_DATA_HOME=str(root/"data"),
                 XDG_CONFIG_HOME=str(root/"config"),XDG_RUNTIME_DIR=str(run),
                 VETRA_APP_TEST_HOME=str(home),VETRA_APP_SHOTS=str(shots),VETRA_SRC=str(source))
        for test in tests:
            subprocess.run([sys.executable,__file__,"--case",test],env=env,check=True,timeout=25)
    raise SystemExit(0)

src=Path(os.environ["VETRA_SRC"])
sys.path.insert(0,str(src))
mode=sys.argv[sys.argv.index("--case")+1]
here=Path(os.environ["VETRA_APP_TEST_HOME"]).resolve()
assert Path.home().resolve()==here
doc=here/"Documentos";doc.mkdir(exist_ok=True,parents=True)
shots=Path(os.environ["VETRA_APP_SHOTS"])
shots.mkdir(exist_ok=True,parents=True)
checked=[]

def check(test,name):
    assert test,name
    checked.append(name)

def click(w,text):
    next(b for b in w.findChildren(QPushButton) if b.text()==text).click()

def wait_until(fn):
    for _ in range(60):
        if fn():return True
        QTest.qWait(40)
    return bool(fn())

xlsx=doc/"Mapa.xlsx";path_pdf=doc/"Relatório.pdf";archive=doc/"Coleção.zip"
if mode=="tables":
    from openpyxl import Workbook
    from openpyxl.styles import Font
    wb=Workbook();s=wb.active;s.title="Inventário"
    s["A1"]="Código";s["B1"]="Designação";s["C1"]="Quantidade";s["D1"]="Total"
    s["A2"]="0012";s["B2"]="Caderno";s["C2"]=12;s["D2"]="=C2*2";s["A1"].font=Font(bold=True)
    s["J175"]="Fora da área";s["A4"]=datetime(2026,1,1,13);s.merge_cells("D5:E5")
    s=wb.create_sheet("Notas");s["A1"]="Segunda folha";s=wb.create_sheet("Oculta");s.sheet_state="hidden";s["A1"]="Preservado"
    wb.save(xlsx);before=xlsx.read_bytes()
elif mode=="archive":
    with zipfile.ZipFile(archive,"w") as z:
        z.writestr("Notas/","");z.writestr("Notas/Resumo.txt","Resumo.");z.writestr("Cores.csv","R,G,B")
elif mode=="media":
    for name in ("Ambiente","Abertura"):
        with wave.open(str(doc/(name+".wav")),"wb") as w:
            w.setparams((1,2,8000,0,'NONE',''));w.writeframes(bytes(8000*2*12))
elif mode=="writer":
    from docx import Document
    from docx.enum.text import WD_ALIGN_PARAGRAPH as Align
    f=Document();p=f.add_paragraph("Título ao centro");p.alignment=Align.CENTER;p=f.add_paragraph("Data à direita");p.alignment=Align.RIGHT
    f.save(doc/"Carta.docx")

def work(g):
    a=QApplication.instance()
    w=g['win'];w.raise_();w.activateWindow()
    QTest.qWait(180)
    if mode=="tables":
        from openpyxl import load_workbook
        grid=w.findChild(QTableWidget,"sheetCells")
        tabs=next(c for c in w.findChildren(QComboBox) if c.accessibleName()=="Folha de cálculo")
        check(tabs.count()==2 and grid.item(1,0).text()=="0012","visible worksheets / text ID")
        tabs.setCurrentText("Notas");check(grid.item(0,0).text()=="Segunda folha","worksheet switch")
        tabs.setCurrentText("Inventário");grid.setCurrentCell(1,2)
        formula=next(edit for edit in w.findChildren(QLineEdit) if edit.accessibleName()=="Valor da célula")
        formula.setFocus();formula.selectAll();QTest.keyClicks(formula,"14")
        check(not (grid.item(4,4).flags() & Qt.ItemFlag.ItemIsEditable),"merged-cell guard")
        with patch.object(QFileDialog,"getSaveFileName",return_value=("","")):click(w,"Exportar XLSX")
        check(xlsx.read_bytes()==before,"cancel retains input")
        out=doc/"Cópia.xlsx"
        with patch.object(QFileDialog,"getSaveFileName",return_value=(str(out),"")):click(w,"Exportar XLSX")
        wb=load_workbook(out);s=wb["Inventário"]
        check(s["A2"].value=="0012" and s["A2"].data_type=="s","string identifier on disk")
        check(s["C2"].value==14 and isinstance(s["C2"].value,int),"typed edit exported")
        check(s["D2"].value=="=C2*2" and s["A1"].font.bold and isinstance(s["A4"].value,datetime),"formula/style/date retained")
        check(s["J175"].value=="Fora da área" and wb["Oculta"].sheet_state=="hidden" and wb["Oculta"]["A1"].value=="Preservado","offscreen/hidden data retained")
        check(xlsx.read_bytes()==before,"original workbook byte-identical")
    elif mode=="writer":
        from docx import Document
        out=doc/"Edição.docx"
        with patch.object(QFileDialog,"getSaveFileName",return_value=(str(out),"")):click(w,"Exportar DOCX")
        check([p.alignment for p in Document(out).paragraphs]==[1,2],"DOCX alignment preserved")
    elif mode=="pdf":
        from PyQt6.QtCore import QPointF
        from PyQt6.QtPdfWidgets import QPdfView
        from PyQt6.QtPdf import QPdfSearchModel
        writer=QPdfWriter(str(path_pdf));writer.setResolution(96);paint=QPainter(writer)
        for i,words in enumerate(("Relatório do laboratório","Os materiais do Vetra","Vetra na oficina")):
            if i:writer.newPage()
            f=paint.font();f.setPointSize(32);paint.setFont(f)
            paint.drawText(QPointF(64,100),words)
        paint.end();del writer
        with patch.object(QFileDialog,"getOpenFileName",return_value=(str(path_pdf),"")):click(w,"Abrir")
        view=w.findChild(QPdfView,"pdfPaper");page=w.findChild(QSpinBox,"pdfPage")
        check(view.document().pageCount()==3 and page.maximum()==3,"real PDF rendered with 3 pages")
        from page_index import Rail
        rail=w.findChild(Rail,"pdfRail")
        check(rail is not None and wait_until(lambda:len(rail.cache)==3),"three asynchronous PDF thumbnails rendered")
        index=rail.dataModel.index(1,0);rail.scrollTo(index);QTest.qWait(30)
        QTest.mouseClick(rail.viewport(),Qt.MouseButton.LeftButton,pos=rail.visualRect(index).center())
        check(wait_until(lambda:view.pageNavigator().currentPage()==1),"thumbnail navigates actual PDF")
        page.setValue(1)
        page.setValue(2);check(wait_until(lambda:view.pageNavigator().currentPage()==1),"goto page")
        zoom=w.findChild(QComboBox,"pdfZoom");zoom.setCurrentText("125%")
        check(view.zoomFactor()==1.25,"native PDF zoom")
        search=w.findChild(QLineEdit,"pdfQuery");QTest.keyClick(w,Qt.Key.Key_F,Qt.KeyboardModifier.ControlModifier)
        search.setText("Vetra");model=view.searchModel()
        check(wait_until(lambda:model.rowCount(QModelIndex())==2),"two indexed PDF matches")
        QTest.keyClick(search,Qt.Key.Key_Return)
        check(wait_until(lambda:view.currentSearchResultIndex()==0 and view.pageNavigator().currentPage()==1),"first match navigation")
        QTest.keyClick(search,Qt.Key.Key_F3)
        check(wait_until(lambda:view.currentSearchResultIndex()==1 and view.pageNavigator().currentPage()==2),"second match navigation")
        with patch.object(QFileDialog,"getOpenFileName",return_value=(str(doc/"ausente.pdf"),"")),patch.object(QMessageBox,"warning",return_value=QMessageBox.StandardButton.Ok):click(w,"Abrir")
        check(view.document().pageCount()==3,"failed open preserves valid PDF")
    elif mode=="archive":
        tree=w.findChild(QTreeWidget,"archiveContents");search=w.findChild(QLineEdit,"archiveSearch")
        check(tree.topLevelItemCount()==3,"actual ZIP entries")
        search.setText("Notas");check(tree.topLevelItem(2).isHidden(),"filter by path")
        tree.topLevelItem(0).setSelected(True)
        with patch.object(QFileDialog,"getExistingDirectory",return_value=""):click(w,"Extrair seleção")
        check(not (doc/"Coleção").exists(),"cancel writes nothing")
        with patch.object(QFileDialog,"getExistingDirectory",return_value=str(doc)):click(w,"Extrair seleção")
        check((doc/"Coleção/Notas/Resumo.txt").read_text()=="Resumo." and not (doc/"Coleção/Cores.csv").exists(),"folder selection extracts only descendants")
        with patch.object(QFileDialog,"getExistingDirectory",return_value=str(doc)):click(w,"Extrair tudo")
        check((doc/"Coleção (2)/Cores.csv").read_text()=="R,G,B","extract all keeps first extraction")
    elif mode=="media":
        from PyQt6.QtMultimedia import QMediaPlayer,QAudioOutput
        queue=w.findChild(QListWidget,"mediaQueue");player=w.findChild(QMediaPlayer)
        check(queue.count()==2 and queue.currentRow()==0,"two real local tracks queued")
        check(wait_until(lambda:player.duration()>0),"WAV decoded with duration")
        queue.setCurrentRow(1);check(player.source().toLocalFile().endswith("Abertura.wav"),"next source switched")
        check(wait_until(lambda:player.duration()>0 and player.isSeekable()),"second WAV seekable")
        q=w.findChild(__import__('PyQt6.QtWidgets',fromlist=['QSlider']).QSlider,"mediaSeek");q.setValue(2)
        check(wait_until(lambda:player.position()>=1900),"seek moved player position")
        volume=w.findChild(type(q),"mediaVolume");volume.setValue(35)
        check(abs(player.audioOutput().volume()-.35)<.01,"volume applied to audio output")
        QTest.keyClick(w,Qt.Key.Key_Space);check(player.playbackState()==QMediaPlayer.PlaybackState.PausedState,"pause with Space")
    QTest.qWait(100);w.grab().save(str(shots/(mode+".png")))
    print("PASS",mode,len(checked),"; ".join(checked),flush=True)

original=QApplication.exec
def dispatch():
    g=sys._getframe(1).f_globals
    def callback():
        try:work(g);QApplication.instance().exit(0)
        except BaseException:traceback.print_exc();QApplication.instance().exit(1)
    QTimer.singleShot(100,callback)
    QTimer.singleShot(12000,lambda:QApplication.instance().exit(124))
    return original()
QApplication.exec=staticmethod(dispatch)
files={"tables":[xlsx],"writer":[doc/"Carta.docx"],"archive":[archive],"pdf":[],"media":[doc/"Ambiente.wav",doc/"Abertura.wav"]}
sys.argv=[str(src/"apps.py"),mode,*map(str,files[mode])]
runpy.run_path(sys.argv[0],run_name="__main__")
