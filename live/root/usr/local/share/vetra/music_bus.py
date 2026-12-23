"""Small event-driven MPRIS worker. Isolated from Qt rendering; no audio capture.
Only the automatically selected player's public metadata reaches the panel.
No per-frame IPC, library scans, network requests or persisted listening history.
"""
import json, os, sys, time
from gi.repository import Gio, GLib

ROOT="org.mpris.MediaPlayer2"
PLAYER=ROOT+".Player"
PATH="/org/mpris/MediaPlayer2"
PROPS="org.freedesktop.DBus.Properties"
DBUS="org.freedesktop.DBus"
V=GLib.Variant
COMMANDS=("PlayPause","Play","Pause","Next","Previous","Stop")
def send(obj):
    print(json.dumps(obj,ensure_ascii=True,separators=(",",":")),flush=True)

def lines(fn):
    # Small, newline-delimited frames; never block the GLib main context reading stdin.
    buf=bytearray();os.set_blocking(0,False)
    def event(*_):
        try: chunk=os.read(0,65536)
        except BlockingIOError:return True
        if not chunk:loop.quit();return False
        buf.extend(chunk)
        if len(buf)>131072:loop.quit();return False
        while b"\n" in buf:
            row,_,rest=buf.partition(b"\n");buf[:]=rest
            try:
                obj=json.loads(row)
                if isinstance(obj,dict):fn(obj)
            except (ValueError,TypeError):pass
        return True
    GLib.unix_fd_add_full(GLib.PRIORITY_DEFAULT,0,GLib.IOCondition.IN|GLib.IOCondition.HUP,event)

def follow(bus):
    records={};owners={};revs={};wanted={};current={};serial=0
    def choose():
        nonlocal current
        usable=[(k,v) for k,v in records.items() if v["status"] in ("Playing","Paused")]
        # Keep the selected playing source stable across unrelated player signals.
        sel=min(usable,key=lambda kv:(kv[1]["status"]!="Playing",kv[0]!=current.get("service"),kv[0]),default=(None,{}))[1]
        if sel!=current:current=dict(sel);send({"track":current})

    def call(dest,path,iface,method,args,cb=None):
        def done(conn,res,*_):
            try:result=conn.call_finish(res).unpack()
            except GLib.Error:result=()
            if cb:cb(result)
        bus.call(dest,path,iface,method,args,None,Gio.DBusCallFlags.NO_AUTO_START,1450,None,done)

    def update(name):
        owner=owners.get(name)
        if not owner:return
        revs[name]=ticket=revs.get(name,0)+1
        def received(reply):
            if owners.get(name)!=owner or revs.get(name)!=ticket:return
            if reply:
                props=reply[0];meta=props.get("Metadata",{})
                if not isinstance(meta,dict):meta={}
                def s(v):return v[:800] if isinstance(v,str) else ""
                artists=meta.get("xesam:artist",[])
                records[name]=dict(service=name,owner=owner,status=s(props.get("PlaybackStatus")),
                    title=s(meta.get("xesam:title")),artist=" · ".join(s(a) for a in artists[:4])[:800] if isinstance(artists,list) else "",
                    art=s(meta.get("mpris:artUrl")),play=bool(props.get("CanControl") and props.get("CanPause" if props.get("PlaybackStatus")=="Playing" else "CanPlay")),
                    prev=bool(props.get("CanControl") and props.get("CanGoPrevious")),next=bool(props.get("CanControl") and props.get("CanGoNext")))
            else: records.pop(name,None)
            choose()
        call(owner,PATH,PROPS,"GetAll",V("(s)",(PLAYER,)),received)

    def owner_set(name,owner):
        if not name.startswith(ROOT+"."):return
        wanted[name]=wanted.get(name,0)+1; records.pop(name,None)
        if owner:owners[name]=owner;update(name)
        else:owners.pop(name,None)
        choose()
    def got_names(reply):
        for name in (reply[0] if reply else []):
            if not name.startswith(ROOT+".") or name in wanted:continue
            def got_owner(r,n=name):
                if n not in wanted and r:owner_set(n,r[0])
            call(DBUS,"/org/freedesktop/DBus",DBUS,"GetNameOwner",V("(s)",(name,)),got_owner)
    def changed(_c,sender,_p,_i,_s,args):
        if args.get_child_value(0).get_string()!=PLAYER:return
        for n,o in tuple(owners.items()):
            if o==sender:update(n)
    bus.signal_subscribe(DBUS,DBUS,"NameOwnerChanged","/org/freedesktop/DBus",None,Gio.DBusSignalFlags.NONE,
        lambda c,s,p,i,m,a:owner_set(a.unpack()[0],a.unpack()[2]))
    bus.signal_subscribe(None,PROPS,"PropertiesChanged",PATH,PLAYER,Gio.DBusSignalFlags.NONE,changed)
    call(DBUS,"/org/freedesktop/DBus",DBUS,"ListNames",None,got_names)
    def command(msg):
        method=msg.get("method");key={"PlayPause":"play","Next":"next","Previous":"prev"}.get(method)
        if key and current.get(key) and current.get("owner")==msg.get("owner"):
            call(current["owner"],PATH,PLAYER,method,None)
    lines(command)

