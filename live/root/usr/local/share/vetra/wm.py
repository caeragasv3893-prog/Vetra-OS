"""Vetra WM. Non-reparenting X11 window manager for Vetra client frames."""
import subprocess
import traceback
from functools import lru_cache
from pathlib import Path
from Xlib import X, XK, Xatom, Xutil, display, error, protocol

d = display.Display()
root = d.screen().root
atom = lru_cache(None)(d.intern_atom)
clients, order, hidden, saved, layouts = {}, [], set(), {}, {}
active = None
TOP,BOTTOM,LEFT=48,0,64
workspace=0
places={}
offstage=set()
from wm_cycle import WindowCycle
cycle=WindowCycle(d,root,atom)

def property32(window, name, kind, values):
    window.change_property(atom(name), atom(kind), 32, values)

def get(window, name):
    v = window.get_full_property(atom(name), X.AnyPropertyType)
    return list(v.value) if v is not None else []

def supported():
    guard = root.create_window(-1,-1,1,1,0,X.CopyFromParent,override_redirect=True)
    for window in (root, guard):
        property32(window, "_NET_SUPPORTING_WM_CHECK", "WINDOW", [guard.id])
    guard.change_property(atom("_NET_WM_NAME"),atom("UTF8_STRING"),8,b"Vetra")
    names = """_NET_SUPPORTING_WM_CHECK _NET_ACTIVE_WINDOW _NET_CLIENT_LIST
    _NET_CLIENT_LIST_STACKING _NET_WM_STATE _NET_WM_STATE_MAXIMIZED_VERT
    _NET_WM_STATE_MAXIMIZED_HORZ _NET_WM_STATE_HIDDEN _NET_WM_STATE_FULLSCREEN
    _NET_CLOSE_WINDOW _NET_WORKAREA _NET_DESKTOP_NAMES _NET_NUMBER_OF_DESKTOPS _NET_CURRENT_DESKTOP
    _NET_WM_DESKTOP _NET_FRAME_EXTENTS _NET_REQUEST_FRAME_EXTENTS""".split()
    property32(root,"_NET_SUPPORTED","ATOM",list(map(atom,names)))
    property32(root,"_NET_NUMBER_OF_DESKTOPS","CARDINAL",[3])
    property32(root,"_NET_CURRENT_DESKTOP","CARDINAL",[0])
    root.change_property(atom("_NET_DESKTOP_NAMES"),atom("UTF8_STRING"),8,b"1\x002\x003\x00")
    return guard

def sync_panel_insets():
    global TOP,BOTTOM,LEFT
    values=get(root,"_VETRA_PANEL_INSETS")
    values=list(values)
    if len(values)==2: values.append(0)
    if len(values)!=3 or not (1<=values[0]<=384 and 0<=values[1]<=656 and 0<=values[2]<=512):
        values=[48,0,64]
    # A malformed property must never consume the entire work area.
    g=root.get_geometry()
    if values[0]+values[1]>=g.height or values[2]>=g.width:
        values=[0,0,0]
    changed=[TOP,BOTTOM,LEFT]!=values
    TOP,BOTTOM,LEFT=values
    return changed

def area():
    g = root.get_geometry()
    return max(1,g.width-LEFT), max(1, g.height-TOP-BOTTOM)

def publish():
    property32(root,"_NET_CLIENT_LIST","WINDOW",list(clients))
    property32(root,"_NET_CLIENT_LIST_STACKING","WINDOW",order)
    property32(root,"_NET_ACTIVE_WINDOW","WINDOW",[active or 0])
    property32(root,"_NET_WORKAREA","CARDINAL",[LEFT,TOP,*area()]*3)
    d.flush()

def status(w):
    mode = layouts.get(w.id)
    flags = []
    if mode == "max":
        flags += [atom("_NET_WM_STATE_MAXIMIZED_"+suffix) for suffix in ("VERT","HORZ")]
    if mode == "full":
        flags.append(atom("_NET_WM_STATE_FULLSCREEN"))
    if w.id in hidden:
        flags.append(atom("_NET_WM_STATE_HIDDEN"))
    property32(w,"_NET_WM_STATE","ATOM",flags)
    property32(w,"WM_STATE","WM_STATE",[Xutil.IconicState if w.id in hidden else Xutil.NormalState,0])

