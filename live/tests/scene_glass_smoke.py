"""Opt-in compositor QA: ONLY on a new private synthetic X display.
Never run on a personal desktop. Driver must start Vetra (with project picom),
then explicitly set VETRA_DISPOSABLE_X11_TEST=1 and VETRA_GLASS_EVIDENCE.
The sole background client is created here; the product never reads screen pixels.
"""
import json,os,sys,time,statistics,subprocess
from pathlib import Path
if os.getenv("VETRA_DISPOSABLE_X11_TEST")!="1" or not os.getenv("VETRA_GLASS_EVIDENCE"):
    raise SystemExit("use a disposable Vetra test display")
from PIL import Image,ImageStat
from Xlib import X,Xatom,display
d=display.Display();root=d.screen().root;cols,rows=d.screen().width_in_pixels,d.screen().height_in_pixels
assert (cols,rows)==(1920,1200),"1920×1200 synthetic geometry required"
out=Path(os.environ["VETRA_GLASS_EVIDENCE"]);out.mkdir(exist_ok=True,parents=True)
def shoot(name):
    d.sync();time.sleep(.18)
    image=root.get_image(0,0,cols,rows,X.ZPixmap,0xffffffff)
    frame=Image.frombytes("RGB",(cols,rows),image.data,"raw","BGRX")
    frame.save(out/(name+".png"));return frame
def wait(fn):
    deadline=time.monotonic()+7
    while time.monotonic()<deadline:
        v=fn()
        if v:return v
        time.sleep(.09)
    raise AssertionError("timed out: "+str(fn))
cm=d.intern_atom("_NET_WM_CM_S0")
assert wait(lambda:d.get_selection_owner(cm)),"compositor unavailable"
def clients():return list(root.query_tree().children)
def desktop():
    for w in clients():
        g=w.get_geometry()
        if g.x==0 and g.y==0 and g.width==cols and g.height==rows and w.get_attributes().map_state==X.IsViewable:return w
desk=wait(desktop);under=root.create_window(0,0,cols*2,rows,0,d.screen().root_depth,X.InputOutput,X.CopyFromParent,background_pixel=0,override_redirect=True)
under.set_wm_name("Vetra QA · synthetic calibration");gc=under.create_gc(foreground=0x203040)
under.map();under.configure(sibling=desk,stack_mode=X.Above)
def color(x,w,c):
    gc.change(foreground=c);under.fill_rectangle(gc,x,0,w,rows)
def pattern(start,back,front):
    color(start,cols,back);gc.change(foreground=front)
    # 4px period rejects plain transparency even when tinted very strongly.
    for x in range(start,start+cols,4):under.fill_rectangle(gc,x,0,2,rows)
def shot(name):return shoot(name)
def avg(im,rect):return tuple(round(x,2) for x in ImageStat.Stat(im.crop(rect)).mean)
def sd(im,rect):return ImageStat.Stat(im.crop(rect)).stddev
pattern(0,0x243241,0x9dd1eb);pattern(cols,0x823d20,0xffbc83);under.configure(x=0);d.sync()
subprocess.run(["xdotool","mousemove","1758","17","click","1"],check=True);time.sleep(.6)
a=shot("scene-cool");under.configure(x=-cols);d.sync();b=shot("scene-warm")
# Same real shell foreground, no exposure/move/repaint request is sent to it.
# Both ROIs lie away from buttons' artwork and visual boundaries.
cc=(1622,94,1720,99);dock=(930,1184,983,1187);bare=(1300,95,1360,100)
for name,box in (("CC",cc),("Dock",dock)):
    aa,bb=avg(a,box),avg(b,box)
    ref,soft=sd(a,bare)[0],sd(a,box)[0]
    print(name,"ROI",box,"cool",aa,"warm",bb,"stripe SD",round(soft,2),"bare",round(ref,2),flush=True)
    assert bb[0]-aa[0]>=17 and aa[2]-bb[2]>=14,(name,aa,bb)
    assert ref>50 and soft<ref*.11,(name,ref,soft)
color(0,2*cols,0xffffff);d.sync();white=shot("scene-white")
color(0,2*cols,0x000000);d.sync();black=shot("scene-black")
print("CC white/black substrate",avg(white,cc),avg(black,cc),flush=True)
# Contrast must follow the actual new polarity, not an assumed dark slab.
# Read the *photographed* solid interiors of a real 'Rede' label in the native
# popup; Qt palette properties alone could pass even if the foreground vanished.
state=Path.home()/".local/share/vetra/desktop.json";cfg=json.loads(state.read_text())
night=cfg.get("theme") in {"Noite","Ameixa"}
def lumin(rgb):
    rgb=[v/255 for v in rgb]
    cs=[v/12.92 if v<=.04045 else ((v+.055)/1.055)**2.4 for v in rgb]
    return cs[0]*.2126+cs[1]*.7152+cs[2]*.0722