def export(bus):
    state={};since=time.monotonic();name=ROOT+".Vetra.instance"+str(os.getpid())
    def send_method(c,s,p,i,m,args,inv):
        if i==ROOT or m not in COMMANDS:
            inv.return_dbus_error("org.freedesktop.DBus.Error.NotSupported","Not supported");return
        send({"method":m});inv.return_value(None)
    def values():
        meta={}
        if state.get("id"):
            meta={"mpris:trackid":V("o",state["id"]),"xesam:title":V("s",state.get("title","")),
                  "xesam:artist":V("as",[state["artist"]] if state.get("artist") else []),
                  "mpris:length":V("x",max(0,state.get("length",0)))}
            if state.get("art"):meta["mpris:artUrl"]=V("s",state["art"])
        pos=state.get("position",0)+(int((time.monotonic()-since)*1000000) if state.get("status")=="Playing" else 0)
        return {"PlaybackStatus":V("s",state.get("status","Stopped")),"Metadata":V("a{sv}",meta),
                "CanControl":V("b",True),"CanPlay":V("b",bool(meta)),"CanPause":V("b",bool(meta)),
                "CanGoPrevious":V("b",bool(state.get("prev"))),"CanGoNext":V("b",bool(state.get("next"))),
                "CanSeek":V("b",False),"Position":V("x",min(pos,state.get("length",0)) if state.get("length") else pos),
                "Rate":V("d",1.),"MinimumRate":V("d",1.),"MaximumRate":V("d",1.)}
    rootprops={"Identity":V("s","Vetra Multimédia"),"CanQuit":V("b",False),"CanRaise":V("b",False),"HasTrackList":V("b",False),"SupportedUriSchemes":V("as",[]),"SupportedMimeTypes":V("as",[])}
    def xml(iface,properties,methods):
        return '<interface name="'+iface+'">'+''.join('<property name="'+k+'" type="'+v.get_type_string()+'" access="read"/>' for k,v in properties.items())+''.join('<method name="'+m+'"/>' for m in methods)+'</interface>'
    info=Gio.DBusNodeInfo.new_for_xml('<node>'+xml(ROOT,rootprops,["Raise","Quit"])+xml(PLAYER,values(),COMMANDS)+'</node>')
    def prop(c,s,p,i,k):return (rootprops if i==ROOT else values()).get(k)
    for iface in info.interfaces:bus.register_object(PATH,iface,send_method,prop,None)
    Gio.bus_own_name_on_connection(bus,name,Gio.BusNameOwnerFlags.DO_NOT_QUEUE,None,lambda *_:loop.quit())
    def change(msg):
        nonlocal since,state
        if "status" not in msg:return
        before=values();state=msg;since=time.monotonic();after=values()
        delta={k:v for k,v in after.items() if k!="Position" and v!=before[k]}
        if delta:bus.emit_signal(None,PATH,PROPS,"PropertiesChanged",V("(sa{sv}as)",(PLAYER,delta,[])))
    lines(change)

if __name__=="__main__":
    loop=GLib.MainLoop()
    try:
        # Never autolaunch a new D-Bus server or fall back to another seat.
        if not os.environ.get("DBUS_SESSION_BUS_ADDRESS") and not os.path.exists(os.path.join(os.environ.get("XDG_RUNTIME_DIR","/nonexistent"),"bus")):sys.exit(0)
        bus=Gio.bus_get_sync(Gio.BusType.SESSION,None)
        ({"follow":follow,"export":export}[sys.argv[1]])(bus);loop.run()
    except (GLib.Error,BrokenPipeError):pass