def layout(w, mode):
    width, height = area()
    if not mode:
        layouts.pop(w.id,None)
        geo = saved.pop(w.id,None)
        if geo:
            x,y,a,b=geo
            w.configure(x=max(LEFT,min(LEFT+width-100,x)),y=max(TOP,min(TOP+height-40,y)),
                        width=min(a,width),height=min(b,height))
    else:
        if w.id not in saved:
            geo = w.get_geometry()
            saved[w.id]=(geo.x,geo.y,geo.width,geo.height)
        layouts[w.id]=mode
        half = mode in ("left","right")
        full = mode=="full"
        w.configure(x=0 if full else LEFT+(width//2 if mode=="right" else 0),y=0 if full else TOP,
                    width=width//2 if half else width+(LEFT if full else 0),
                    height=height+TOP+BOTTOM if mode=="full" else height)
    status(w)
    if w.id==active:stack_client(w)

def stack_client(w,previous_id=None):
    """Raise within the application layer, not over shell UI. No input focus change."""
    if layouts.get(w.id)=="full":
        w.configure(stack_mode=X.Above)
        return
    anchors=set(get(root,"_VETRA_SHELL_ANCHORS"))
    if anchors:
        # query_tree is bottom-to-top. Keep override-redirect menus, the shelf and
        # its current popup in their *existing* relative order. No hidden widget
        # is re-mapped, raised or focused by a client changing its normal stack.
        for anchor in root.query_tree().children:
            if anchor.id not in anchors:continue
            try:
                if anchor.get_attributes().map_state!=X.IsViewable:continue
            except error.BadWindow:continue
            if previous_id!=w.id and layouts.get(previous_id)=="full" and previous_id in clients:
                clients[previous_id].configure(sibling=anchor,stack_mode=X.Below)
            w.configure(sibling=anchor,stack_mode=X.Below)
            return
    w.configure(stack_mode=X.Above)

def focus(w):
    global active
    if w is None:
        active=None
        root.set_input_focus(X.RevertToPointerRoot,X.CurrentTime)
        publish()
        return
    if w.id in offstage:
        switch(places[w.id])
    if w.id in hidden:
        hidden.discard(w.id)
        w.map()
        status(w)
    previously_active=active
    active=w.id
    order.remove(active)
    order.append(active)
    stack_client(w,previously_active)
    w.set_input_focus(X.RevertToPointerRoot,X.CurrentTime)
    publish()

def switch(number):
    global workspace
    if number==workspace or not 0<=number<3: return
    workspace=number
    property32(root,"_NET_CURRENT_DESKTOP","CARDINAL",[workspace])
    for i,w in list(clients.items()):
        if places[i]==workspace:
            offstage.discard(i)
            if i not in hidden: w.map()
        elif i not in offstage:
            offstage.add(i)
            if i not in hidden: w.unmap()
    previous()

def move_to(w,number):
    if not 0<=number<3 or places.get(w.id)==number: return
    places[w.id]=number
    property32(w,"_NET_WM_DESKTOP","CARDINAL",[number])
    if number==workspace:
        offstage.discard(w.id)
        if w.id not in hidden: w.map()
    elif w.id not in offstage:
        offstage.add(w.id)
        if w.id not in hidden: w.unmap()
    if active==w.id and number!=workspace: previous()
    else: publish()

def previous():
    focus(next((clients[i] for i in reversed(order) if i not in hidden and i not in offstage),None))

def minimize(w):
    if w.id in hidden:
        return
    hidden.add(w.id)
    w.unmap()
    status(w)
    if active==w.id:
        previous()

def close(w):
    if atom("WM_DELETE_WINDOW") in (w.get_wm_protocols() or []):
        w.send_event(protocol.event.ClientMessage(window=w,client_type=atom("WM_PROTOCOLS"),
                     data=(32,[atom("WM_DELETE_WINDOW"),X.CurrentTime,0,0,0])))

def manage(w):
    if w.id not in clients:
        g=w.get_geometry()
        width,height=area()
        a,b=min(g.width,width),min(g.height,height)
        step=(len(order)%4)*22
        x=LEFT+min(width-a,(width-a)//2+step)
        y=TOP+min(height-b,(height-b)//2+step)
        w.configure(x=x,y=y,width=a,height=b,border_width=0)
        clients[w.id]=w
        order.append(w.id)
        places[w.id]=workspace
        property32(w,"_NET_WM_DESKTOP","CARDINAL",[workspace])
        property32(w,"_NET_FRAME_EXTENTS","CARDINAL",[0,0,0,0])
        w.grab_button(1,X.AnyModifier,False,X.ButtonPressMask,X.GrabModeSync,
                      X.GrabModeAsync,X.NONE,X.NONE)
        status(w)
    w.map()
    focus(w)

def forget(w):
    if w.id not in clients:
        return
    cycle.remove(w.id,clients,focus)
    places.pop(w.id,None)
    offstage.discard(w.id)
    clients.pop(w.id)
    order.remove(w.id)
    hidden.discard(w.id)
    saved.pop(w.id,None)
    layouts.pop(w.id,None)
    if w.id==active:
        previous()
    else:
        publish()

def message(ev):
    w=ev.window
    request=ev.client_type
    if request==atom("_VETRA_SWITCH_PICK"):
        wid=ev.data[1][0]
        if wid in cycle.ids:
            cycle.index=cycle.ids.index(wid)
            cycle.finish(True,clients,focus)
        return
    if request==atom("_NET_REQUEST_FRAME_EXTENTS"):
        property32(w,"_NET_FRAME_EXTENTS","CARDINAL",[0,0,0,0])
        return
    if request==atom("_NET_CURRENT_DESKTOP"):
        switch(ev.data[1][0])
        return
    if w.id not in clients:
        return
    values=ev.data[1]
    if request==atom("_NET_ACTIVE_WINDOW"):
        focus(w)
    elif request==atom("_NET_WM_DESKTOP"):
        move_to(w,values[0])
    elif request==atom("_NET_CLOSE_WINDOW"):
        close(w)
    elif request==atom("WM_CHANGE_STATE") and values[0]==Xutil.IconicState:
        minimize(w)
    elif request==atom("_NET_WM_STATE"):
        if atom("_NET_WM_STATE_FULLSCREEN") in values[1:3]:
            target="full"
        elif any(atom("_NET_WM_STATE_MAXIMIZED_"+s) in values[1:3] for s in ("VERT","HORZ")):
            target="max"
        else:
            return
        enabled=values[0]==1 or (values[0]==2 and layouts.get(w.id)!=target)
        layout(w,target if enabled else None)

def launch(name):
    subprocess.Popen(["vetra",name],start_new_session=True)

def shortcut(key,state,stamp=X.CurrentTime):
    w=clients.get(active)
    if key=="Tab" and state & X.Mod4Mask: launch("tasks")
    elif key in ("1","2","3"):
        if state&X.ShiftMask:
            if w is not None: move_to(w,int(key)-1)
        else: switch(int(key)-1)
    elif key=="l" and state & X.Mod4Mask:
        subprocess.Popen(["/usr/local/bin/vetra-lock"],start_new_session=True)
    elif key=="Print": launch("capture")
    elif key=="Tab":
        cycle.begin(order,clients,active,bool(state&X.ShiftMask),stamp)
    elif key in ("e","t","i"):
        launch({"e":"files","t":"terminal","i":"settings"}[key])
    elif key=="d":
        visible=[clients[i] for i in list(order) if i not in hidden and i not in offstage]
        if visible:
            for v in visible: minimize(v)
        else:
            for i in list(order):
                if i not in offstage: focus(clients[i])
    elif w is not None:
        if key=="F4": close(w)
        elif key=="Down":
            if w.id in layouts: layout(w,None)
            else: minimize(w)
        elif key in ("Left","Right","Up"):
            layout(w,"max" if key=="Up" else key.lower())

def handle(e):
    if e.type==X.MapRequest:
        manage(e.window)
    elif e.type==X.ConfigureRequest:
        w=e.window
        if w.id not in layouts:
            changes={field:getattr(e,field) for field,flag in (
                ("x",X.CWX),("y",X.CWY),("width",X.CWWidth),("height",X.CWHeight))
                if e.value_mask & flag}
            # Normal windows may not obscure the shell when dragged or restored.
            if w.id in clients and "y" in changes:
                changes["y"]=max(TOP,changes["y"])
            if changes: w.configure(**changes)
    elif e.type==X.PropertyNotify and e.window==root and e.atom==atom("_VETRA_SHELL_ANCHORS"):
        # Shell restarted or recovered; keep the active normal app below the new anchors.
        if active in clients:stack_client(clients[active])
    elif e.type==X.PropertyNotify and e.window==root and e.atom==atom("_VETRA_PANEL_INSETS"):
        if sync_panel_insets():
            for i,mode in list(layouts.items()): layout(clients[i],mode)
            publish()
    elif e.type==X.ConfigureNotify and e.window==root:
        sync_panel_insets()
        for i,mode in list(layouts.items()): layout(clients[i],mode)
        publish()
    elif e.type==X.DestroyNotify or (e.type==X.UnmapNotify and e.window.id not in hidden and e.window.id not in offstage):
        forget(e.window)
    elif e.type==X.ButtonPress:
        try:
            if e.window.id in clients: focus(e.window)
        finally:
            d.allow_events(X.ReplayPointer,e.time)
    elif e.type in (X.KeyPress,X.KeyRelease):
        if cycle.key(e,clients,focus): return
        if e.type==X.KeyPress and e.detail in keys: shortcut(keys[e.detail],e.state,e.time)
    elif e.type==X.ClientMessage:
        message(e)

if __name__=="__main__":
    root.change_attributes(event_mask=X.SubstructureRedirectMask|X.SubstructureNotifyMask|X.StructureNotifyMask|X.PropertyChangeMask)
    sync_panel_insets()
    d.sync()
    guard=supported()
    keys={}
    for mod, symbols in [(X.Mod1Mask,["Tab","F4"]),(X.Mod1Mask|X.ShiftMask,["Tab"]),(X.Mod4Mask|X.ShiftMask,["1","2","3"]),(X.Mod4Mask,["Left","Right","Up","Down","d","e","t","i","l","Tab","1","2","3"]),(0,["Print"])]:
        for symbol in symbols:
            code=d.keysym_to_keycode(XK.string_to_keysym(symbol))
            keys[code]=symbol
            for extra in (0,X.LockMask,X.Mod2Mask,X.LockMask|X.Mod2Mask):
                root.grab_key(code,mod|extra,False,X.GrabModeAsync,X.GrabModeAsync)
    for child in root.query_tree().children:
        attrs=child.get_attributes()
        if not attrs.override_redirect and attrs.map_state==X.IsViewable:
            manage(child)
    publish()
    while True:
        try:
            handle(d.next_event())
            d.flush()
        except (error.BadWindow,error.BadMatch,error.BadDrawable):
            continue
        except Exception:
            traceback.print_exc()
