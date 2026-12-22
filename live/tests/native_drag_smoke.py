"""Disposable-Xvfb regression of native drags, mask bounds, fallback shadows, and stacking.
Supply private SRC, OUT, HOME, LIVE=0/1, QT_SCALE_FACTOR, VETRA_DND_DISPLAY,
VETRA_DND_XPID. Set EXPECT_FIXED=1 and STACK_TEST=1 for all acceptance checks.
Only a fresh synthetic 1920x1200 Vetra test desktop is allowed.
"""
from pathlib import Path
import os,sys,time,json,subprocess
from PIL import Image,ImageStat,ImageChops
from Xlib import X,Xatom,display,ext
from Xlib.ext import xtest,shape
from Xlib.protocol import event
# Only read pixels/launch clients on an isolated test server created by the caller.
if os.environ.get('DISPLAY')!=os.environ.get('VETRA_DND_DISPLAY') or 'VETRA_DND_XPID' not in os.environ:raise SystemExit('Start a private Xvfb fixture, never a personal desktop')
if Path('/proc/'+os.environ['VETRA_DND_XPID']+'/comm').read_text().strip()!='Xvfb':raise SystemExit('Disposable Xvfb required')
S=Path(os.environ['SRC']);O=Path(os.environ['OUT']);D=display.Display();R=D.screen().root
physical=(R.get_geometry().width,R.get_geometry().height);ratio=float(os.environ['QT_SCALE_FACTOR'])
def full():
 w,h=physical;raw=R.get_image(0,0,w,h,X.ZPixmap,0xffffffff);return Image.frombytes('RGB',(w,h),raw.data,'raw','BGRX')
def area(rect):
 x,y,w,h=rect;raw=R.get_image(x,y,w,h,X.ZPixmap,0xffffffff);return Image.frombytes('RGB',(w,h),raw.data,'raw','BGRX')
def geo(win):
 g=win.get_geometry();return g.x,g.y,g.width,g.height
def configure(win,x,y,w,h):
 win.configure(x=x,y=y,width=w,height=h);D.flush()
def clickAt(px,py):xtest.fake_input(D,X.MotionNotify,x=px,y=py);xtest.fake_input(D,X.ButtonPress,detail=1);D.sync()
def move(px,py):xtest.fake_input(D,X.MotionNotify,x=px,y=py);D.sync()
def release():xtest.fake_input(D,X.ButtonRelease,detail=1);D.sync()
def dist(a,b):return round(sum(ImageStat.Stat(ImageChops.difference(a,b)).mean)/3,2)
def client(pid):
 for i in range(90):
  prop=R.get_full_property(D.intern_atom('_NET_CLIENT_LIST'),Xatom.WINDOW)
  for xid in prop.value if prop else []:
   w=D.create_resource_object('window',xid); p=w.get_full_property(D.intern_atom('_NET_WM_PID'),Xatom.CARDINAL)
   if p is not None and int(p.value[0])==pid:return w
  time.sleep(.025)
 raise RuntimeError('No real native window')
