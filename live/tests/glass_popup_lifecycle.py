"""X11 only: opt in, hide, four distinct native replaces and immediate privacy withdrawal.
Run in a *disposable* Xvfb with no window manager or compositor; starts only its own picom.
"""
import os,time
from pathlib import Path
from types import SimpleNamespace
from PyQt6.QtCore import QObject,Qt,pyqtSignal,QCoreApplication,QEvent
from PyQt6 import sip
from PyQt6.QtWidgets import QApplication,QWidget
from Xlib import Xatom,display,error
from glass_session import GlassSession,TAG,OWNER
class Privacy(QObject):
    changed=pyqtSignal()
    blocked=False
    def obscured(self):return self.blocked
    def set(self,v):self.blocked=v;self.changed.emit()

def main():
    own=os.environ.get('VETRA_GLASS_XVFB_PID','')
    assert own.isdigit() and Path('/proc',own,'comm').read_text().strip()=='Xvfb'
    display_arg=':'+os.environ['DISPLAY'].rsplit(':',1)[1].split('.')[0]
    assert display_arg.encode() in Path('/proc',own,'cmdline').read_bytes().split(b'\0')
    app=QApplication([]);d=display.Display();tag=d.intern_atom(TAG);mark=d.intern_atom(OWNER)
    assert not d.get_selection_owner(d.intern_atom('_NET_WM_CM_S0')),"never take over a foreign compositor"
    privacy=Privacy();cfg={'live_glass':True,'theme':'Pérola'};s=SimpleNamespace(cfg=cfg,live_glass_active=False)
    popup=QWidget(None,Qt.WindowType.FramelessWindowHint|Qt.WindowType.X11BypassWindowManagerHint)
    popup.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground)
    private=QWidget();private.setProperty('vetraPrivatePreview',True);private.show()
    ephemeral=QWidget();ephemeral.show()
    ephemeral_private=QWidget();ephemeral_private.setProperty('vetraPrivatePreview',True);ephemeral_private.show()
    session=GlassSession(app,d,s,[popup,private,ephemeral,ephemeral_private],visibility=privacy)
    def wait(fn):
        end=time.monotonic()+7
        while time.monotonic()<end:
            app.processEvents();d.sync()
            if fn():return True
            time.sleep(.025)
        raise AssertionError('timeout: '+str(fn))
    def get(x,prop=tag):
        if not x:return False
        try:
            v=d.create_resource_object('window',x).get_full_property(prop,Xatom.CARDINAL)
            return v is not None and v.format==32 and list(v.value)==[1]
        except error.BadWindow:return False
    def visible():return d.screen().root.get_full_property(mark,Xatom.WINDOW) is not None
    ids=[]
    try:
        wait(lambda:session.active)
        for i in range(4):
            popup.show();wid=int(popup.winId());ids.append(wid)
            wait(lambda:get(wid))
            assert not get(int(private.winId()))
            popup.hide();wait(lambda:not get(wid));popup.destroy(True,False)
        assert len(set(ids))==4
        popup.show();wid=int(popup.winId());wait(lambda:get(wid))
        for widget in (ephemeral,ephemeral_private):widget.deleteLater()
        QCoreApplication.sendPostedEvents(None,QEvent.Type.DeferredDelete)
        assert sip.isdeleted(ephemeral) and sip.isdeleted(ephemeral_private)
        assert id(ephemeral) not in session.registered and id(ephemeral_private) not in session.surfaces
        privacy.set(True);wait(lambda:not session.active and not visible() and not get(wid))
        wait(lambda:session.proc is None);privacy.set(False);wait(lambda:session.active and get(wid))
        cfg['solid_surfaces']=True;session.check();wait(lambda:not session.active and not visible() and not get(wid))
        print('four XIDs, hide, deletion of normal+private QWidget, lock/restart, opaque and private preview PASS')
    finally:
        session.close();d.close();app.quit()
if __name__=='__main__':main()
