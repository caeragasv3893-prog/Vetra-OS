"""Read-only, native visual invariants. Run on a private X display, never a user's session."""
import os,sys,tempfile
from pathlib import Path
src=Path(__file__).resolve().parents[1]
src=src if (src/"shell.py").is_file() else src/"root/usr/local/share/vetra"
sys.path.insert(0,str(src))
with tempfile.TemporaryDirectory() as home:
    os.environ["HOME"]=home
    from PyQt6.QtCore import QRect,Qt
    from PyQt6.QtTest import QTest
    from PyQt6.QtWidgets import QToolButton
    import shell as s
    s.desk=s.Desktop(s.NAMES);s.desk.show();s.APP.still=True
    for width,height in ((1920,1200),(640,480)):
        screen=QRect(0,0,width,height)
        quick=s.Quick();quick.present(screen);QTest.qWait(120)
        media=next(w for w in quick.findChildren(QToolButton) if w.accessibleName()=="Abrir a biblioteca multimédia")
        pill=quick.network
        print(f"{width}×{height}: rede={pill.width()}×{pill.height()} media={media.width()}×{media.height()} painel={quick.geometry().getRect()}")
        # Difference two native renders to measure actual icon+caption ink, not
        # widget center or padded font metrics. Both sizes must stay within 1dp.
        from PyQt6.QtGui import QIcon
        original=media.icon(),media.text();ink=media.grab().toImage()
        media.setIcon(QIcon());media.setText("");blank=media.grab().toImage()
        media.setIcon(original[0]);media.setText(original[1])
        xs=[];ys=[]
        for y in range(ink.height()):
            for x in range(ink.width()):
                a,b=ink.pixelColor(x,y),blank.pixelColor(x,y)
                if max(abs(i-j) for i,j in zip(a.getRgb(),b.getRgb()))>64:
                    xs.append(x);ys.append(y)
        dpr=ink.devicePixelRatio()
        assert xs and abs(min(xs)+max(xs)+1-ink.width())<=2*dpr
        assert ys and abs(min(ys)+max(ys)+1-ink.height())<=2*dpr
        lines=sorted(set(ys));gap=max(b-a-1 for a,b in zip(lines,lines[1:]))
        assert 3*dpr<=gap<=9*dpr
        print("media ink", (min(xs),min(ys),max(xs),max(ys)), "gap",gap)
        assert 1.95<=pill.width()/pill.height()<=2.25
        assert .98<=media.width()/media.height()<=1.05
        assert quick.frameGeometry().top()>=34
        assert quick.frameGeometry().bottom()<height-s.Panel.dockMetrics(screen)[1]-4
        assert quick.tiles["dark"].width()==quick.tiles["dark"].height()
        quick.hide();quick.deleteLater();s.APP.processEvents()
    s.desk.close();print("VETRA_CONTROL_GEOMETRY_OK")