assert physical==(1920,1200)
cm=D.intern_atom('_NET_WM_CM_S0'); live=bool(D.get_selection_owner(cm));print('live compositor?',live,flush=True)
assert live==bool(int(os.environ['LIVE']))
preclients=R.get_full_property(D.intern_atom('_NET_CLIENT_LIST'),Xatom.WINDOW)
assert preclients is None or not len(preclients.value),'Only an otherwise empty test desktop is allowed' 
for app in ('files','notes'):
 doc=Path.home()/'Documentos';doc.mkdir(exist_ok=True)
 appcmd=[str(S/'files.py'),str(doc)] if app=='files' else [str(S/'apps.py'),'notes']
 x,y,w,h=160,180,820,545
 ex,ey=680,290;ox=ex-x;oy=ey-y
 sh=(x+17,y+h+4,150,6); old=(x+80,y+210,100,30);new=(ex+68,ey+h+5,150,6)
 time.sleep(.8);base=full();base.save(O/f'{app}-baseline.png')
 p=subprocess.Popen([sys.executable,*appcmd],stdout=subprocess.DEVNULL);win=client(p.pid)
 try:
  time.sleep(.6);configure(win,x,y,w,h);time.sleep(.8);g=geo(win);print(app,'original',g,flush=True)
  x,y,w,h=g;sh=(x+75,y+h+4,135,6);new=(x+ox+68,y+oy+h+5,130,6);old=(x+80,y+210,100,30)
  def basearr(q):return base.crop((q[0],q[1],q[0]+q[2],q[1]+q[3]))
  oldbase=basearr(old);shbase=basearr(sh);newbase=basearr(new)
  pre=full();pre.save(O/f'{app}-before.png'); beforeShadow=dist(area(sh),shbase)
  body1=(x+w-120,y+h-104,80,40);prebody=area(body1)
  # Titlebar at the blank trailing, non-interactive area before the outer resize border.
  chosen=False
  for frac in (.90,.63,.54,.42,.27):
   ax,ay=x+int(w*frac),y+int(13*ratio);clickAt(ax,ay);move(ax+25,ay+4);time.sleep(.035)
   if geo(win)[:2]!=(x,y):chosen=True;break
   release();time.sleep(.08)
  if not chosen:raise AssertionError(('caption did not move',app,geo(win)))
  move(ax+ox,ay+oy)
  end=time.monotonic()+.6
  while geo(win)[:2]!=(ex,ey) and time.monotonic()<end:time.sleep(.002)
  g2=geo(win); tick=time.monotonic(); samples=[]; mid=None
  for when in (0,.018,.045,.080,.13,.2,.3,.45,.65):
   time.sleep(max(0,tick+when-time.monotonic()))
   t=round((time.monotonic()-tick)*1000)
   # Geometry notifications precede presentation under a busy compositor; do
   # not call an entire frame late device rendering a shadow-only regression.
   # Measure composited document arrival separately from the WM geometry.
   seen=dist(area((g2[0]+w-120,g2[1]+h-104,80,40)),prebody)<1
   samples.append((t,dist(area(old),oldbase),dist(area(sh),shbase),dist(area(new),newbase),seen))
   if when==.045 and os.getenv('SIMUL_FRAME_CAPTURE')=='1':mid=full()
  release();time.sleep(.15);final=full();final.save(O/f'{app}-moved.png')
  if mid:mid.save(O/f'{app}-moving.png')
  afterbody=area((g2[0]+w-120,g2[1]+h-104,80,40))
  print(app,'moved',g2,'oldshadow',beforeShadow,'old footprint residual, old edge residual, new edge shadow:',samples,'document pixels delta',dist(prebody,afterbody),flush=True)
  before_shape=win.shape_get_rectangles(shape.SK.Bounding).rectangles
  # The bottom-right corner is intentionally clipped. Drag each real edge separately.
  a,b=g2[0]+w-2,g2[1]+h//2;clickAt(a,b);time.sleep(.04);move(a+99,b);time.sleep(.13);release();time.sleep(.08);a,b=g2[0]+w//2,g2[1]+h-2;clickAt(a,b);time.sleep(.04);move(a,b+60);time.sleep(.13);release();time.sleep(.45);g3=geo(win)
  after_shape=win.shape_get_rectangles(shape.SK.Bounding).rectangles
  print('resize',g2,g3,'Xshape bounding extent',max((r.x+r.width for r in after_shape),default=0),max((r.y+r.height for r in after_shape),default=0),flush=True)
  assert abs(g2[0]-ex)<=2 and abs(g2[1]-ey)<=2 and max(abs(n-m) for n,m in zip(g2[2:],g[2:]))<=1
  assert g3[2]>g2[2]+85 and g3[3]>g2[3]+50
  assert max(r.x+r.width for r in after_shape)in (g3[2],g3[2]+1) and max(r.y+r.height for r in after_shape) in (g3[3],g3[3]+1),g3
  if os.getenv('EXPECT_FIXED')=='1':
   presented=[r for r in samples if r[4]]
   assert beforeShadow>2 and presented, samples
   # A single presentation may precede the event-driven fallback shadow by
   # one repaint. Any settled or persistent residual after that is a failure.
   first=presented[0][0]
   assert any(t-first>=75 for t,_,_,_,seen in presented)
   assert all(abs(oldbody)<1 and abs(oldedge)<1 and newshadow>2 for t,oldbody,oldedge,newshadow,seen in presented if t-first>=75),samples
   assert dist(prebody,afterbody)<=1
  (O/f'{app}.json').write_text(json.dumps(dict(rect=[g,g2,g3],beforeShadow=beforeShadow,samples=samples,documentDelta=dist(prebody,afterbody))))
  if os.getenv('STACK_TEST')=='1':
   def until(f):
    for i in range(120):
     if f():return
     time.sleep(.015)
    raise AssertionError('stack condition did not settle')
   def activeid():
    a=R.get_full_property(D.intern_atom('_NET_ACTIVE_WINDOW'),Xatom.WINDOW);return int(a.value[0]) if a else 0
   def client_msg(n,v):
    a=event.ClientMessage(window=win,client_type=D.intern_atom(n),data=(32,list(v)))
    R.send_event(a,event_mask=X.SubstructureRedirectMask|X.SubstructureNotifyMask);D.flush()
   def anchors():
    a=R.get_full_property(D.intern_atom('_VETRA_SHELL_ANCHORS'),Xatom.WINDOW);assert a
    return set(int(i) for i in a.value)
   def relation(under):
    tree=R.query_tree().children;ids=[w.id for w in tree];vis=[i for i in anchors() if i in ids and D.create_resource_object('window',i).get_attributes().map_state==X.IsViewable]
    return bool(vis and all((ids.index(win.id)<ids.index(i))==under for i in vis))
   configure(win,50,48,1800,1150);time.sleep(.12);client_msg('_NET_ACTIVE_WINDOW',[1,0,0,0,0]);until(lambda:relation(True))
   assert activeid()==win.id,'shell stole keyboard focus';assert int(D.get_input_focus().focus.id)==win.id
   # Deliberately cover the shelf from behind; a genuine desktop remains above.
   full().save(O/f'{app}-oversize-below-Dock.png')
   client_msg('_NET_WM_STATE',[1,D.intern_atom('_NET_WM_STATE_FULLSCREEN'),0,1,0]);until(lambda:relation(False))
   assert geo(win)==(0,0,1920,1200);assert activeid()==win.id
   client_msg('_NET_WM_STATE',[0,D.intern_atom('_NET_WM_STATE_FULLSCREEN'),0,1,0]);until(lambda:relation(True))
   assert activeid()==win.id
   client_msg('_NET_WM_STATE',[1,D.intern_atom('_NET_WM_STATE_MAXIMIZED_VERT'),D.intern_atom('_NET_WM_STATE_MAXIMIZED_HORZ'),1,0]);until(lambda:geo(win)[1]>0 and geo(win)[0]==0 and geo(win)[2]==1920)
   assert relation(True) and geo(win)[1]+geo(win)[3]<1200
   # Unmap from WM (minimize); ensure original location and old shadow return
   # to baseline, not simply hidden by another client.
   client_msg('WM_CHANGE_STATE',[3,0,0,0,0]);until(lambda:win.get_attributes().map_state!=X.IsViewable);time.sleep(.12)
   assert dist(area(old),oldbase)<1
   print('stack real normal<dock, full>dock, restored/max<dock, keyboard remains on app, minimize clears shadow: PASS')
 finally:p.terminate();p.wait(timeout=2)
