"""Modifier-only accelerator for the X11 shell, without a keyboard grab.

XI2 leaves all delivery to normal apps and existing WM grabs. Never translate,
store, log or forward ordinary keycodes: only a count is needed to reject chords.
Stop selecting raw events while the seat is obscured.
"""
import struct
from Xlib import X, XK, display, error
from Xlib.ext import xinput as xi
from PyQt6.QtCore import QObject, QSocketNotifier, QTimer


class Gesture:
    def reset(self, other=0):
        self.other=max(0,other);self.held=set();self.start=0;self.clean=False
    def __init__(self):self.reset()
    def event(self, supercode, press, stamp, repeat=False):
        if repeat:return False
        if not supercode:
            self.clean=False
            self.other=max(0,self.other+(1 if press else -1))
        elif press:
            if supercode in self.held:return False
            self.clean=not self.held and not self.other
            self.held.add(supercode);self.start=stamp
        else:
            fire=(supercode in self.held and self.clean and len(self.held)==1
                  and ((stamp-self.start)&0xffffffff)<=520)
            self.held.discard(supercode);self.clean=False
            return fire
        return False


class SuperTap(QObject):
    def __init__(self,parent,visibility,activate):
        super().__init__(parent)
        self.visibility=visibility;self.activate=activate;self.gesture=Gesture()
        self.d=None;self.enabled=False
        try:
            self.d=display.Display()
            info=self.d.query_extension(xi.extname)
            if not info or not info.present:raise RuntimeError('No XInput2')
            self.op=info.major_opcode
            # 2.1 delivers raw transitions even when a client owns a core grab.
            v=xi.XIQueryVersion(display=self.d.display,opcode=self.op,major_version=2,minor_version=1)
            if (v.major_version,v.minor_version)<(2,1):raise RuntimeError('XI2.1 required')
            self.root=self.d.screen().root;self.refresh_codes()
            self.io=QSocketNotifier(self.d.fileno(),QSocketNotifier.Type.Read,self)
            self.io.activated.connect(self.drain)
            self.visibility.changed.connect(self.privacy);self.privacy()
        except (RuntimeError, error.XError, error.DisplayConnectionError, AttributeError):
            if self.d:self.d.close()
            self.d=None # Existing Super+Space and the menubar button still work.
    def refresh_codes(self):
        self.codes={c for c in (self.d.keysym_to_keycode(XK.XK_Super_L),self.d.keysym_to_keycode(XK.XK_Super_R)) if c}
    def privacy(self):
        on=not self.visibility.obscured()
        if self.enabled==on:return
        self.enabled=False
        self.root.xinput_select_events([(xi.AllMasterDevices,0)])
        self.d.sync()
        while self.d.pending_events():self.d.next_event()
        self.gesture.reset()
        if on:
            mask=xi.RawKeyPressMask|xi.RawKeyReleaseMask|xi.RawButtonPressMask
            # Register, then snapshot in one server grab to avoid counting the
            # same press twice if the shell starts while a key is already held.
            self.d.grab_server()
            try:
                self.root.xinput_select_events([(xi.AllMasterDevices,mask)])
                km=self.d.query_keymap()
                self._initial(km,sum(n.bit_count() for n in km))
            finally:self.d.ungrab_server();self.d.flush()
            self.enabled=True
        QTimer.singleShot(0,self.drain)
    def _initial(self,km,count):
        held={c for c in self.codes if km[c//8]&(1<<(c%8))}
        self.gesture.reset(count-len(held));self.gesture.held=held
    def drain(self,*_):
        while self.d and self.d.pending_events():
            e=self.d.next_event()
            if e.type==X.MappingNotify:
                self.d.refresh_keyboard_mapping(e);self.refresh_codes();self.gesture.clean=False;continue
            if not self.enabled or e.type!=35 or e.extension!=self.op:continue
            if e.evtype==xi.RawButtonPress:
                self.gesture.clean=False;continue
            if e.evtype not in (xi.RawKeyPress,xi.RawKeyRelease):continue
            # XI2 raw-event wire header following the 10-byte generic header:
            # device, timestamp, detail, source, valuator-mask length, flags.
            if len(e.data)<18:continue
            _,stamp,code,_,_,flags=struct.unpack_from('=HIIHHI',e.data)
            fire=self.gesture.event(code if code in self.codes else 0,e.evtype==xi.RawKeyPress,stamp,bool(flags&xi.KeyRepeat))
            if fire and not self.visibility.obscured():self.activate()
