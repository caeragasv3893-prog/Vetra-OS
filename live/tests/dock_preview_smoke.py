"""Native Qt regression: test opt-in live thumbnails without reading the X11 root."""
import os
import sys
import tempfile
from pathlib import Path
from unittest import mock
from time import monotonic

root = Path(__file__).resolve().parents[1]
sys.path.insert(0,str(root if (root / "dock_preview.py").is_file() else root / "root/usr/local/share/vetra"))
from PyQt6.QtCore import QEventLoop,QSize,Qt
from PyQt6.QtGui import QImage
from PyQt6.QtWidgets import QApplication,QWidget,QLabel,QLineEdit,QVBoxLayout
from dock_preview import serve_window,request_window,picture,endpoint,HEADER
from dock import DockItem,DockPeek

app=QApplication.instance() or QApplication(["dock-preview-smoke"])
app.still=True

def spin(pred, limit=1.5):
    until=monotonic()+limit
    while not pred() and monotonic()<until:
        app.processEvents(QEventLoop.ProcessEventsFlag.AllEvents,10)
    return bool(pred())

with tempfile.TemporaryDirectory() as runtime, mock.patch.dict(os.environ,XDG_RUNTIME_DIR=runtime):
    assert endpoint(0,123) is None
    os.chmod(runtime,0o755)
    assert endpoint(12,123) is None
    os.chmod(runtime,0o700)
    w=QWidget()
    w.setStyleSheet("QWidget {background:#ca1533;color:white;}")
    box=QVBoxLayout(w); box.addWidget(QLabel("Vetra preview source"))
    w.resize(520,320)
    serve_window(w); w.show()
    wid=int(w.winId())
    assert endpoint(wid,os.getpid()).startswith(runtime+os.sep)
    if "--without-ipc" not in sys.argv:
        assert spin(lambda:w._vetra_dock_previews.server.isListening()),w._vetra_dock_previews.server.errorString()
        recv=[]
        request_window(w,wid,os.getpid(),recv.append)
        assert spin(lambda:bool(recv)),"no thumbnail over private IPC"
        pix=recv[0]
        assert pix.size()==QSize(260,160),pix.size()
        c=pix.toImage().pixelColor(12,12)
        assert c.red()>170 and c.blue()<100,c.name()
        print("PASS: actual thumbnail received via local IPC")
    else:
        raw=picture(w)
        width,height=HEADER.unpack_from(raw)
        assert (width,height)==(260,160)
        image=QImage(raw[HEADER.size:],width,height,width*4,QImage.Format.Format_RGBA8888).copy()
        c=image.pixelColor(12,12)
        assert c.red()>170 and c.blue()<100,c.name()
        print("PASS: native widget rendered; host IPC deliberately not asserted")
    pw=QLineEdit(w); pw.setEchoMode(QLineEdit.EchoMode.Password); pw.show()
    assert picture(w) is None
    pw.hide()
    w.setProperty("vetraPrivatePreview",True)
    assert picture(w) is None
    w.setProperty("vetraPrivatePreview",False)
    class Panel(QWidget):
        active=0
        def peekRecords(self, anchor):
            return self.windows
        def hover(self,item):
            self.peek.schedule(item)
    panel=Panel()
    panel.windows=[]
    panel.resize(420,60); panel.show()
    anchor=DockItem("notes","Notas",lambda:None)
    anchor.setParent(panel); anchor.show()
    visited=[]
    peek=panel.peek=DockPeek(panel,visited.append)
    peek.pending=anchor;peek.present()
    assert peek.isVisible() and not peek.cards.count() and peek.title.text()=="Notas"
    panel.windows=[{"wid":n,"title":"Documento "+str(n),"pid":0,"key":"notes","viewable":False} for n in range(1,9)]
    peek.refresh()
    assert 1<=peek.cards.count()<=3
    assert peek.pager[1].isVisible()
    peek.turn(1)
    first=peek.cards.itemAt(0).widget()
    assert first.objectName().startswith("vetraDockWindow_")
    first.click()
    assert visited[0]>1 and not peek.isVisible() and peek.cards.count()==0
    w.hide()
    assert picture(w) is None
    print("PASS: private runtime + owner, privacy/hidden fallback, hover-only label, pagination and exact-window activation")
