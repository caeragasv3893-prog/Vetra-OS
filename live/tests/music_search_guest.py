"""Interaction with real shell and player; use only the CI disposable X11 login."""
import os, re, subprocess as sp, tempfile, time, wave
from pathlib import Path
assert os.environ.get("VETRA_DISPOSABLE_X11_TEST") == "1"
from Xlib import X, display, error
from Xlib.ext import shape
D=display.Display(); root=D.screen().root; title=D.intern_atom("_NET_WM_NAME")
def window(name):
    for w in root.query_tree().children:
        try:
            prop=w.get_full_property(title,X.AnyPropertyType)
            if prop and bytes(prop.value).decode("utf8","replace")==name and w.get_attributes().map_state==X.IsViewable:return w
        except error.XError:pass
def wait(check, why, timeout=9):
    end=time.monotonic()+timeout
    while time.monotonic()<end:
        v=check()
        if v:return v
        time.sleep(.07)
    raise RuntimeError("Missing "+why)
def cmd(*args):return sp.check_output(args,timeout=4,text=True)
def tap(k):cmd("xdotool","key",k)
search="Vetra · Pesquisa"
tap("Super_L");wait(lambda:window(search),"bare-Super native search")
tap("Escape");wait(lambda:not window(search),"search dismissed")
with tempfile.TemporaryDirectory(prefix="vetra-live-media-") as directory:
    track=Path(directory)/"VetraQA-MediaCheck.wav"
    with wave.open(str(track),"wb") as w:
        w.setparams((1,1,8000,0,"NONE","not compressed"));w.writeframes(bytes([128])*(8000*75))
    player=sp.Popen(["vetra","media",str(track)])
    try:
        def dbus(dest,path,method,*args):
            return cmd("gdbus","call","--session","--dest",dest,"--object-path",path,"--method",method,*args)
        def resolve():
            names=dbus("org.freedesktop.DBus","/org/freedesktop/DBus","org.freedesktop.DBus.ListNames")
            for n in re.findall(r"org\.mpris\.MediaPlayer2\.Vetra\.instance[0-9]+",names):
                if track.stem in props(n):return n
        def props(n):
            return dbus(n,"/org/mpris/MediaPlayer2","org.freedesktop.DBus.Properties.GetAll","org.mpris.MediaPlayer2.Player")
        source=wait(resolve,"tagged native MPRIS player",15);wait(lambda:"'Playing'" in props(source),"native playback")
        panel=wait(lambda:window("Vetra · Música"),"music panel");g=panel.get_geometry()
        tap("super+f")
        def tall():
            rs=panel.shape_get_rectangles(shape.SK.Input).rectangles
            return rs and max(r.y+r.height for r in rs)>120
        wait(tall,"keyboard-open music panel");time.sleep(.35)
        # Native Play/Pause is in the lower right of this actual widget.
        x=g.x+g.width-32-83+20;y=g.y+23+72+18
        cmd("xdotool","mousemove",str(x),str(y),"click","1")
        wait(lambda:"'Paused'" in props(source),"pause via the actual notch")
        cmd("xdotool","click","1");wait(lambda:"'Playing'" in props(source),"resume via the same control")
        tap("Escape");wait(lambda:not tall(),"music dismissed")
    finally:
        player.terminate()
        try:player.wait(3)
        except sp.TimeoutExpired:player.kill();player.wait()
print("VETRA_MUSIC_SEARCH_GUEST_OK")
