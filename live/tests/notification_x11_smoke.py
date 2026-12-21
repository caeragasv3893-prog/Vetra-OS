"""Run only on a fresh isolated X server with Vetra WM and shell, independent native clients."""
import os,subprocess,sys,time
from pathlib import Path
assert os.environ.get("VETRA_ISOLATED_TEST")=="1", "requires isolated native test display, not an actual session"
d=Path(__file__).resolve().parents[1]/"root/usr/local/share/vetra"; sys.path.insert(0,str(d))
from Xlib import X,XK,Xatom,display,protocol
from Xlib.ext import xtest
from PyQt6.QtWidgets import QApplication
from data import HOME,pack,recycle,restore,recycled,modify
from inbox import local
app=QApplication(["vetra-test-reader"]); conn=display.Display(); root=conn.screen().root
out=Path(sys.argv[1]); processes=[]
def prop(s): 
    v=root.get_full_property(conn.intern_atom(s),X.AnyPropertyType)
    return list(v.value) if v is not None else []
def until(f,t=6):
    end=time.monotonic()+t
    while time.monotonic()<end:
        app.processEvents()
        if f(): return
        time.sleep(.025)
    raise AssertionError(str(f))
def signal(target,kind,value):
    msg=protocol.event.ClientMessage(window=target,client_type=conn.intern_atom(kind),data=(32,[value,0,0,0,0]))
    root.send_event(msg,event_mask=X.SubstructureRedirectMask|X.SubstructureNotifyMask); conn.sync()
def key(name,down):
    xtest.fake_input(conn,X.KeyPress if down else X.KeyRelease,conn.keysym_to_keycode(XK.string_to_keysym(name))); conn.sync()
def tap(name): key(name,True); key(name,False)
def launch(mark,*cmd):
    old=set(prop("_NET_CLIENT_LIST"))
    processes.append(subprocess.Popen([sys.executable,*map(str,cmd)],cwd=d))
    until(lambda:len(set(prop("_NET_CLIENT_LIST"))-old)>0); return (set(prop("_NET_CLIENT_LIST"))-old).pop()
def screenshot(stem):
    time.sleep(.35); p=app.primaryScreen().grabWindow(0); assert not p.isNull() and p.save(str(out/(stem+".png")))
def is_hidden(i):
    w=conn.create_resource_object("window",i); v=w.get_full_property(conn.intern_atom("_NET_WM_STATE"),X.AnyPropertyType)
    return v is not None and conn.intern_atom("_NET_WM_STATE_HIDDEN") in v.value
try:
    until(lambda:prop("_NET_SUPPORTING_WM_CHECK"))
    until(lambda:(Path(os.environ["XDG_RUNTIME_DIR"])/"vetra-ready").is_file())
    doc=HOME/"Documentos"; doc.mkdir(exist_ok=True)
    file=doc/"Caderno de projeto.txt"; file.write_text("Verificação da sessão de teste Vetra.\n")
    folder=HOME/"Ambiente de Trabalho"; folder.mkdir(exist_ok=True)
    filecopy=folder/"Rascunho.txt"; filecopy.write_text("Teste.")
    pack([file]); recycle([filecopy]); restore(recycled()[0][2]); local().mark()
    modify(quiet=True)
    local().mark(local().latest()["id"],False)
    notes=launch("Notas",d/"apps.py","notes",file); until(lambda:prop("_NET_ACTIVE_WINDOW")==[notes])
    signal(root,"_NET_CURRENT_DESKTOP",1); until(lambda:prop("_NET_CURRENT_DESKTOP")==[1])
    files=launch("Ficheiros",d/"files.py",doc); until(lambda:prop("_NET_ACTIVE_WINDOW")==[files])
    signal(conn.create_resource_object("window",notes),"WM_CHANGE_STATE",3)
    until(lambda:is_hidden(notes))
    center=launch("Calendário",d/"apps.py","agenda"); until(lambda:prop("_NET_ACTIVE_WINDOW")==[center])
    subprocess.run([sys.executable,str(Path(__file__).with_name("notification_panel_x11.py")),str(out)],check=True)
    key("Alt_L",True); tap("Tab"); until(lambda:len(prop("_VETRA_SWITCHER"))>=4)
    assert prop("_VETRA_SWITCHER")[0]==files and prop("_NET_ACTIVE_WINDOW")==[center],"MRU/early focus"
    tap("Right"); until(lambda:prop("_VETRA_SWITCHER")[0]==notes)
    screenshot("alt-tab")
    key("Alt_L",False)
    until(lambda:prop("_NET_ACTIVE_WINDOW")==[notes] and prop("_NET_CURRENT_DESKTOP")==[0] and not is_hidden(notes))
    key("Alt_L",True); key("Shift_L",True); tap("Tab"); key("Shift_L",False)
    until(lambda:len(prop("_VETRA_SWITCHER"))>=4)
    tap("Escape"); key("Alt_L",False); until(lambda:not prop("_VETRA_SWITCHER"))
    assert prop("_NET_ACTIVE_WINDOW")==[notes] and prop("_NET_CURRENT_DESKTOP")==[0]
    # Super+Shift moves the active client without taking the entire user to its destination.
    def space_of(i):
        w=conn.create_resource_object("window",i)
        v=w.get_full_property(conn.intern_atom("_NET_WM_DESKTOP"),Xatom.CARDINAL)
        return int(v.value[0]) if v is not None and len(v.value) else -1
    key("Super_L",True); key("Shift_L",True); tap("3"); key("Shift_L",False); key("Super_L",False)
    until(lambda:space_of(notes)==2 and prop("_NET_CURRENT_DESKTOP")==[0])
    signal(conn.create_resource_object("window",notes),"_NET_WM_DESKTOP",0)
    until(lambda:space_of(notes)==0)
    tasks=launch("Tarefas",d/"apps.py","tasks")
    until(lambda:prop("_NET_ACTIVE_WINDOW")==[tasks])
    screenshot("tasks")
    # Inspect the widget model on the isolated X server with real managed clients.
    from task_library import TaskLibrary
    desk=TaskLibrary(None); desk.refresh()
    assert {notes,files,center}.issubset(desk.ids),desk.ids
    desk.places[1].click(); assert files in desk.ids and center in desk.ids and notes not in desk.ids
    assert desk.jump.isVisibleTo(desk) and any(b.maps for b in desk.places)
    desk.jump.click();until(lambda:prop("_NET_CURRENT_DESKTOP")==[1])
    desk.clear.click();assert {notes,files,center}.issubset(desk.ids)
    signal(root,"_NET_CURRENT_DESKTOP",0);until(lambda:prop("_NET_CURRENT_DESKTOP")==[0])
    print("PASS: actual window map, workspace filter/all and selected workspace navigation")
    print("PASS: native centre, Alt+Tab MRU/Right, focus retained while browsing, release restores minimized window across desktops, Shift+Tab/Escape cancel, move via Super+Shift and EWMH, native Tarefas")
finally:
    key("Alt_L",False); key("Shift_L",False)
    for p in processes:
        p.terminate()
        try:p.wait(2)
        except subprocess.TimeoutExpired:p.kill()
