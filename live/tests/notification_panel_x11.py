"""Disposable-session integration: click the real shell bell and drive its real D-Bus inbox."""
import os,subprocess,sys,time
from pathlib import Path
assert os.environ.get("VETRA_ISOLATED_TEST")=="1","only run against a disposable test session"
from Xlib import X,XK,error,display
from Xlib.ext import xtest
from PyQt6.QtWidgets import QApplication
rootdir=Path(__file__).resolve().parents[1]
src=rootdir if (rootdir/"inbox.py").exists() else rootdir/"root/usr/local/share/vetra";sys.path.insert(0,str(src))
from inbox import local
from data import prefs,modify
c=display.Display();root=c.screen().root; app=QApplication(["vetra-panel-probe"])
def wait(f,t=5):
    end=time.monotonic()+t
    while time.monotonic()<end:
        app.processEvents()
        if f():return
        time.sleep(.025)
    raise AssertionError(str(f))
def val(w,name):
    p=w.get_full_property(c.intern_atom(name),X.AnyPropertyType);return p.value if p else []
def find(title):
    for w in root.query_tree().children:
        try:
            if w.get_attributes().map_state==X.IsViewable and bytes(val(w,"_NET_WM_NAME")).decode("utf8","replace")==title:return w
        except error.XError:pass
def click(x,y):
    xtest.fake_input(c,X.MotionNotify,x=x,y=y);xtest.fake_input(c,X.ButtonPress,1);xtest.fake_input(c,X.ButtonRelease,1);c.sync()
def tap(k):
    code=c.keysym_to_keycode(XK.string_to_keysym(k));xtest.fake_input(c,X.KeyPress,code);xtest.fake_input(c,X.KeyRelease,code);c.sync()
def bell():
    for w in root.query_tree().children:
        try:
            r=w.get_geometry()
            if r.x>root.get_geometry().width//2 and r.y<15 and 15<r.height<60 and c.intern_atom("_NET_WM_WINDOW_TYPE_DOCK") in val(w,"_NET_WM_WINDOW_TYPE"):
                click(r.x+22,r.y+r.height//2);return
        except error.XError:pass
    raise AssertionError("top status cluster unavailable")
def call(dest,path,method,*args):
    return subprocess.check_output(["gdbus","call","--session","--dest",dest,"--object-path",path,"--method",method,*args],text=True,timeout=4)
def notify(msg):
    raw=call("org.freedesktop.Notifications","/org/freedesktop/Notifications","org.freedesktop.Notifications.Notify","Calendário","0","",msg,"Reunião de projeto", "[]","{}","0")
    return int(raw.split("uint32 ")[1].split(",")[0])
def saver(active):
    call("org.freedesktop.ScreenSaver","/org/freedesktop/ScreenSaver","org.freedesktop.ScreenSaver.SetQAState","true" if active else "false")
def panel():return find("Notificações do painel")
def banner():return find("Aviso do painel")
def ids():return list(val(root,"_NET_CLIENT_LIST"))
def first_frame_keyboard():
    # Use an inert text field rather than risk a Delete in an underlying file
    # manager. The trigger is X11 MapNotify, not a sleep or a reported-ready flag.
    import select
    from PyQt6.QtCore import Qt
    from PyQt6.QtWidgets import QLineEdit
    class FocusTarget(QLineEdit):
        leaked=False;returned=False
        def keyPressEvent(self,event):
            if event.key()==Qt.Key.Key_Delete:self.leaked=True
            if event.key()==Qt.Key.Key_Z:self.returned=True
            super().keyPressEvent(event)
    if panel():tap("Escape");wait(lambda:not panel())
    sink=FocusTarget();sink.setWindowTitle("QA: janela de foco");sink.show();sink.raise_();sink.activateWindow()
    old=root.get_attributes().your_event_mask
    marker=None
    try:
        wait(lambda:list(val(root,"_NET_ACTIVE_WINDOW"))==[int(sink.winId())])
        root.change_attributes(event_mask=old|X.SubstructureNotifyMask);c.sync()
        while c.pending_events():c.next_event()
        modify(quiet=True);marker=notify("Verificação de foco do sino")
        wait(lambda:db.latest()["id"]==marker)
        bell()
        deadline=time.monotonic()+5;mapped=False
        while not mapped and time.monotonic()<deadline:
            if not c.pending_events():
                select.select([c.fileno()],[],[],max(0,deadline-time.monotonic()))
            while c.pending_events():
                event=c.next_event()
                if event.type==X.MapNotify:
                    try:mapped=bytes(val(event.window,"_NET_WM_NAME")).decode("utf8","replace")=="Notificações do painel"
                    except error.XError:pass
                    if mapped:break
        assert mapped,"notification popup never mapped"
        tap("Delete")
        wait(lambda:sink.leaked or not db.db.execute("SELECT 1 FROM messages WHERE id=?",(marker,)).fetchone())
        assert not sink.leaked,"Delete reached the underlying app on popup map"
        tap("Escape");wait(lambda:not panel())
        tap("z");wait(lambda:sink.returned)
    finally:
        if panel():tap("Escape");wait(lambda:not panel())
        root.change_attributes(event_mask=old);c.sync()
        if marker:db.dismiss(marker)
        sink.close();app.processEvents()
    print("PASS: first-frame Delete reaches only the popup; keyboard returned to original app after Esc")
db=local(); previous=prefs().get("quiet",False); existing=ids(); initial_focus=list(val(root,"_NET_ACTIVE_WINDOW")); n=None;hidden=None
try:
    modify(quiet=True)
    n=notify("Revisão do projeto");wait(lambda:db.latest()["id"]==n)
    bell();wait(panel);w=panel();g=w.get_geometry()
    assert w.get_attributes().override_redirect and w.id not in ids() and ids()==existing
    assert g.x+g.width>root.get_geometry().width-32 and 20<g.y<100,(g.x,g.y)
    if len(sys.argv)>1:
        time.sleep(.3);app.primaryScreen().grabWindow(0).save(str(Path(sys.argv[1])/"notificacoes-sino.png"))
    tap("Return");wait(lambda:not db.db.execute("SELECT unread FROM messages WHERE id=?",(n,)).fetchone()[0])
    tap("Escape");wait(lambda:not panel());assert ids()==existing and list(val(root,"_NET_ACTIVE_WINDOW"))==initial_focus
    bell();wait(panel);click(8,root.get_geometry().height//2);wait(lambda:not panel())
    bell();wait(panel);bell();wait(lambda:not panel());assert ids()==existing
    bell();wait(panel)
    tap("Delete");wait(lambda:not db.db.execute("SELECT 1 FROM messages WHERE id=?",(n,)).fetchone())
    if os.getenv("VETRA_TEST_SCREENSAVER")=="1":
        saver(True);wait(lambda:not panel());modify(quiet=False)
        hidden=notify("Marcador de sessão bloqueada");bell();time.sleep(.7);assert not panel() and not banner()
        saver(False);time.sleep(.75);assert not panel() and not banner()
        bell();wait(panel);assert db.latest()["id"]==hidden
        print("PASS: real isolated bus, ScreenSaver.ActiveChanged suppresses open panel and banner, no replay afterwards; this is not physical greeter authentication")
    first_frame_keyboard()
    print("PASS: genuine D-Bus Notify; top-right override-redirect; no EWMH client; Enter reads, Delete dismisses, Esc/outside/bell toggle close")
finally:
    if panel():tap("Escape")
    for value in (n,hidden):
        if value:db.dismiss(value)
    modify(quiet=previous)
