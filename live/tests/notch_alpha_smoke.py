"""Measure the actual xcb silhouette on an owned synthetic X display.
Exercise at QT_SCALE_FACTOR=1 and 1.5. All captured pixels are locally generated.
"""
import os,time,json,math
from pathlib import Path
assert os.environ.get("VETRA_DISPOSABLE_X11_TEST")=="1"
from Xlib import X,Xatom,display
from Xlib.ext import shape
from PIL import Image,ImageChops,ImageStat
from PyQt6.QtCore import QRectF
from PyQt6.QtGui import QPainterPath, QPainter,QColor,QImage,QTransform
d=display.Display();root=d.screen().root;cols,rows=d.screen().width_in_pixels,d.screen().height_in_pixels
s=float(os.getenv("QT_SCALE_FACTOR","1"));out=Path(os.environ["VETRA_GLASS_EVIDENCE"])/"aa";out.mkdir(parents=True,exist_ok=True)
tag=os.getenv("VETRA_EDGE_PASS","after");state=Path.home()/".local/share/vetra/desktop.json";cfg=json.loads(state.read_text())
cm=d.intern_atom("_NET_WM_CM_S0");marker=d.intern_atom("_VETRA_GLASS_OWNER")
def await_(fn):
    end=time.monotonic()+6
    while time.monotonic()<end:
        v=fn()
        if v:return v
        time.sleep(.04)
    raise AssertionError(str(fn))
def owner():
    a=d.get_selection_owner(cm);b=root.get_full_property(marker,Xatom.WINDOW);return bool(a and b and int(b.value[0])==a.id)
def set_(**opts):
    data={**cfg,"theme":"Pérola","still":False,"solid_surfaces":False,"notch_trigger":"hover","notch_size":"normal","live_glass":True,**opts}
    tmp=state.with_suffix(".testing.tmp");tmp.write_text(json.dumps(data));tmp.replace(state);time.sleep(1.7)
def named(title):
    for w in root.query_tree().children:
        p=w.get_full_property(d.intern_atom("_NET_WM_NAME"),X.AnyPropertyType)
        if p and bytes(p.value).decode("utf8","replace")==title:return w
def warp(x,y):root.warp_pointer(int(x),int(y));d.flush()
def grab(x,y,w,h):
    i=root.get_image(x,y,w,h,X.ZPixmap,0xffffffff);return Image.frombytes("RGB",(w,h),i.data,"raw","BGRX")
win=await_(lambda:named("Vetra · Foco e tarefas"));g=win.get_geometry()
plate=root.create_window(0,0,cols,rows,0,d.screen().root_depth,X.InputOutput,X.CopyFromParent,background_pixel=0xffffff,override_redirect=True)
plate.map();plate.configure(sibling=win,stack_mode=X.Below);gc=plate.create_gc(foreground=0xffffff)
def back(c):
    gc.change(foreground=c);plate.fill_rectangle(gc,0,0,cols,rows);d.sync()
    await_(lambda:abs(grab(cols//2,rows//2,1,1).getpixel((0,0))[0]-(c&255))<=1);time.sleep(.12)
def outline(style,w,h,x,t):
    p=QPainterPath()
    if style=="ilha":r=26 if t else 12;p.addRoundedRect(QRectF(x,0,w,h),r,r)
    else:
        e=12+4*t;r=min(h*.5,12+12*t)
        p.moveTo(x,0);p.cubicTo(x+.55*e,0,x+e,.45*e,x+e,e);p.lineTo(x+e,h-r)
        p.quadTo(x+e,h,x+e+r,h);p.lineTo(x+w-e-r,h);p.quadTo(x+w-e,h,x+w-e,h-r)
        p.lineTo(x+w-e,e);p.cubicTo(x+w-e,.45*e,x+w-.55*e,0,x+w,0);p.closeSubpath()
    return p
def verify(style,t,composited):
    g=win.get_geometry();h=(261 if t else 24 if style=="ilha" else 28);w=(550 if t else 150);x=(550-w)/2
    assert abs(g.width-550*s)<2,(g.width,s)
    left=max(0,int(x*s)-3);height=math.ceil(h*s)+3;ww=min(g.width-left,math.ceil(w*s)+6)
    box=(g.x+left,g.y,ww,height)
    back(0xffffff);a=grab(*box);back(0);b=grab(*box)
    assert owner()==composited, 'Compositor state changed while sampling'
    # A pixel unaffected by window = RGB255 in diff, covered = 0. No imagery or screenshots in production.
    alpha=ImageChops.invert(ImageChops.difference(a,b).convert("L"))
    mag=8;hi=QImage(ww*mag,height*mag,QImage.Format.Format_Grayscale8);hi.fill(0)
    painter=QPainter(hi);painter.setRenderHint(QPainter.RenderHint.Antialiasing);painter.scale(mag,mag);painter.translate(-left,0);painter.scale(s,s)
    painter.fillPath(outline(style,w,h,x,t),QColor("white"));painter.end();bits=hi.bits();bits.setsize(hi.sizeInBytes())
    ref=Image.frombytes("L",(hi.width(),hi.height()),bytes(bits),"raw","L",hi.bytesPerLine()).resize(alpha.size,Image.Resampling.BOX)
    # Inspect the actual curve pixels only; internal client contents are not the visual border.
    active=[(i,j) for j in range(height) for i in range(ww) if 16<ref.getpixel((i,j))<240]
    soft=[(i,j) for i,j in active if 5<alpha.getpixel((i,j))<250]
    errors=[abs(alpha.getpixel(p)-ref.getpixel(p)) for p in active];missing=sum(v>100 for v in errors)
    print(tag,s,style,["idle","open"][t],"live",composited,"curve pixels",len(active),"partial",len(soft),"abs alpha err(mean/max)",round(sum(errors)/len(errors),1),max(errors),"large misses",missing, flush=True)
    name=f"{tag}-{s:g}x-{style}-{('expanded' if t else 'idle')}-{('live' if composited else 'fallback')}"
    a.save(out/(name+".png"));alpha.save(out/(name+"-coverage.png"))
    if composited and tag!="before":
        # A separate lossless 1:1 desktop print; do NOT use a scaled montage.
        plate.unmap();d.sync();time.sleep(.17)
        shown=(min(cols,round((w+80)*s)),min(rows,round((h+46)*s)))
        native=grab((cols-shown[0])//2,0,*shown)
        native.save(out/(name+"-desktop.png"))
        plate.map();plate.configure(sibling=win,stack_mode=X.Below);d.sync()
    if tag!="before":
        if composited:assert len(soft)>=len(active)*.84 and sum(errors)/len(errors)<22 and missing<=max(2,len(active)*.03),(name,sorted(errors)[-15:])
        else:
            assert max(a.getpixel((0,height-1)))>248 and max(b.getpixel((0,height-1)))<5,"opaque rectangle outside nonlinear mask"
            assert min(a.getpixel((int(ww*.18),int(height*.65))))<75,"solid silhouette missing"
try:
    for mode in (True,False):
        for style in ("notch","ilha"):
            warp(7,rows-70);set_(notch_style=style,solid_surfaces=not mode)
            await_(lambda:owner()==mode)
            for t in (0,1):
                warp(cols//2,18*s) if t else warp(7,rows-70)
                time.sleep(.55);verify(style,t,mode)
    print("VETRA_NATIVE_EDGE_ALPHA_OK",tag,s,flush=True)
finally:
    p=state.with_suffix(".testing.tmp");p.write_text(json.dumps(cfg));p.replace(state)
    gc.free();plate.destroy();d.sync()
