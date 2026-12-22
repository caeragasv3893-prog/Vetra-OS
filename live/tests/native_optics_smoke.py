"""Actual native window/mask/ARGB/controls, in an isolated graphical test account.

Run on a disposable X11 display with VETRA_SRC, VETRA_OPTICS_HOME and HOME set
to the same temporary fixture. An existing wallpaper can be supplied for QA:
--wallpaper /path/to/ours.jpg. Without one a two-colour test image is used.
"""
import argparse,os,runpy,sys,tempfile,traceback
from pathlib import Path
from PyQt6.QtCore import Qt,QPoint,QRect,QTimer
from PyQt6.QtGui import QPixmap,QPainter,QColor
from PyQt6.QtTest import QTest
from PyQt6.QtWidgets import QApplication,QWidget
arg=argparse.ArgumentParser();arg.add_argument("--managed",action="store_true");arg.add_argument("--personalize",action="store_true");arg.add_argument("--app",choices=["files","settings"],default="files");arg.add_argument("--out",type=Path,required=True);arg.add_argument("--wallpaper",type=Path);args=arg.parse_args()
root=Path(os.environ["VETRA_OPTICS_HOME"]).resolve()
assert root==Path.home().resolve() and root.is_relative_to(Path(tempfile.gettempdir())) and root!=Path(tempfile.gettempdir())
out=args.out;out.mkdir(parents=True,exist_ok=True);src=Path(os.environ["VETRA_SRC"]);sys.path.insert(0,str(src))
import data
data.modify(still=False,theme=os.environ.get("VETRA_TEST_THEME","Pérola"))
docs=root/"Documentos";docs.mkdir(exist_ok=True)
for nm in ("Projetos","Fotografias","Arquivo"):(docs/nm).mkdir(exist_ok=True)
if args.wallpaper:
 import shutil;shutil.copy(args.wallpaper,docs/"Paisagem.jpg")
