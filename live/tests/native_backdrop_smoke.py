"""Integration: ordinary native Files above two independent X11 surfaces, only on disposable displays.
Requires the build's actual glass_session+glass_client and picom; no fake active flag."""
import os,runpy,sys,tempfile,traceback
from pathlib import Path
from statistics import mean,pstdev
from PyQt6.QtCore import QPoint,QTimer
from PyQt6.QtWidgets import QApplication
from PyQt6.QtTest import QTest
from Xlib import X,display
from PIL import Image
src=Path(os.environ["VETRA_SRC"]);sys.path.insert(0,str(src))
home=Path.home().resolve()
assert str(home)==os.environ["VETRA_OPTICS_HOME"] and home.is_relative_to(Path(tempfile.gettempdir())) and home!=Path(tempfile.gettempdir())
import data
from glass_session import GlassSession
from types import SimpleNamespace
data.modify(still=False,theme="Pérola",live_glass=True,solid_surfaces=False)
docs=home/"Documentos";docs.mkdir(exist_ok=True)
original=QApplication.exec
def wait(check,why):
    for _ in range(65):
        QTest.qWait(100)
        if check():return
    raise AssertionError(why)
def dispatch():
    g=sys._getframe(1).f_globals;app=QApplication.instance()
    def task():
        rc=1;managed=None;windows=[]
        try:
            w=g["win"];QTest.qWait(150);w.move(145,100);w.show();w.raise_()
            d=display.Display();root=d.screen().root;sg=root.get_geometry()
            s=SimpleNamespace(cfg={"live_glass":True},live_glass_active=False)
            managed=GlassSession(app,d,s,[]);wait(lambda:managed.active and w.nativeGlass(),"no live session/compositor handshake")
            xy=w.mapToGlobal(QPoint());r=w.devicePixelRatioF()
            native=d.create_resource_object("window",int(w.winId()));xy0=root.translate_coords(native,0,0);gg=native.get_geometry()
            X0,Y0=xy0.x,xy0.y;width,height=gg.width,gg.height
            print("native origin and size",X0,Y0,width,height,"logical origin",xy,"DPR",r,flush=True)
            # Window A beneath the sidebar, B beneath toolbar controls and document body.
            cut=round(185*r)
            for x,sw in ((X0-4,cut+4),(X0+cut,width-cut+4)):
                win=root.create_window(x,Y0-26,sw,height+54,0,d.screen().root_depth,X.InputOutput,X.CopyFromParent,background_pixel=0x303030,override_redirect=True)
                windows.append(win);win.map();win.configure(stack_mode=X.Below)
            d.sync()
            def paint(win,color):
                rr=win.get_geometry();gc=win.create_gc(foreground=color);win.fill_rectangle(gc,0,0,rr.width,rr.height);gc.change(foreground=0xeeeeee)
                for x in range(0,rr.width,4):win.fill_rectangle(gc,x,0,2,rr.height)
                gc.free();d.sync()
            def grab():
                QTest.qWait(340);raw=root.get_image(0,0,sg.width,sg.height,X.ZPixmap,0xffffffff)
                return Image.frombytes("RGB",(sg.width,sg.height),raw.data,"raw","BGRX")
            def row(im,x,y):
                return [p[0] for p in im.crop((X0+round(x*r)-14,Y0+round(y*r),X0+round(x*r)+14,Y0+round(y*r)+1)).getdata()]
            def stats(a,b,x,y):
                aa=row(a,x,y);bb=row(b,x,y);return round(mean(aa),1),round(mean(bb),1),round(pstdev(aa),2)
            paint(windows[0],0x181818);paint(windows[1],0x181818);a=grab()
            # Change ONE real backing window at a time; the foreground does not repaint.
            paint(windows[0],0xb0b0b0);b=grab()
            paint(windows[1],0xb0b0b0);c=grab()
            doc=stats(a,c,360,235);sidebar=stats(a,b,78,35);toolbar=stats(b,c,390,20)
            # Avoid controls/text: the view capsule's top band, inside its rim;
            # x725 belongs to other groups and would measure a glyph.
            page=g["tabs"].currentWidget();caps=page.viewSwitch.mapTo(w,QPoint())
            button=stats(b,c,caps.x()+54,caps.y()+5);bare=pstdev(row(a,390,-10))
            print("physical red mean before→after and stripe SD: sidebar",sidebar,"toolbar",toolbar,"control",button,"document",doc,"outside SD",round(bare,2),"backend",managed.backend,"DPR",r,flush=True)
            if os.environ.get("VETRA_TOOL_SHOTS"):
                out=Path(os.environ["VETRA_TOOL_SHOTS"]);out.mkdir(exist_ok=True,parents=True);c.save(out/"desktop-proof.png")
            assert toolbar[1]-toolbar[0]>12 and sidebar[1]-sidebar[0]>6 and button[1]-button[0]>6
            assert bare>45 and toolbar[2]<bare*.35 and button[2]<bare*.45
            assert abs(doc[0]-doc[1])<1.6,"document data must remain opaque"
            dest=os.environ.get("VETRA_TOOL_SHOTS")
            if dest:
                out=Path(dest);out.mkdir(exist_ok=True,parents=True)
                a.crop((X0-4,Y0-20,X0+width+4,Y0+height+15)).save(out/"real-native-low.png")
                c.crop((X0-4,Y0-20,X0+width+4,Y0+height+15)).save(out/"real-native-high.png")
            data.modify(solid_surfaces=True);app.refresh_theme();wait(lambda:not w.nativeGlass(),"solid fallback")
            paint(windows[1],0x181818);one=grab();paint(windows[1],0xb0b0b0);two=grab()
            assert abs(stats(one,two,390,20)[0]-stats(one,two,390,20)[1])<1.0
            print("PASS independent surfaces, true composited blur, foreground content fixed and solid fallback",flush=True);rc=0
        except BaseException:traceback.print_exc()
        finally:
            if managed:managed.close()
            for under in windows:under.destroy()
            app.exit(rc)
    QTimer.singleShot(200,task);QTimer.singleShot(28000,lambda:app.exit(124));return original()
QApplication.exec=staticmethod(dispatch)
sys.argv=[str(src/"files.py"),str(docs)];runpy.run_path(sys.argv[0],run_name="__main__")
