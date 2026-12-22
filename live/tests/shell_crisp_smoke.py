"""Lossless native silhouette QA on a newly-created disposable display, at 1× and 1.5×."""
import os,runpy,traceback,math
from pathlib import Path
assert os.environ.get("VETRA_DISPOSABLE_X11_TEST")=="1"
from PyQt6.QtCore import QPoint,QTimer
from PyQt6.QtWidgets import QApplication
from PyQt6.QtTest import QTest
from Xlib import X,Xatom,display
from Xlib.ext import shape
from PIL import Image,ImageChops,ImageStat
out=Path(os.environ["VETRA_GLASS_EVIDENCE"]);out.mkdir(parents=True,exist_ok=True)
d=display.Display();root=d.screen().root;w=root.get_geometry().width;h=root.get_geometry().height
def frame():
    raw=root.get_image(0,0,w,h,X.ZPixmap,0xffffffff)
    return Image.frombytes("RGB",(w,h),raw.data,"raw","BGRX")
def qa():
    try:
        p=next(x for x in QApplication.topLevelWidgets() if x.accessibleName()=="Dock de aplicações")
        q=p.quick; p.toggle(q);QTest.qWait(900);assert q.isVisible()
        cm=d.get_selection_owner(d.intern_atom("_NET_WM_CM_S0"));mark=root.get_full_property(d.intern_atom("_VETRA_GLASS_OWNER"),Xatom.WINDOW)
        assert cm and mark and int(mark.value[0])==cm.id
        shot=frame();shot.save(out/"Centro-de-controlo.png")
        s=q.devicePixelRatioF();wid=d.create_resource_object("window",int(q.winId()));geom=wid.get_geometry();abspos=root.translate_coords(wid,0,0);ox,oy=abspos.x,abspos.y
        loc=lambda pos:(ox+pos.x()*s,oy+pos.y()*s)
        obj,b,r=next((k,b,r) for k,b,r in q.bounds() if k is q.network)
        left,top=loc(b.topLeft());width,height=b.width()*s,b.height()*s;r*=s
        win=root.create_window(0,0,w,h,0,d.screen().root_depth,X.InputOutput,X.CopyFromParent,background_pixel=0xffffff,override_redirect=True)
        win.map();win.configure(sibling=wid,stack_mode=X.Below);gc=win.create_gc(foreground=0xffffff)
        def scene(c):
            gc.change(foreground=c);win.fill_rectangle(gc,0,0,w,h);d.sync();QTest.qWait(220);return frame()
        a=scene(0xffffff);bimg=scene(0)
        alpha=ImageChops.invert(ImageChops.difference(a,bimg).convert("L"))
        # Quiet body away from text/icons; 16×16 ideal subpixel quadrature vs native alpha.
        body=int(ImageStat.Stat(alpha.crop((int(left+width*.62),int(top+5*s),int(left+width*.73),int(top+9*s)))).median[0])
        assert body>20,(left,top,body)
        vals=[]
        for yy in range(math.floor(top),math.ceil(top+r)):
            for xx in range(math.floor(left),math.ceil(left+r)):
                samples=16
                # Far from theoretical curve the coverage is exactly 0 or 1.
                delta=math.hypot(xx+.5-left-r,yy+.5-top-r)-r
                if abs(delta)>1:continue
                ref=sum((xx+(i+.5)/samples-left-r)**2+(yy+(j+.5)/samples-top-r)**2<=r*r for i in range(samples) for j in range(samples))/samples**2
                if .08<ref<.92:vals.append((alpha.getpixel((xx,yy))/body,ref))
        assert len(vals)>20,(s,len(vals))
        nsoft=sum(.025<v<.975 for v,_ in vals);err=sum(abs(v-e) for v,e in vals)/len(vals)
        print(f"scale={s:g} network bodyAlpha={body} physicalCurve={len(vals)} partial={nsoft} meanCoverageError={err:.3f}",flush=True)
        assert nsoft>=len(vals)*.82 and err<.14,(s,body,vals)
        # Disjoint X input retains a real hole between the 2 top modules.
        rr=wid.shape_get_rectangles(shape.SK.Input).rectangles
        hit=lambda x,y:any(z.x<=x<z.x+z.width and z.y<=y<z.y+z.height for z in rr)
        x=int((left-ox)+width+4*s);y=int(top-oy+height*.5)
        assert not hit(x,y) and hit(int(left-ox+width*.5),y)
        # Real composited checker pattern (separate synthetic backing client).
        for i in range(0,w,4):
            gc.change(foreground=0xffffff if i%8 else 0);win.fill_rectangle(gc,i,0,4,h)
        d.sync();QTest.qWait(250);im=frame()
        # Blur belongs only to the material; central strip of an 8dp gap retains native detail.
        media_box=next(box for ctrl,box,_ in q.bounds() if ctrl.accessibleName()=="Abrir a biblioteca multimédia")
        mask_left,_=loc(media_box.topLeft());cy=int(top+height/2)
        checks=[(xx,cy) for xx in range(math.ceil(left+width),math.floor(mask_left))]
        _,next_top=loc(next(box for ctrl,box,_ in q.bounds() if ctrl is q.bluetooth).topLeft())
        checks.extend((xx,yy) for xx in range(round(left+width*.28),round(left+width*.45)) for yy in range(math.ceil(top+height),math.floor(next_top)))
        assert len(checks)>70
        for xx,yy in checks:
            expected=255 if xx%8>=4 else 0
            assert abs(im.getpixel((xx,yy))[0]-expected)<8,(s,"gap blurred",xx,yy,im.getpixel((xx,yy)),expected)
        win.destroy();d.sync();QTest.qWait(140)
        shot.crop((max(0,ox-10),0,min(w,ox+geom.width+8),min(h,oy+geom.height+8))).save(out/"Painel-1para1.png")
        assert p.menuStrip.graphicsEffect() is None and all(x.graphicsEffect() is None for x in p.menuStrip.controls)
        print("VETRA_SHELL_CRISP_OK",s,"gap unfrosted; native AA; keyboard and input boundaries preserved",flush=True);QApplication.exit(0)
    except Exception:traceback.print_exc();QApplication.exit(1)
old=QApplication.exec
def enter():
    QTimer.singleShot(2300,qa);return old()
QApplication.exec=staticmethod(enter)
runpy.run_module("shell",run_name="__main__")
