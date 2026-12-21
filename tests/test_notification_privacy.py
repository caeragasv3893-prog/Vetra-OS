"""Small privacy-state assertions. No account data, PAM, real service, or disk access."""
import sys,unittest
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/"live/root/usr/local/share/vetra"))
from PyQt6.QtCore import QCoreApplication,QObject
from PyQt6.QtDBus import QDBusVariant
from session_visibility import Visibility,SESSION,hidden,exact_bool

class Bus:
    def __init__(self):self.connected=True
    def isConnected(self):return self.connected
    def connect(self,*args):return True
    def disconnect(self,*args):return True

class State(Visibility):
    def __init__(self,installed=True):
        QObject.__init__(self)
        self.installed=installed;self.active=self.locked=self.saver=None
        self.system,self.session=Bus(),Bus();self.saver_seen=False
        self._locking=self._observed=False;self._system_up=self._session_up=True
        self._lp=self._sp=0;self._last=None;self._path="";self._polls=0;self.sid="session";self.vtm=True;self.calls=[]
    def _vt_match(self):return self.vtm
    def _ask(self,bus,dest,path,iface,method,args,cb):self.calls.append((method,args,cb))

class Cases(unittest.TestCase):
    @classmethod
    def setUpClass(cls):cls.app=QCoreApplication.instance() or QCoreApplication([])
    def clear(self,s):s.active=True;s.locked=False;s.saver=False;self.assertFalse(s.obscured())
    def test_require_exact_evidence(self):
        self.assertFalse(hidden(True,True,False,False,True))
        for args in [(None,False,False,True),(True,None,False,True),(True,False,None,True),(True,False,False,None),(False,False,False,True),(True,True,False,True),(True,False,True,True),(True,False,False,False)]:
            self.assertTrue(hidden(True,*args))
        self.assertTrue(hidden(True,True,False,False,True,False))
        self.assertIsNone(exact_bool(0));self.assertIsNone(exact_bool("false"));self.assertIs(exact_bool(QDBusVariant(False)),False)
    def test_live_without_logind_still_works(self):
        self.assertFalse(hidden(False,None,None,None,None,False))
        self.assertTrue(hidden(False,None,None,True,None,False))
        self.assertTrue(hidden(False,None,None,None,False,False))
    def test_partial_signal_and_invalidation(self):
        s=State();signals=[];s.changed.connect(lambda:signals.append(s.obscured()));self.clear(s)
        s.updateSession(SESSION,{},["LockedHint"]);self.assertTrue(s.obscured());self.assertEqual(signals[-1],True)
        s.updateSession(SESSION,{"Active":True},[]);self.assertTrue(s.obscured())
        s.updateSession(SESSION,{"LockedHint":False},[]);self.assertFalse(s.obscured())
        s.updateSession(SESSION,{"Active":"true"},[]);self.assertTrue(s.obscured())
    def test_vt_loss_and_owner_restart(self):
        s=State();self.clear(s);s.vtm=False;self.assertTrue(s.obscured());s.vtm=True
        s._log_owner("",":1.1","");self.assertTrue(s.obscured())
        s._refresh_log();s.calls.pop()[2]("/org/freedesktop/login1/session/1")
        for _,(iface,key),cb in s.calls:cb(key=="Active")
        self.assertFalse(s.obscured());s.system.connected=False;self.assertTrue(s.obscured());s._watch()
        s.system.connected=True;s._watch();self.assertTrue(s.obscured())
    def test_late_read_cannot_reopen_after_lock(self):
        s=State();self.clear(s);s._path="/org/freedesktop/login1/session/1"
        s._refresh_log();queued=s.calls[:];s.updateSession(SESSION,{"LockedHint":True},[])
        for _,(iface,key),cb in queued:cb(key=="Active")
        self.assertTrue(s.obscured())
    def test_absence_vs_failure_and_lost_saver(self):
        s=State();s.active=True;s.locked=False
        s._refresh_saver();s.calls.pop()[2](None);self.assertTrue(s.obscured())
        s._refresh_saver();s.calls.pop()[2](False);self.assertTrue(s.obscured())
        self.assertEqual(s.calls[-1][:2],("Get",["org.freedesktop.systemd1.Manager","Virtualization"]))
        s.calls.pop()[2](QDBusVariant("oracle"));self.assertFalse(s.obscured())
        s.updateSaver(True);s._saver_owner("",":1.1","");s.calls.pop()[2](False)
        self.assertTrue(s.obscured())
        s._refresh_saver();s.calls.pop()[2](True);s.calls.pop()[2](False);self.assertFalse(s.obscured())
    def test_installed_absent_backend_fails_closed_outside_confirmed_oracle(self):
        for virt in ("qemu","kvm","none","",None,False):
            with self.subTest(virt=virt):
                s=State();s.active=True;s.locked=False
                s._refresh_saver();s.calls.pop()[2](False);self.assertTrue(s.obscured())
                s.calls.pop()[2](virt);self.assertTrue(s.obscured())
        s=State(installed=False);s._refresh_saver();s.calls.pop()[2](False)
        self.assertFalse(s.obscured());self.assertEqual(s.calls,[])
    def test_late_virtualbox_confirmation_cannot_overrule_new_locker(self):
        s=State();s.active=True;s.locked=False
        s._refresh_saver();s.calls.pop()[2](False);old=s.calls.pop()[2]
        s._saver_owner("", "", ":1.4");old("oracle");self.assertTrue(s.obscured())
        s.calls.pop()[2](True);s.calls.pop()[2](False);self.assertFalse(s.obscured())
        s._saver_owner("",":1.4","");s.calls.pop()[2](False);self.assertTrue(s.obscured())
        self.assertEqual(s.calls,[])
    def test_request_does_not_count_as_unlock(self):
        s=State();self.clear(s);s.requested();self.assertTrue(s.obscured())
        s.updateSession(SESSION,{"LockedHint":False},[]);self.assertTrue(s.obscured())
        s.updateSaver(True);s.updateSession(SESSION,{"Active":False},[]);s.updateSaver(False);self.assertTrue(s.obscured())
        s.updateSession(SESSION,{"Active":True},[]);self.assertFalse(s.obscured())
if __name__=="__main__":unittest.main()
