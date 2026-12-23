"""Native-end-to-end X11 test: private temporary Vetra only."""
import os,time,json,subprocess
from pathlib import Path
if os.getenv("VETRA_DISPOSABLE_X11_TEST")!="1" or not os.getenv("VETRA_GLASS_EVIDENCE"):raise SystemExit("use a disposable test session")
from Xlib import X,display
from Xlib.ext import shape
from PIL import Image,ImageDraw
d=display.Display();root=d.screen().root;cols,rows=d.screen().width_in_pixels,d.screen().height_in_pixels
state=Path.home()/".local/share/vetra/desktop.json";out=Path(os.environ["VETRA_GLASS_EVIDENCE"]);out.mkdir(parents=True,exist_ok=True)
original=json.loads(state.read_text())
def set_(**kw):
    dct=json.loads(state.read_text());dct.update(kw);p=state.with_suffix(".testing.tmp");p.write_text(json.dumps(dct));p.replace(state);time.sleep(1.35)
def wait(fn,t=4):
    end=time.monotonic()+t
    while time.monotonic()<end:
        result=fn()
        if result:return result
        time.sleep(.015)
    raise AssertionError(str(fn))
def locate():
    for w in root.query_tree().children:
        p=w.get_full_property(d.intern_atom("_NET_WM_NAME"),X.AnyPropertyType)
        if p and bytes(p.value).decode("utf8","replace")=="Vetra · Música":return w
win=wait(locate);cx=cols//2
def shape_rect():
    rs=win.shape_get_rectangles(shape.SK.Input).rectangles;g=win.get_geometry()
    l=min(r.x for r in rs);t=min(r.y for r in rs)
    return g.x+l,g.y+t,max(r.x+r.width for r in rs)-l,max(r.y+r.height for r in rs)-t
def pointer(x,y):root.warp_pointer(x,y);d.flush()
def key(k):subprocess.run(["xdotool","key",k],check=True)
def grab(box):
    x,y,w,h=box;i=root.get_image(x,y,w,h,X.ZPixmap,0xffffffff);return Image.frombytes("RGB",(w,h),i.data,"raw","BGRX")
def frame_board(frames,name):
    ww,hh=frames[0].size
    board=Image.new("RGB",(ww*2,hh*2+32),(24,24,24));draw=ImageDraw.Draw(board)
    for i,img in enumerate(frames):
        x,y=(i%2)*ww,(i//2)*(hh+16);board.paste(img,(x,y));draw.text((x+8,y+hh+2),("Repouso","Expansão","Em transição","Aberto")[i],fill="#f7f7f7")
    board.save(out/name)
def transition(style):
    pointer(8,rows-120);wait(lambda:shape_rect()[3]<=35);time.sleep(.12)
    start=shape_rect();assert abs(start[0]+start[2]/2-cols/2)<=1
    assert start[1]==(5 if style=="ilha" else 0),start
    # lower top corners of a pill do not occupy the first horizontal pixel row.
    rects=win.shape_get_rectangles(shape.SK.Input).rectangles
    top=next(r for r in rects if r.y==0)
    if style=="ilha":assert top.width<start[2]-8
    else:assert top.width>=start[2]-3
    shot_rect=(max(0,cx-289),0,min(578,cols),min(360 if cols<800 else 266,rows))
    samples=[(start,None)];images=[grab(shot_rect)]
    pointer(cx,start[1]+13);t0=time.monotonic()
    for _ in range(34):
        cur=shape_rect()
        if cur[3]>start[3] and cur!=samples[-1][0]:
            samples.append((cur,None))
            if len(images)==1 and start[3]+8<cur[3]<140:images.append(grab(shot_rect));first_h=cur[3]
            elif len(images)==2 and cur[3]>first_h+24:images.append(grab(shot_rect))
        if time.monotonic()-t0>.48:break
        time.sleep(.012)
    end=shape_rect();assert end[3]==152 and end[2]>start[2]*1.6,(start,end)
    assert len(samples)>=4 and len(images)==3,(samples,len(images));images.append(grab(shot_rect))
    assert all(abs(r[0]+r[2]/2-cols/2)<=1 and r[1]==start[1] for r,_ in samples)
    frame_board(images,f"morph-{style}-{cols}.png")
    print(style,"at",cols,"size progression",[(r[2],r[3]) for r,_ in samples],flush=True)
    pointer(8,rows-120);wait(lambda:shape_rect()[3]<100);pointer(cx,start[1]+13)
    wait(lambda:shape_rect()[3]==end[3]);key("Escape");wait(lambda:shape_rect()[3]<=35)
    pointer(8,rows-120)
try:
    set_(notch_style="notch",notch_size="normal",notch_trigger="hover",still=False)
    for style in ("notch","ilha"):
        set_(notch_style=style);transition(style)
    set_(notch_trigger="click",notch_size="compacto")
    w1=shape_rect()[2];pointer(cx,17);time.sleep(.3);assert shape_rect()[3]<=35
    subprocess.run(["xdotool","click","1"],check=True);wait(lambda:shape_rect()[3]==152)
    key("Escape");wait(lambda:shape_rect()[3]<=35)
    pointer(8,rows-120);set_(notch_size="largo");assert shape_rect()[2]>w1
    # A genuine former client receives focus back on Escape after native
    # keyboard controls. Merely toggling the shape did not achieve this.
    client=root.create_window(1,rows-35,3,3,0,d.screen().root_depth,X.InputOutput,X.CopyFromParent,override_redirect=True)
    client.map();client.set_input_focus(X.RevertToPointerRoot,X.CurrentTime);d.sync()
    key("super+f");wait(lambda:shape_rect()[3]==152);wait(lambda:getattr(d.get_input_focus().focus,"id",0)==win.id)
    time.sleep(.28)
    key("Escape");wait(lambda:shape_rect()[3]<=35);wait(lambda:getattr(d.get_input_focus().focus,"id",0)==client.id)
    # Enter the empty state using just the keyboard; Space launches the real native player.
    key("super+f");wait(lambda:shape_rect()[3]==152);key("space")
    def media_window():
        for w in root.query_tree().children:
            p=w.get_full_property(d.intern_atom("_NET_WM_NAME"),X.AnyPropertyType)
            if p and bytes(p.value).decode("utf8","replace")=="Multimédia":return w
    media=wait(media_window)
    from Xlib.protocol import event
    close=event.ClientMessage(window=media,client_type=d.intern_atom("WM_PROTOCOLS"),data=(32,[d.intern_atom("WM_DELETE_WINDOW"),X.CurrentTime,0,0,0]))
    media.send_event(close,event_mask=0);d.flush()
    wait(lambda:not media_window());wait(lambda:shape_rect()[3]<=35)
    client.destroy();d.sync()
    wait(lambda:shape_rect()[3]==24);wide=shape_rect()[2];set_(still=True);key("super+f");assert shape_rect()[3]==152
    print("VETRA_NOTCH_MORPH_OK",cols,rows,"collapsed compact/wide",w1,wide,flush=True)
finally:
    p=state.with_suffix(".testing.tmp");p.write_text(json.dumps(original));p.replace(state)
