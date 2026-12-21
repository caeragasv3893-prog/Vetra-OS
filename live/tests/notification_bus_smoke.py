"""Run inside a fresh private session bus, with the Vetra notification service running."""
from pathlib import Path
import sys,time
base=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(base if (base/"inbox.py").is_file() else base/"root/usr/local/share/vetra"))
from gi.repository import Gio,GLib
from inbox import local
book=local()
bus=Gio.bus_get_sync(Gio.BusType.SESSION,None)
iface="org.freedesktop.Notifications"; path="/org/freedesktop/Notifications"; closed=[]
def call(method,args=None):
    return bus.call_sync(iface,path,iface,method,args,None,Gio.DBusCallFlags.NONE,1200,None).unpack()
def send(title,replace=0,timeout=-1,transient=False):
    return call("Notify",GLib.Variant("(susssasa{sv}i)",("Teste Vetra",replace,"",title,"Mensagem de verificação",[],{"transient":GLib.Variant("b",transient)},timeout)))[0]
bus.signal_subscribe(None,iface,"NotificationClosed",path,None,Gio.DBusSignalFlags.NONE,
                     lambda c,s,p,i,n,args,*_:closed.append(args.unpack()))
def wait(pred):
    end=time.monotonic()+3; ctx=GLib.MainContext.default()
    while not pred() and time.monotonic()<end:
        while ctx.pending(): ctx.iteration(False)
        time.sleep(.015)
    assert pred(),closed
assert call("GetCapabilities")==(["body"],)
assert call("GetServerInformation")[0]=="Vetra"
a=send("Lembrete",timeout=0); assert send("Lembrete atualizado",a,timeout=0)==a
assert book.latest()["summary"]=="Lembrete atualizado"
call("CloseNotification",GLib.Variant("(u)",(a,))); wait(lambda:(a,3) in closed)
b=send("A dispensar",timeout=0); book.dismiss(b); wait(lambda:(b,2) in closed)
c=send("Transitória",timeout=200,transient=True); wait(lambda:(c,1) in closed)
assert not any(r["id"] in (a,b,c) for r in book.list())
print("PASS: live D-Bus information, capabilities, notify/replace, withdrawal, user dismissal and transient expiry")
