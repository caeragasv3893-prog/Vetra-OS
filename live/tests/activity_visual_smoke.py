"""Renderer and action geometry test on private test content; not an IPC or guest test."""
import os,sys,tempfile
from pathlib import Path
src=Path(__file__).resolve().parents[1]/"root/usr/local/share/vetra";sys.path.insert(0,str(src))
from PyQt6.QtCore import Qt,QPoint
from PyQt6.QtGui import QPixmap,QImage
from PyQt6.QtWidgets import QApplication
from PyQt6.QtTest import QTest
out=Path(sys.argv[1]) if len(sys.argv)>1 else None
with tempfile.TemporaryDirectory() as home:
    os.environ["HOME"]=home
    from notifications import NotificationCenter
    from inbox import local
    from window import Window,STYLE
    from switcher import Switcher
    from dock_preview import picture,HEADER
    from data import modify
    import theme
    app=QApplication(["vetra-test-capture"]);theme.apply(app,STYLE)
    db=local()
    for title,body in (("Render finalizado","prova.png"),("Documento guardado","Design semanal.txt"),("Arquivo restaurado","Ficheiros do projeto")):db.post("Ficheiros",title,body)
    w=Window("Sonda privada de teste","notes",660,550)
    c=NotificationCenter(w);w.content(c);w.show();app.processEvents()
    for mode in ("Noite","Pérola"):
        modify(theme=mode,still=True);app.refresh_theme();c.refresh(True)
        for width in (430,565,760):
            w.resize(width,430);app.processEvents();c.list.setFocus();QTest.keyClick(c.list,Qt.Key.Key_Down);app.processEvents()
            for b in (c.read,c.remove):
                pt=b.mapTo(c.list.viewport(),b.rect().center());assert b.isVisible() and c.list.viewport().rect().contains(pt),(mode,width,b.text(),pt)
                assert c.list.visualItemRect(c.list.currentItem()).contains(pt),(mode,width,"context action doesn't belong to the selected row")
            old=c.list.count();QTest.mouseClick(c.remove,Qt.MouseButton.LeftButton)
            assert c.list.count()==old-1;db.post("Ficheiros","Documento guardado","Edição local.txt");c.refresh(True)
    modify(theme="Noite",still=True);app.refresh_theme();c.refresh(True);app.processEvents()
    # Use the real owning QWidget's renderer; transport intentionally not asserted here.
    raw=picture(w);assert raw; x,y=HEADER.unpack_from(raw)
    pix=QPixmap.fromImage(QImage(raw[HEADER.size:],x,y,x*4,QImage.Format.Format_RGBA8888).copy())
    s=Switcher(None,None,None);s.members=[1,2,3];s.pageids=tuple(s.members);s.selected=1;s.markerTarget=0;s.marker=0
    s.meta={1:("Sonda de teste","notes","Trabalho",False),2:("Ficheiros · Documentos","files","Trabalho",False),3:("Notas · Caderno de projeto.txt","notes","Pessoal",True)}
    s.fit();s.show();app.processEvents();compact=s.width();assert not s.hasPreview
    s.images[1]=pix;s.fit();s.update();app.processEvents()
    assert s.hasPreview and s.width()>compact and not s.grab().isNull()
    if out:assert s.grab().save(str(out/"alt-tab-preview-renderer.png"))
    s.selected=3;s.fit();app.processEvents();assert not s.hasPreview and s.width()==compact
    print("PASS: native preview renderer + actual owner pixels, fallback for minimized; scoped contextual actions 430/565/760, light and dark")
