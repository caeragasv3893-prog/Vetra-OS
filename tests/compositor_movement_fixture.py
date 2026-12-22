"""Private-X-server-only native compositor fixture. Invoke via its isolated launcher.
Captured pixels belong exclusively to the synthetic windows created by this test.
"""
import json,os,signal,time,sys,resource
from pathlib import Path
from statistics import median
from PIL import Image,ImageStat
from Xlib import X,Xatom,display as xd
from PyQt6.QtWidgets import QApplication,QWidget
from PyQt6.QtCore import Qt
from PyQt6.QtGui import QPainter,QColor
from PyQt6.QtTest import QTest
from glass_session import GlassSession,OWNER,one
from glass_client import attach_surface

def main():
    if os.environ.get("DISPLAY")!=os.environ.get("VETRA_CREATED_TEST_DISPLAY") or not os.environ.get("VETRA_TEST_XPID"):
        raise SystemExit("Never run against an existing session; start a private Xvfb.")
    xp=int(os.environ["VETRA_TEST_XPID"])
    if not Path(f"/proc/{xp}/comm").read_text().strip() in {"Xvfb","Xorg"}:raise SystemExit("Expected disposable Xvfb")
    app=QApplication(['live-glass-fixture']);app.setStyle('Fusion')
    d=xd.Display();r=d.screen().root;depth=d.screen().root_depth
    # Fresh test display: absolutely no existing client window may be read.
    others=[x for x in r.query_tree().children if x.get_attributes().map_state!=X.IsUnmapped]
    if others:raise RuntimeError('Test server not empty')
    out=Path(os.environ['VETRA_TEST_OUT']);out.mkdir(exist_ok=True,parents=True)
    def create(bg,x):
        w=r.create_window(x,95,460,310,0,depth,X.InputOutput,X.CopyFromParent,background_pixel=bg,override_redirect=True)
        pattern=w.create_pixmap(460,310,depth);g=pattern.create_gc(foreground=bg)
        pattern.fill_rectangle(g,0,0,460,310);g.change(foreground=0xEEEEEE)
        for k in range(0,460,6):pattern.fill_rectangle(g,k,0,2,310)
        w.change_attributes(background_pixmap=pattern);g.free();w.map();return w
    warm=create(0xDD6C3B,50);cool=create(0x297EC1,570);d.sync()
    class Material(QWidget):
        def __init__(self,x,y,w,h,attach):
            f=Qt.WindowType
            super().__init__(None,f.FramelessWindowHint|f.Tool|f.BypassWindowManagerHint)
            self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground)
            self.live=False;self.count=0;self.events=[]
            if attach:self.sub=attach_surface(self,self.change)
            self.setGeometry(x,y,w,h);self.show()
        def change(self,value):self.live=value;self.events.append((value,time.monotonic()));self.update()
        def paintEvent(self,e):
            self.count+=1
            q=QPainter(self);q.fillRect(self.rect(),QColor(246,244,241,50) if self.live else QColor('#D9D9D8'))
            # Deliberately sharp black bars foreground of the real neutral material.
            q.fillRect(20,18,67,3,QColor('#181818'));q.fillRect(20,25,42,2,QColor('#242424'))
    overlay=Material(270,148,280,176,True)
    private=Material(590,180,120,100,True);private.setProperty("vetraPrivatePreview",True)
    # Separate transparent control, not tagged for blur. Physical stripes must
    # stay pixel-sharp here even while the eligible overlay is actually blurred.
    control=Material(120,320,120,58,False);control.live=True;control.update()
    class Desk:cfg={};live_glass_active=False
    desk=Desk();session=GlassSession(app,d,desk,[])
    def wait(fn,ms=5800):
        end=time.monotonic()+ms/1000
        while not fn() and time.monotonic()<end:QTest.qWait(16)
        assert fn(),(session.backend,session.active,overlay.live,session.proc.poll() if session.proc else None,overlay.events)
    wait(lambda:session.active and overlay.live)
    assert not private.live and one(r.get_full_property(d.intern_atom(OWNER),Xatom.WINDOW))==session.compositor_owner().id
    assert not d.create_resource_object("window",int(private.winId())).get_full_property(d.intern_atom("_VETRA_GLASS"),Xatom.CARDINAL)
    pp=session.proc.pid
    def snap(name):
        d.sync();QTest.qWait(110);dim=r.get_geometry()
        raw=r.get_image(0,0,dim.width,dim.height,X.ZPixmap,0xffffffff)
        im=Image.frombytes("RGB",(dim.width,dim.height),raw.data,"raw","BGRX")
        im.save(out/(name+'.png'));return im
    def mean(im,region):return [round(x,2) for x in ImageStat.Stat(im.crop(region)).mean]
    def noise(im,region):return [round(x,2) for x in ImageStat.Stat(im.crop(region)).stddev]
    box=(320,205,410,228);stripe=(185,344,230,348)
    a=snap('native-neutral-warm');na=noise(a,box);nr=noise(a,stripe)
    warm.configure(x=570);cool.configure(x=50);d.sync()
    b=snap('native-neutral-cool');ma=mean(a,box);mb=mean(b,box)
    assert ma[0]>mb[0]+45 and mb[2]>ma[2]+38,(ma,mb)
    assert nr[2]>23 and na[2]<nr[2]*.19,(na,nr)
    assert mean(a,(279,160,301,174))!=mean(b,(279,160,301,174))
    assert mean(a,(601,232,676,251))==mean(b,(601,232,676,251))
    # Unoptimized patterns are a bad frame benchmark: record real CPU only,
    # do not confuse test event rate with actual monitor refresh or latency.
    def cpu(pid):
        s=Path('/proc/'+str(pid)+'/stat').read_text().rsplit(')',1)[1].split()
        return (int(s[11])+int(s[12]))/os.sysconf('SC_CLK_TCK')
    def clocks():return cpu(pp),cpu(xp),time.monotonic(),overlay.count
    def sample(start):
        now=clocks();dur=now[2]-start[2]
        return dict(seconds=round(dur,3),picom_cpu_s=round(now[0]-start[0],3),xserver_cpu_s=round(now[1]-start[1],3),foreground_paints=now[3]-start[3])
    idle=clocks();QTest.qWait(1400);idle=sample(idle);assert idle['foreground_paints']==0
    active=clocks()
    for i in range(58):
        cool.configure(x=52+(i%18)*5);d.flush();QTest.qWait(23)
    active=sample(active)
    # Clearing a private/hidden opt-in updates a genuine app on its next native paint.
    overlay.setProperty("vetraNoGlass",True);wait(lambda:not overlay.sub.active)
    overlay.setProperty("vetraNoGlass",False);wait(lambda:overlay.sub.active)
    desk.cfg['solid_surfaces']=True
    wait(lambda:not session.active and not overlay.live and not session.compositor_owner(),1700)
    solid=snap('native-neutral-opaque');warm.configure(x=50);cool.configure(x=570);d.sync()
    again=snap('native-neutral-opaque-other');assert mean(solid,box)==mean(again,box)
    desk.cfg.clear();wait(lambda:session.active and overlay.live)
    # Only terminate this fixture's own child. Watch selection loss and app fallback.
    tick=time.monotonic();session.proc.terminate();wait(lambda:not overlay.live,1500)
    latency=(time.monotonic()-tick)*1000;QTest.qWait(850);assert not session.active and session.proc is None
    # Genuine external compositor already running: never replace/start/take credit.
    foreign=r.create_window(-3,-3,1,1,0,depth,X.InputOutput,X.CopyFromParent,override_redirect=True)
    foreign.set_selection_owner(session.selection,X.CurrentTime);d.sync()
    desk.cfg['solid_surfaces']=True;session.check();desk.cfg.clear();session.check()
    assert session.proc is None and not session.active and not overlay.live and session.compositor_owner().id==foreign.id
    result=dict(backend=session.backend,active_warm=ma,active_cool=mb,inside_std=na,unblurred_control_std=nr,
         idle=idle,moving=active,crash_to_opaque_ms=round(latency,1),tests="two real moving X windows, untagged stripes, private fallback, user opt-out, stale owner, foreign compositor")
    print(json.dumps(result,indent=2));(out/'measurements.json').write_text(json.dumps(result,indent=2))
    session.close();private.close();control.close();overlay.close();foreign.destroy();warm.destroy();cool.destroy();d.sync()
if __name__=="__main__":main()