(docs/"Reunião.txt").write_text("Vetra")
original=QApplication.exec
class Backdrop(QWidget):
    def __init__(self,screen):
        super().__init__(None,Qt.WindowType.FramelessWindowHint|Qt.WindowType.X11BypassWindowManagerHint)
        self.setGeometry(screen.geometry());self.cfg={};self.image=QPixmap(str(args.wallpaper)) if args.wallpaper else QPixmap()
        if self.image.isNull():
            self.image=QPixmap(120,80);self.image.fill(QColor("#352347"))
            p=QPainter(self.image);p.fillRect(0,0,60,80,QColor("#1a568c"));p.end()
        self.image=self.image.scaled(self.size(),Qt.AspectRatioMode.KeepAspectRatioByExpanding,Qt.TransformationMode.SmoothTransformation)
    def paintEvent(self,e):
        p=QPainter(self);p.drawPixmap((self.width()-self.image.width())//2,(self.height()-self.image.height())//2,self.image)

def gate_personalization_pixels(win,workspace,background):
    """Measure what X11 actually presents, rather than a fresh QWidget render.
    Copying each region onto itself preserves all pixels and generates the same
    pair of disjoint XDamage rectangles as repainting two controls. The former
    unsynchronised XRender path leaked the kernel footprint into opaque areas.
    Isolated graphical fixture: touches only the window created by this process.
    """
    from Xlib import X,display
    from PIL import Image,ImageChops,ImageFilter
    from notch_preferences import DEFAULTS,NotchPreview
    from hardware_visual import ValuePicker
    db=display.Display();root=db.screen().root;native=db.create_resource_object("window",int(win.winId()))
    pos=root.translate_coords(native,0,0);geo=native.get_geometry();r=win.devicePixelRatioF()
    width,height=geo.width,geo.height;cx,cy=pos.x,pos.y
    area=(width,height);page=workspace.pages["wall"];choices=[page.findChild(ValuePicker,k) for k in DEFAULTS]
    preview=page.findChild(NotchPreview);sources=[win.caption.title,workspace.nav,preview,*choices]
    gc=native.create_gc(graphics_exposures=False)
    def capture(which,x=0,y=0,mode="RGB",fmt="BGRX"):
        raw=which.get_image(x,y,width,height,X.ZPixmap,0xffffffff)
        return Image.frombytes(mode,area,raw.data,"raw",fmt)
    def diffmask(actual,expected,limit):
        rr,gg,bb=ImageChops.difference(actual,expected).split()
        return ImageChops.lighter(rr,ImageChops.lighter(gg,bb)).point(lambda c:255 if c>limit else 0)
    def widget_rect(widget):
        p=widget.mapTo(win,QPoint())
        return (max(0,round(p.x()*r)),max(0,round(p.y()*r)),max(1,round(widget.width()*r)),max(1,round(widget.height()*r)))
    q=background.copy(cx,cy,width,height).convertToFormat(background.Format.Format_RGBA8888)
    back=Image.frombytes("RGBA",area,bytes(q.constBits().asstring(q.sizeInBytes())),"raw","RGBA",q.bytesPerLine())
    back=back.convert("RGB").filter(ImageFilter.GaussianBlur(2)).convert("RGBA")
    def measures():
        # Root/native are addressed in physical pixels, not round(logical x * DPR).
        presented=capture(root,cx,cy);fg=capture(native,0,0,"RGBA","BGRa");alpha=fg.getchannel("A")
        # Stationary flat document pixels (including the group margins); exclude
        # anti-aliased glyph edges/fast focus transitions, never retouch the image.
        left=round((win._sidebar+4)*r);top=round((win.caption.height()+5)*r)
        box=(left,top,width-round(28*r),height-round(28*r))
        exact=ImageChops.multiply(diffmask(presented,fg.convert("RGB"),8),
              alpha.point(lambda a:255 if a==255 else 0)).crop(box)
        # Reconstruct the expected rendered title over a low frequency test
        # wallpaper. This is purely a test oracle for empty flat title pixels;
        # never capture, blur or replay the screen in the production renderer.
        expect=Image.alpha_composite(back,fg).convert("RGB")
        titlemask=alpha.point(lambda x:255 if 115<=x<=194 else 0)
        assert titlemask.crop((round(29*r),round(4*r),width-round(28*r),top-4)).histogram()[255]>1500,"title must stay truly translucent"
        title=ImageChops.multiply(diffmask(presented,expect,9),titlemask).crop((round(29*r),round(4*r),width-round(28*r),top-4))
        return exact.histogram()[255],title.histogram()[255]
    try:
        # Multiple subsequent compositor frames must remain clean, not just a
        # single opportunistically clean capture or a forced full repaint.
        counts=[]
        for i in range(7):
            if i:
                for widget in (sources[i%6],sources[(i+1)%6]):
                    x,y,ww,hh=widget_rect(widget);ww=min(ww,width-x);hh=min(hh,height-y)
                    if ww>0 and hh>0:native.copy_area(gc,native,x,y,ww,hh,x,y)
                db.sync()
            QTest.qWait(170)
            counts.append(measures())
        assert not any(a or b for a,b in counts),("unexpected wallpaper through native page/title",counts)
        print("PASS real compositor: opaque page and translucent header; no leaking RGB pixels across",len(counts),"independent damage frames:",counts,flush=True)
        # Move a real band of colour behind the existing Settings window.
        # Foreground UI stays completely untouched. Only the title must change.
        under=root.create_window(cx,cy,width,height,0,db.screen().root_depth,X.InputOutput,X.CopyFromParent,
            background_pixel=0x284466,override_redirect=True)
        brush=under.create_gc(foreground=0xbe9a72)
        try:
            under.map();under.configure(sibling=native,stack_mode=X.Below);db.sync()
            spot=(width-64,round(win.caption.height()*r/2))
            doc=(width-57,round((win.caption.height()+80)*r))
            def move_band(x):
                brush.change(foreground=0x284466);under.fill_rectangle(brush,0,0,width,height)
                brush.change(foreground=0xbe9a72);under.fill_rectangle(brush,x,0,width//2,height)
                db.sync()
                # Wait for the Present completion, not a guessed sleep. The
                # expected flat-colour blend comes from the actual window
                # pixel, and cannot be satisfied by a stale wallpaper frame.
                fg=capture(native,0,0,"RGBA","BGRa").getpixel(spot)
                behind=(190,154,114) if x<=spot[0]<x+width//2 else (40,68,102)
                expect=tuple(round((fg[i]*fg[3]+behind[i]*(255-fg[3]))/255) for i in range(3))
                for _ in range(30):
                    QTest.qWait(90); view=capture(root,cx,cy)
                    got=view.getpixel(spot)
                    if max(abs(a-b) for a,b in zip(got,expect))<=3:
                        return got,view.getpixel(doc)
                raise AssertionError(("moving band not presented",got,expect))
            top1,page1=move_band(0);top2,page2=move_band(width//2)
            assert abs(top2[0]-top1[0])>25 and page1==page2,(top1,top2,page1,page2)
            print("PASS real moving background: title",top1,"→",top2,"opaque content",page1,"→",page2,flush=True)
        finally:
            brush.free();under.destroy();db.sync()
            # Removing the second test window presents asynchronously (notably
            # on software renderers). Do not measure the preceding blue frame.
            original=background.pixelColor(cx,cy).getRgb()[:3]
            for _ in range(24):
                QTest.qWait(100)
                raw=root.get_image(cx,cy,1,1,X.ZPixmap,0xffffffff)
                if tuple(raw.data[:3][::-1])==original:break
            else:raise AssertionError("background window removal was not presented")
    finally:
        gc.free();db.close()

def dispatch():
    g=sys._getframe(1).f_globals;app=QApplication.instance()
    def task():
        rc=1
        try:
            w=g["win"];screen=w.screen();w.hide()
            if args.managed:
                from glass_session import GlassSession
                from Xlib import display
                from types import SimpleNamespace
                state=SimpleNamespace(cfg={"live_glass":True},live_glass_active=False)
                session=GlassSession(app,display.Display(),state,[])
                for i in range(60):
                    QTest.qWait(120)
                    if session.active:break
                assert session.active,"owned compositor failed to start"
            wall=Backdrop(screen);wall.show();wall.lower()
            QTest.qWait(240);background=screen.grabWindow(0).toImage();w.show();w.raise_();w.activateWindow()
            w.move(screen.availableGeometry().center()-w.rect().center());QTest.qWait(300)
            if args.app=="files":
                page=g["tabs"].currentWidget();page.showView(0)
            else:
                bs=w.findChildren(QWidget);ws=next(x for x in bs if x.objectName()=="settingsStudio");ws.nav.setCurrentRow(1 if args.personalize else 6)
                if args.personalize:
                    from notch_preferences import DEFAULTS,NotchPreview
                    from hardware_visual import ValuePicker
                    for k,v in DEFAULTS.items():
                        choice=ws.pages["wall"].findChild(ValuePicker,k);assert choice.currentData()==v
                        nextValue={"notch_style":"ilha","notch_size":"largo","notch_trigger":"click"}[k]
                        choice.setFocus();QTest.keyClick(choice,Qt.Key.Key_End);QTest.qWait(75)
                        assert data.prefs()[k]==nextValue,(k,choice.currentData())
                    assert "Ilha" in ws.pages["wall"].findChild(NotchPreview).accessibleDescription()
            if args.managed:
                for i in range(45):
                    QTest.qWait(75)
                    if w.nativeGlass():break
                assert w.nativeGlass(),"native Chrome should confirm managed compositor selection owner"
            QTest.qWait(230)
            if args.managed and args.app=="settings" and args.personalize:
                gate_personalization_pixels(w,ws,background)
            img=w.grab().toImage();dpr=w.devicePixelRatioF()
            edges=((0,0),(img.width()-1,0),(0,img.height()-1),(img.width()-1,img.height()-1))
            for x,y in edges:assert img.pixelColor(x,y).alpha()==0,(x,y,img.pixelColor(x,y).getRgb())
            aa=[img.pixelColor(i,0).alpha() for i in range(min(img.width(),int(30*dpr)))]
            assert aa[0]==0 and max(aa)>=140 and any(4<a<max(aa)-4 for a in aa) and (w.nativeGlass() or max(aa)==255),aa
            root_img=screen.grabWindow(0).toImage()
            from Xlib import display
            actual=display.Display()
            try:
                native=actual.create_resource_object("window",int(w.winId()))
                origin=actual.screen().root.translate_coords(native,0,0);sx,sy=origin.x,origin.y
            finally:actual.close()
            for x,y in edges:
                sample=root_img.pixelColor(sx+x,sy+y)
                expected=background.pixelColor(sx+x,sy+y)
                assert sample.rgb()==expected.rgb(),(x,y,sample.getRgb(),expected.getRgb())
            if not w._cm:
                # A non-composited ARGB edge must not become RGB×alpha on
                # black. Fractional-coverage pixels live outside the XShape
                # contour, or must be opaque where the server includes them.
                partial=0
                for yy in range(min(round(24*dpr),img.height())):
                    for xx in range(min(round(24*dpr),img.width())):
                        px=img.pixelColor(xx,yy);alpha=px.alpha()
                        if not 30<=alpha<=235:continue
                        partial+=1
                        shown=root_img.pixelColor(sx+xx,sy+yy);wallpx=background.pixelColor(sx+xx,sy+yy)
                        # At non-integral DPI XShape and Qt's logical clip may
                        # round differently; any visible transition must not
                        # be darker than both sources by a salient margin.
                        vals=lambda c:(c.red(),c.green(),c.blue())
                        assert all(v>=min(a,b)-7 for v,a,b in zip(vals(shown),vals(px),vals(wallpx))),(xx,yy,vals(shown),vals(px),vals(wallpx),alpha)
                assert partial,"expected antialiased edge outside the shaped coverage"
            root_img.save(str(out/(args.app+"-desktop.png")))
            pad=round(14*dpr);crop=QRect(sx-pad,sy-pad,img.width()+2*pad,img.height()+2*pad).intersected(root_img.rect())
            root_img.copy(crop).save(str(out/(args.app+"-frame.png")))
            img.save(str(out/(args.app+"-alpha.png")))
            if args.app=="files":
                b=page.viewSwitch
                pos=b.mapTo(w,QPoint())
                snap=lambda:w.grab().toImage().copy(round(pos.x()*dpr),round(pos.y()*dpr),round(b.width()*dpr),round(b.height()*dpr))
                wasLive=w.nativeGlass();glass=snap();data.modify(solid_surfaces=True);app.refresh_theme();b.repaint();QTest.qWait(40);solid=snap()
                # A non-owned compositor intentionally leaves controls neutral
                # and opaque in both modes. Actual owned blur has a separate test.
                if wasLive:assert glass!=solid
                data.modify(solid_surfaces=False);app.refresh_theme();b.repaint();QTest.mouseMove(b,QPoint(3,b.height()//2));QTest.qWait(180);assert b.heat>.85
                QTest.mouseClick(page.mode.button(1),Qt.MouseButton.LeftButton);assert page.stack.currentIndex()==1
                QTest.keyClick(w,Qt.Key.Key_F,Qt.KeyboardModifier.ControlModifier);assert page.search.hasFocus()
                glass.save(str(out/"toolbar-glass.png"));solid.save(str(out/"toolbar-solid.png"))
            for full in (False,True):
                (w.showFullScreen if full else w.showMaximized)();QTest.qWait(220)
                assert w.mask().isEmpty() and w.container.mask().isEmpty()
                flat=w.grab().toImage();assert flat.pixelColor(0,0).alpha()>=140 if w.nativeGlass() else flat.pixelColor(0,0).alpha()==255
                w.showNormal();QTest.qWait(210);assert not w.mask().isEmpty()
            print("PASS",args.app,"corner pixels on native root == unobscured real wallpaper, all 4; alpha exterior 0; fractional AA; transparent native capture, maximized/fullscreen fills, restore reapplies shape; screen",screen.size(),"DPR",dpr,flush=True)
            rc=0
        except BaseException:traceback.print_exc()
        finally:app.exit(rc)
    QTimer.singleShot(130,task);QTimer.singleShot(14000,lambda:app.exit(124));return original()
QApplication.exec=staticmethod(dispatch)
sys.argv=[str(src/"files.py"),str(docs)] if args.app=="files" else [str(src/"apps.py"),"settings","access"]
runpy.run_path(sys.argv[0],run_name="__main__")
