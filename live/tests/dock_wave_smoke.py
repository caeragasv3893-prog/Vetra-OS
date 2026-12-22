"""Actual native Vetra shell + native pointer. Only an isolated synthetic X11 display."""
import os,sys,runpy,subprocess,traceback
from pathlib import Path
assert os.environ.get("VETRA_DISPOSABLE_X11_TEST")=="1"
from PyQt6.QtCore import QPoint,QTimer
from PyQt6.QtWidgets import QApplication
from PyQt6.QtTest import QTest
from Xlib import X,Xatom,display
from PIL import Image,ImageDraw
out=Path(os.environ["VETRA_GLASS_EVIDENCE"]);out.mkdir(parents=True,exist_ok=True)
d=display.Display();root=d.screen().root;cols,rows=d.screen().width_in_pixels,d.screen().height_in_pixels
os.environ["PYTHONDONTWRITEBYTECODE"]="1"
def move(x,y):
    root.warp_pointer(int(x),int(y));d.flush()
def wait(pred,timeout=3900):
    for _ in range(timeout//25):
        if pred():return
        QTest.qWait(25)
    raise AssertionError(str(pred))
def screenshot():
    raw=root.get_image(0,0,cols,rows,X.ZPixmap,0xffffffff)
    return Image.frombytes("RGB",(cols,rows),raw.data,"raw","BGRX")
def insets():return tuple(root.get_full_property(d.intern_atom("_VETRA_PANEL_INSETS"),Xatom.CARDINAL).value)
def names():return subprocess.run(["wmctrl","-lx"],check=True,capture_output=True,text=True).stdout
def qa():
    try:
        p=next(x for x in QApplication.topLevelWidgets() if x.accessibleName()=="Dock de aplicações")
        q=p.wave;bt=q.items;k=next(i for i,b in enumerate(bt) if b.key=="photos");s=q.slot
        yy=q.base.center().y();x0=q.base.left()+q.starts[k]+s/2
        cen=lambda b:b.mapToGlobal(QPoint(b.width()//2,b.height()//2))
        def sizes():return [round(b.dockInk.width(),1) for b in bt]
        def point_ink(b):return b.dockInk.translated(b.mapToGlobal(QPoint()).x(), b.mapToGlobal(QPoint()).y()).toAlignedRect()
        def crop(im,b):
            r=point_ink(b);return im.crop((r.x(),r.y(),r.x()+r.width(),r.y()+r.height()))
        def chroma(im):
            px=im.load();xy=[(x,y) for x in range(im.width) for y in range(im.height) if max(px[x,y])-min(px[x,y])>88]
            return (max(x for x,y in xy)-min(x for x,y in xy)+1,max(y for x,y in xy)-min(y for x,y in xy)+1)
        move(7,rows//2);QTest.qWait(650);assert q.strength==0
        base=sizes();win=q.base;work=insets()
        left=q.base.left()+q.starts[k-1]+s/2;right=q.base.left()+q.starts[k+1]+s/2
        aimg=screenshot();r0=chroma(crop(aimg,bt[k]));seq=[aimg]
        move(x0,yy);steps=[]
        for _ in range(12):QTest.qWait(14);steps.append(sizes()[k])
        wait(lambda:q.strength==1 and not q.timer.isActive())
        peak=sizes();bimg=screenshot();r1=chroma(crop(bimg,bt[k]))
        bimg.save(out/f"Base-em-ampliacao-{cols}.png")
        print("dock",cols,"size",s,"idle",base[k],"wave near pointer",peak[max(0,k-3):k+4],"raster colour extent",r0,"to",r1,"enter frames",steps,flush=True)
        assert peak[k]>peak[k-1]>peak[k-2] and peak[k]>peak[k+1]>peak[k+2] and min(peak[k-1],peak[k+1])>base[k]*1.12
        assert r1[0]>r0[0]*1.43 and r1[1]>r0[1]*1.43
        assert any(base[k]+1<v<peak[k]-1 for v in steps)
        assert cen(bt[k-1]).x()<left-3 and cen(bt[k+1]).x()>right+3
        assert insets()==work and p.height()>win.height()
        seq.append(bimg)
        for b in bt:
            assert p.rect().contains(b.geometry()) and b.rect().contains(b.dockInk.toAlignedRect()),(b.key,b.geometry(),b.dockInk)
        curves=[]
        for part in (.2,.42,.50,.58,.80,1.):
            move(x0+part*(s+2),yy);QTest.qWait(260);curves.append((sizes()[k],sizes()[k+1]))
            if part in (.50,1.):seq.append(screenshot())
        assert all(a[0]>=b[0] and a[1]<=b[1] for a,b in zip(curves,curves[1:])),curves
        assert abs(curves[2][0]-curves[2][1])<=1 and abs(curves[1][1]-curves[3][1])<base[k]*.11,curves
        print("continuous",curves,flush=True)
        for a,b in zip(bt,bt[1:]):assert a.geometry().right()<b.geometry().left()
        # Outer targets remain inside the physical display even when the wave
        # cannot expand past a screen edge. Verify actual button under pointer.
        for n in (0,len(bt)-1):
            edge_x=q.base.left()+q.starts[n]+s/2
            move(edge_x,yy);QTest.qWait(360)
            assert q.anchorAt(QPoint(round(edge_x),yy)) is bt[n],(n,q.anchorAt(QPoint(round(edge_x),yy)))
            assert p.x()>=0 and p.geometry().right()<cols and p.rect().contains(bt[n].geometry())
        # Flush a real preview, including its correctly moved anchor; click an
        # actual pinned application and verify a single new real WM client.
        note=next(b for b in bt if b.key=="notes");pt=q.base.left()+q.starts[bt.index(note)]+s/2
        move(pt,yy);wait(lambda:p.peek.isVisible() and p.peek.anchor is note)
        assert p.peek.geometry().bottom()<note.mapToGlobal(QPoint()).y()
        subprocess.run(["xdotool","click","1"],check=True);wait(lambda:"Notas" in names())
        move(6,rows//2);wait(lambda:q.strength==0 and not q.timer.isActive())
        assert p.geometry()==win and sizes()==base and insets()==work,(p.geometry(),q.base,win,sizes(),base,insets(),work,names(),list(p.extra))
        move(pt,yy);wait(lambda:p.peek.isVisible() and p.peek.anchor is note and p.peek.cards.count()>0)
        card=p.peek.cards.itemAt(0).widget();pt2=card.mapToGlobal(card.rect().center());move(pt2.x(),pt2.y());QTest.qWait(250)
        assert p.peek.isVisible(),"native preview closed before pointer reached it"
        subprocess.run(["xdotool","click","1"],check=True)
        wait(lambda:not p.peek.isVisible())
        # User preference updates through the real persistent store & shell.
        from data import modify
        move(5,rows//2);modify(dock_magnify=False);wait(lambda:not q.enabled);move(x0,yy);QTest.qWait(300)
        assert q.strength==0 and sizes()==base
        modify(dock_magnify=True,still=True);QTest.qWait(1550);assert not q.enabled
        modify(still=False);wait(lambda:q.enabled);move(5,rows//2)
        print("VETRA_DOCK_WAVE_OK",cols,rows,"insets",work,"real click, preview, restoration, prefs and reduced motion",flush=True)
        w=min(700,cols);l=max(0,min(cols-w,int(x0-w*.45)));h=171 if cols>800 else 119
        for i,im in enumerate(seq):im.crop((l,rows-h,l+w,rows)).save(out/f"ampliacao-{cols}-{i}.png")
        QApplication.exit(0)
    except Exception:traceback.print_exc();QApplication.exit(1)
old=QApplication.exec
def enter():
    QTimer.singleShot(2300,qa);return old()
QApplication.exec=staticmethod(enter)
runpy.run_module("shell",run_name="__main__")
