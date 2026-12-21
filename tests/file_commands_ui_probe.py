"""Drive the actual file page, the native Qt clipboard and its worker queue in a fresh HOME."""
import os,sys,runpy,tempfile,time,traceback
from pathlib import Path
# Always allocate our own home, even if the caller runs this file directly.
disposable=tempfile.TemporaryDirectory(prefix="vetra-file-ui-")
temp_home=Path(disposable.name)
os.environ.update(HOME=str(temp_home),XDG_RUNTIME_DIR=str(temp_home/"runtime"),
                  XDG_CONFIG_HOME=str(temp_home/"config"),XDG_DATA_HOME=str(temp_home/"data"),
                  XDG_CACHE_HOME=str(temp_home/"cache"))
(temp_home/"runtime").mkdir(mode=0o700)
from PyQt6.QtWidgets import QApplication,QInputDialog,QMessageBox
from PyQt6.QtGui import QClipboard
from PyQt6.QtCore import QTimer,QMimeData,QUrl,QItemSelectionModel
from PyQt6.QtTest import QTest
from unittest.mock import patch
ROOT=Path(os.environ["VETRA_SRC"]) if os.environ.get("VETRA_SRC") else Path(__file__).resolve().parents[1]/"live/root/usr/local/share/vetra"
sys.path.insert(0,str(ROOT));real_exec=QApplication.exec;errors=[]
home=Path.home()
a=home/"Projetos"; a.mkdir();b=home/"Entregas";b.mkdir()
f=a/"rã azul.txt";f.write_text("qa scratch only");(b/f.name).write_text("different")
def wait(pred):
    for _ in range(250):
        if pred():return
        QTest.qWait(8)
    raise AssertionError("Operação nativa excedeu o tempo")
def run():
    from file_jobs import queue
    import data
    app=QApplication.instance()
    page=next(x for x in app.allWidgets() if x.__class__.__name__=="Page")
    def select(path):
        idx=lambda:page.filter.mapFromSource(page.fs.index(str(path)))
        wait(lambda:idx().isValid())
        view=page.views[0];view.setCurrentIndex(idx())
        view.selectionModel().select(idx(),QItemSelectionModel.SelectionFlag.ClearAndSelect|QItemSelectionModel.SelectionFlag.Rows)
        assert page.selected()==[path],page.selected()
    def action(op):page.perform(op);wait(lambda:queue().job is None)
    select(f);action("zip")
    import zipfile
    packed=a/"rã azul.zip"
    with zipfile.ZipFile(packed) as archive:assert archive.read(f.name)==b"qa scratch only"
    action("undo");assert not packed.exists()
    select(f);action("copy")
    assert bytes(app.clipboard().mimeData().data("x-special/gnome-copied-files")).startswith(b"copy\nfile:///")
    page.go(b);action("paste");kept=b/"rã azul (2).txt";assert kept.read_text()=="qa scratch only"
    assert (b/f.name).read_text()=="different";assert page.can_undo() and "cópia" in page.undo_label()
    select(kept);action("duplicate");four=b/"rã azul (2) (2).txt";assert four.exists()
    action("undo");assert not four.exists() and data.recycled()
    x=Path(data.restore(next(r for _,src,r in data.recycled() if src==four)));assert x==four and x.is_file()
    select(x);action("cut");page.go(a);action("paste");new=a/x.name;assert not x.exists() and new.exists()
    assert data.clip_items()==([],False)
    with patch.object(QInputDialog,"getText",return_value=("final.txt",True)):
        select(new);action("rename")
    renamed=a/"final.txt";assert renamed.exists() and not new.exists()
    action("undo");assert new.exists() and not renamed.exists()
    select(new);action("trash");assert not new.exists();action("undo");assert new.exists()
    with patch.object(QInputDialog,"getText",return_value=("Testes",True)):action("new")
    assert (a/"Testes").is_dir()
    alien=QMimeData();alien.setData("x-special/gnome-copied-files",b"copy\n"+bytes(QUrl.fromLocalFile(str(f)).toEncoded()));app.clipboard().setMimeData(alien)
    assert data.clip_items()==([f],False)
    foreign=QMimeData();foreign.setUrls([QUrl("https://example.invalid/no-file")]);app.clipboard().setMimeData(foreign)
    try:data.clip_items()
    except ValueError:pass
    else:raise AssertionError("remote URL accepted")
    print("VETRA_FILES_NATIVE_OPS_OK: real Page + filesystem + clipboard; ZIP/undo, copy/paste conflicts, duplicate, 3 further undos, trash/restore, rename, cut+paste, create, foreign formats.",flush=True)
def mainloop():
    def test():
        try:
            with patch.object(QMessageBox,"warning",side_effect=lambda *v:(_ for _ in ()).throw(AssertionError(v[-1]))):run()
        except BaseException:errors.append(traceback.format_exc());print(errors[-1],file=sys.stderr,flush=True)
        QApplication.instance().quit()
    QTimer.singleShot(180,test)
    value=real_exec()
    return int(bool(errors)) or value
QApplication.exec=staticmethod(mainloop)
sys.argv=["files.py",str(a)]
runpy.run_path(str(ROOT/"files.py"),run_name="__main__")
