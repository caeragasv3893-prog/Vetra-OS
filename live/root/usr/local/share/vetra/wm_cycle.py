"""MRU navigation state in the X11 window manager; focus changes only on commit."""
from Xlib import X,XK,Xatom,error

class WindowCycle:
    def __init__(self,d,root,atom):
        self.d,self.root,self.atom=d,root,atom; self.ids=[]; self.index=0
        self.codes={d.keysym_to_keycode(XK.string_to_keysym(k)):k for k in
            ("Alt_L","Alt_R","Tab","Escape","Return","Left","Right","Up","Down","Page_Up","Page_Down")}
        self.cols,self.rows=3,2
    def publish(self):
        self.root.change_property(self.atom("_VETRA_SWITCHER"),Xatom.CARDINAL,32,[self.ids[self.index],*self.ids] if self.ids else [])
        self.d.flush()
    def eligible(self,w):
        def v(key,typ):
            p=w.get_property(self.atom(key),typ,0,16); return p.value if p else []
        try:
            typ=v("_NET_WM_WINDOW_TYPE",Xatom.ATOM)
            if len(typ) and not any(t in typ for t in (self.atom("_NET_WM_WINDOW_TYPE_NORMAL"),self.atom("_NET_WM_WINDOW_TYPE_DIALOG"))):
                return False
            return self.atom("_NET_WM_STATE_SKIP_TASKBAR") not in v("_NET_WM_STATE",Xatom.ATOM)
        except error.XError: return False
    def begin(self,order,clients,active,reverse,stamp):
        candidates=[i for i in reversed(order) if self.eligible(clients[i])][:256]
        if not candidates: return
        # The passive Tab grab ends as soon as Tab is released. Explicitly hold only
        # during this cycle so the later release of Alt can select the highlighted window.
        if self.root.grab_keyboard(False,X.GrabModeAsync,X.GrabModeAsync,stamp)!=X.GrabSuccess: return
        self.ids=candidates; self.index=((candidates.index(active)+(-1 if reverse else 1))%len(candidates) if active in candidates else (len(candidates)-1 if reverse else 0))
        self.publish()
    def finish(self,commit,clients,focus):
        target=self.ids[self.index] if self.ids else None
        self.ids=[]; self.index=0; self.d.ungrab_keyboard(X.CurrentTime); self.publish()
        if commit and target in clients: focus(clients[target])
    def remove(self,wid,clients,focus):
        if wid not in self.ids: return
        idx=self.ids.index(wid); self.ids.remove(wid)
        if not self.ids: self.finish(False,clients,focus); return
        self.index=(self.index-int(idx<self.index))%len(self.ids); self.publish()
    def key(self,e,clients,focus):
        if not self.ids: return False
        key=self.codes.get(e.detail)
        if e.type==X.KeyRelease:
            if key in ("Alt_L","Alt_R"): self.finish(True,clients,focus)
            return True
        if key in ("Escape","Return"):
            self.finish(key=="Return",clients,focus); return True
        if key in ("Up","Down","Page_Up","Page_Down"):
            p=self.root.get_property(self.atom("_VETRA_SWITCHER_COLUMNS"),Xatom.CARDINAL,0,2)
            if p is not None and len(p.value)==2:
                self.cols,self.rows=max(1,min(3,int(p.value[0]))),max(1,min(2,int(p.value[1])))
        steps={"Tab":-1 if e.state & X.ShiftMask else 1,"Right":1,"Left":-1,"Down":self.cols,"Up":-self.cols,
               "Page_Up":-self.cols*self.rows,"Page_Down":self.cols*self.rows}
        if key in steps: self.index=(self.index+steps[key])%len(self.ids); self.publish()
        return True
