"""Experimental native seat controller; never run outside an owned disposable Xvfb.
No production IPC, screenshots, window pixels or private X clients enter this producer.
"""
import json,os,runpy,sys
from pathlib import Path
assert os.environ.get("VETRA_REFRACTION_LAB")=="1"
assert os.environ["DISPLAY"]=="127.0.0.1:"+os.environ["VETRA_COAT_TEST_ID"]
assert Path("/proc/"+os.environ["VETRA_GLASS_XVFB_PID"]+"/comm").read_text().strip()=="Xvfb"
sys.path.insert(0,os.getcwd())
from PyQt6.QtCore import QEvent,QObject,QPoint,QRectF,QTimer,Qt
from PyQt6.QtGui import QFont,QFontMetricsF,QColor
from PyQt6.QtWidgets import QApplication,QWidget
from Xlib import Xatom
import material,shell_shape
basic,previous=material.live_coat,shell_shape.apply
mode=os.getenv("OPTICAL_PROFILE","layered")
assert mode in ("stock","rim","layered","regular")

def get_raster_boxes(widget,pairs):
    """Round half-pixel edges independently at DPR, floor limited radius in physical px."""
    scale=widget.devicePixelRatioF()
    W,H=round(widget.width()*scale),round(widget.height()*scale)
    shapes=[];guards=[]
    children=[w for w,q,r in widget.bounds()] if type(widget).__name__=="Quick" else []
    for i,(rect,radius) in enumerate(pairs):
        x,y=max(0,round(rect.x()*scale)),max(0,round(rect.y()*scale))
        w=min(W,round((rect.x()+rect.width())*scale))-x;h=min(H,round((rect.y()+rect.height())*scale))-y
        if w<2 or h<2:return [],[] # wait for real layout, no partial/out-of-order geometry
        shapes.extend([x,y,w,h,min(round(radius*scale),w//2,h//2)])
        if not children:continue
        if mode=="regular":
            # The entire native module is a *single* regular glass shape. No label-sized
            # contrast rectangle. Faders, media, glyphs share this shell; Dock stays clear.
            guards.extend([x,y,w,h,max(1,min(32,round(10*scale)))]);continue
        child=children[i];cw,ch=child.width(),child.height();typ=type(child).__name__
        # Each AABB derives from the native painter's real content, not a row ID or screen capture.
        def ink(msg,sz,bold=False):
            f=QFont(child.font());f.setPointSizeF(sz);f.setWeight(QFont.Weight.DemiBold if bold else QFont.Weight.Normal)
            return QFontMetricsF(f,child).horizontalAdvance(msg)
        if typ=="QuickRow" and getattr(child,"shape","")=="circle":
            d=34 if child.isChecked() else 23;box=QRectF((cw-d)/2,(ch-d)/2,d,d)
        elif typ=="QuickRow":
            start=6;tx=41;detail=bool(child.network)
            length=max(ink(child.text(),8.9 if detail else 9,True),ink(child.detail,8.0) if detail else 0)
            end=min(cw-3,tx+length+2);box=QRectF(start,(ch-32)/2,max(1,end-start),32)
        elif typ=="MediaTile":
            # The Music icon already owns its own opaque white plate; protect its live caption only.
            f=QFontMetricsF(child.font(),child);inkbox=f.tightBoundingRect(child.text());glyph=child.iconSize().height()
            top=(ch-(glyph-glyph/10+6+inkbox.height()))/2
            box=QRectF((cw-inkbox.width())/2-2,top+glyph-glyph/10+5,inkbox.width()+4,inkbox.height()+3)
        elif typ=="Fader":
            box=QRectF(11,2 if ch<50 else 6,cw-22,ch-(7 if ch<50 else 13))
        else:
            bb=QFontMetricsF(child.font(),child).tightBoundingRect(child.text())
            box=QRectF((cw-bb.width())/2-2,(ch-bb.height())/2-1,bb.width()+4,bb.height()+3)
        lx=max(x,round(x+box.left()*scale));ly=max(y,round(y+box.top()*scale))
        rx=min(x+w,round(x+box.right()*scale));by=min(y+h,round(y+box.bottom()*scale))
        if rx<=lx or by<=ly:return [],[]
        guards.extend([lx,ly,rx-lx,by-ly,max(1,min(32,round(10*scale)))])
    return shapes,guards

# Lab option: choose the whole panel's single foreground ink against the public,
# already-displayed wallpaper at its docked location. No X11 readback or app pixels.
# A moving application never flips the text while being read; compositor protects it.
chosen_ink=None;normal_ink=material.control_ink
def adapts_ink(widget):
    if os.getenv("ADAPT_INK")!="1" or type(widget).__name__!="Quick":return
    desk=next((x for x in QApplication.topLevelWidgets() if type(x).__name__=="Desktop"),None)
    if desk is None or not desk.image or desk.image.isNull():return
    # Fixed target placement (not the animated position), cache by art/geometry.
    signature=(desk.image.cacheKey(),desk.width(),desk.height(),widget.width(),widget.height(),bool(desk.cfg.get("night")))
    if getattr(widget,"_ink_sample_signature",None)==signature:return
    widget._ink_sample_signature=signature
    x=desk.width()-widget.width()-10;y=38
    image=desk.image.toImage()
    ox=(image.width()-desk.width())//2;oy=(image.height()-desk.height())//2
    lum=[]
    def linear(n):
        n/=255.;return n/12.92 if n<=.04045 else ((n+.055)/1.055)**2.4
    for i in range(1,8):
        for j in range(1,11):
            sx=min(image.width()-1,max(0,round(ox+x+widget.width()*i/8)));sy=min(image.height()-1,max(0,round(oy+y+widget.height()*j/11)))
            r,g,b=image.pixelColor(sx,sy).getRgb()[:3];lum.append(.2126*linear(r)+.7152*linear(g)+.0722*linear(b))
    # Pick the polarity that needs less contrast compression across the receiving
    # surface. One ink all over; retain it across scene damage & private clients.
    global chosen_ink
    prev=chosen_ink;chosen_ink=250 if sorted(lum)[len(lum)//2]<.177 else 16
    if chosen_ink!=prev:
        if hasattr(widget,"_moduleInk"):widget._moduleInk=None
        widget.update()
def ink_for(cfg):
    return ("#fafafa" if chosen_ink==250 else "#101010") if os.getenv("ADAPT_INK")=="1" and chosen_ink is not None else normal_ink(cfg)
material.control_ink=ink_for
class Cleanup(QObject):
    def eventFilter(self,obj,ev):
        if ev.type()==QEvent.Type.Hide:publish(obj,[],[])
        return False

def publish(widget,shapes,guards):
    dd=shell_shape._display
    if dd is None:return
    tags=[("_VETRA_LAB_LENSES",shapes),("_VETRA_LAB_GUARDS",guards if mode in ("regular","layered") else []),
          ("_VETRA_LAB_INK",[2 if (chosen_ink==250 if chosen_ink is not None else os.getenv("THEME")=="Noite") else 1] if guards and mode in ("regular","layered") else [])]
    tag_id=int(widget.winId())
    key=(tag_id,tuple(tuple(v) for n,v in tags))
    if key==getattr(widget,"_optical_tag_key",None):return
    widget._optical_tag_key=key;win=dd.create_resource_object("window",key[0])
    for name,val in tags:
        prop=dd.intern_atom(name)
        if val:win.change_property(prop,Xatom.CARDINAL,32,val)
        else:win.delete_property(prop)
    dd.flush()
    if shapes:
        typ=type(widget).__name__
        path=Path(os.environ["E"])/(typ+"-optics.json");path.write_text(json.dumps({n:v for n,v in tags}))

def coat(role,cfg,base):
    if mode=="layered" and role in {"controlLabel","controlGlyph","dock"}:
        # Transparent native material film (not an opaque substrate).
        return QColor(0,0,0,8) if os.getenv("THEME")=="Noite" else QColor(255,255,255,6)
    if mode=="regular" and role in {"controlLabel","controlGlyph"}:
        return QColor(96,96,98,25) if os.getenv("THEME")=="Noite" else QColor(144,144,146,25)
    return basic(role,cfg,base)

def apply(widget,boxes):
    adapts_ink(widget);boxes=list(boxes);res=previous(widget,boxes);typ=type(widget).__name__
    if typ not in ("Panel","Quick"):return res
    if not getattr(widget,"_optical_filter",None):
        widget._optical_filter=Cleanup(widget);widget.installEventFilter(widget._optical_filter)
    if mode=="stock" or not widget.isVisible() or not shell_shape.active():publish(widget,[],[]);return res
    # The shelf is ONE lens. The enlarged app icon graphics are independent foreground, not extra lenses.
    if typ=="Quick" and mode=="layered" and os.getenv("VETRA_TEST_PENUMBRA","1")=="1":
        # Extend only visible pixels for short contact shade. Input remains
        # the union of the original controls, so a clear gap never takes clicks.
        d=widget.devicePixelRatioF()
        win=shell_shape._display.create_resource_object("window",int(widget.winId()))
        extended=[row for rect,rad in boxes for row in shell_shape.coverage_spans(rect.x()-8,rect.y()-8,rect.width()+16,rect.height()+16,rad+8,d)]
        k=(int(widget.winId()),d,tuple((rect.x(),rect.y(),rect.width(),rect.height(),rad) for rect,rad in boxes))
        if k!=getattr(widget,"_lens_penumbra",None):
            from Xlib import X
            from Xlib.ext import shape
            win.shape_rectangles(shape.SO.Set,shape.SK.Bounding,X.Unsorted,0,0,extended)
            shell_shape._display.flush();widget._lens_penumbra=k
    shapes,guards=get_raster_boxes(widget,boxes[:1] if typ=="Panel" else boxes)
    publish(widget,shapes,guards);return res
material.live_coat=coat;shell_shape.apply=apply
runpy.run_path("shell.py",run_name="__main__")