def contrast(a,b):
    hi,lo=sorted([lumin(a),lumin(b)],reverse=True)
    return (hi+.05)/(lo+.05)
for im in (white,black):
    bg=avg(im,cc)
    patch=im.crop((1647,47,1706,78))
    label=sorted((patch.getpixel((x,y)) for x in range(patch.width) for y in range(patch.height)),key=lumin)
    # Fifth most extreme: several stroke cores must actually be visible.
    ink=label[-5 if night else 4]
    assert contrast(ink,bg)>=4.5,("native CC label",ink,bg)
assert 96<=max(abs(i-j) for i,j in zip(avg(white,cc),avg(black,cc)))<=145
# Wallpaper-aware top-bar ink does not secretly sample application windows.
# Change the *real user's wallpaper preference* only inside this disposable
# fixture. Compare native glyphs on both solid polarities, with no outline.
under.unmap();d.sync()
try:
    backs={}
    for point in (0,255):
        path=out/("menu-calibration-%d.png"%point)
        Image.new("RGB",(32,32),(point,)*3).save(path)
        fixture=dict(cfg,wall=str(path),theme="Pérola",night=False)
        temp=state.with_suffix(".testing.tmp");temp.write_text(json.dumps(fixture));temp.replace(state);time.sleep(2.)
        backs[point]=shot("menu-wall-%d"%point)
        target=avg(backs[point],(680,100,705,115))
        assert max(abs(j-point) for j in target)<5,("actual wallpaper not changed",target)
    for crop in ((46,3,121,29),(135,3,278,29),(1750,3,1905,29)):
        light=backs[255].crop(crop).convert("L").histogram();dark=backs[0].crop(crop).convert("L").histogram()
        assert sum(light[:118])>18 and sum(dark[175:])>18,(crop,"menu ink is lost")
finally:
    temp=state.with_suffix(".testing.tmp");temp.write_text(json.dumps(cfg));temp.replace(state);time.sleep(1.7)
    under.map();under.configure(sibling=desk,stack_mode=X.Above);d.sync()
owner=d.get_selection_owner(cm)
cmprop=owner.get_full_property(d.intern_atom("_NET_WM_PID"),Xatom.CARDINAL);assert cmprop
shellpid=int(os.environ.get("VETRA_TEST_SHELL_PID","0"));hertz=os.sysconf("SC_CLK_TCK")
def cpu(pid):
    ticks=Path(f"/proc/{pid}/stat").read_text().rsplit(")",1)[1].split()
    return (int(ticks[11])+int(ticks[12]))/hertz
def timed(move):
    pid=int(cmprop.value[0]);c0=cpu(pid);s0=cpu(shellpid) if shellpid else 0
    start=time.monotonic();n=0
    while time.monotonic()-start<1.6:
        if move:under.configure(x=-cols//2+((n%40)-20)*3);d.flush()
        n+=1;time.sleep(.033)
    return dict(seconds=round(time.monotonic()-start,3),picom_cpu_s=round(cpu(pid)-c0,3),shell_cpu_s=round(cpu(shellpid)-s0,3) if shellpid else None)
# Restore visible stripes before motion timing; moving a uniform black plane
# is not a representative live blur workload.
pattern(0,0x243241,0x9dd1eb);pattern(cols,0x823d20,0xffbc83);under.configure(x=0);d.sync();time.sleep(.12)
print("Local Xvfb/XRender process CPU (not GPU or FPS):",json.dumps({"idle":timed(False),"moving":timed(True)}),flush=True)
under.configure(x=-cols);d.sync()
state=Path.home()/".local/share/vetra/desktop.json";cfg=json.loads(state.read_text())
try:
    def change(**opts):
        copy=dict(cfg,**opts);temp=state.with_suffix(".testing.tmp");temp.write_text(json.dumps(copy));temp.replace(state);time.sleep(1.6)
    change(solid_surfaces=True);wait(lambda:not d.get_selection_owner(cm))
    color(0,cols*2,0xffffff);d.sync();one=shot("opaque-white")
    color(0,cols*2,0x000000);d.sync();two=shot("opaque-black")
    for box in (cc,dock):assert max(abs(i-j) for i,j in zip(avg(one,box),avg(two,box)))<=1
finally:
    temp=state.with_suffix(".testing.tmp");temp.write_text(json.dumps(cfg));temp.replace(state)
gc.free();under.destroy();d.sync()
print("VETRA_REAL_MOVING_BACKGROUND_OK",flush=True)
