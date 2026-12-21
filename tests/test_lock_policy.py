"""Policy/identity checks with injected metadata. NOT proof of PAM or a locked real seat."""
from contextlib import ExitStack
from unittest.mock import patch
import os,sys,unittest
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/"live/root/usr/local/share/vetra"))
import lock_service as s

VM=dict(Service="lightdm",Type="x11",Class="user",Remote="no",User="1000",VTNr="7",Seat="seat0",Active="yes")
SID="/org/freedesktop/login1/session/c2"

class Policy(unittest.TestCase):
    def cls(self,**change):
        props={**VM,**change.pop("props",{})}
        args={"installed":True,"virt":"qemu","sid":"c2","seatpath":"/org/freedesktop/DisplayManager/Seat0",
              "has_bus":True,"uid":1000,"props":props}
        return s.session_class(**{**args,**change})
    def test_allowed_installed_x11_local_qemu_and_kvm(self):
        for virt in ("qemu","kvm"): self.assertTrue(self.cls(virt=virt))
    def test_rejects_live_remote_wrong_owner_unverified_virt_and_seat(self):
        for change in ({"installed":False},{"virt":"oracle"},{"virt":"none"},{"virt":None},{"sid":"bad/id"},
                       {"sid":None},{"seatpath":""},{"has_bus":False},{"uid":0},{"props":{"Service":"login"}},
                       {"props":{"Type":"wayland"}},{"props":{"Remote":"yes"}},{"props":{"Class":"greeter"}},
                       {"props":{"VTNr":"0"}},{"props":{"Seat":""}},{"props":{"User":"1001"}}):
            with self.subTest(change=change):self.assertFalse(self.cls(**change))
    def setup_runtime(self):
        stack=self.enterContext(ExitStack());self.m={}
        def mocked(k,target,**kwargs):self.m[k]=stack.enter_context(patch(target,**kwargs))
        mocked("env","os.environ",new={"XDG_SESSION_ID":"c2","XDG_SEAT_PATH":"/org/freedesktop/DisplayManager/Seat0","DBUS_SESSION_BUS_ADDRESS":"session"})
        mocked("installed","pathlib.Path.is_file",return_value=True);mocked("executable","os.access",return_value=True)
        mocked("uid","os.getuid",return_value=1000);mocked("virt","lock_service.cmd",return_value="qemu")
        mocked("props","lock_service.read_props",return_value=VM)
        mocked("getsame","lock_service.session_for_pid",return_value=SID)
        mocked("owner","lock_service.unique_owner",return_value=":1.9")
        mocked("id","lock_service.owner_id",side_effect=lambda _,field:1000 if field=="GetConnectionUnixUser" else 123)
        mocked("exe","lock_service.same_locker",return_value=True)
        mocked("bus","lock_service.fdo",side_effect=lambda _,company,path,method,*args:
            ("(objectpath '"+SID+"',)") if method.endswith(".GetSession") else "()" if method.endswith(".Lock") else None)
    def test_config_before_daemon_does_not_claim_available(self):
        self.setup_runtime();self.m["owner"].return_value=None
        self.assertTrue(s.run("--configured"));self.assertFalse(s.run("--available"));self.assertFalse(s.run(""))
    def test_request_pins_unique_owner_and_never_uses_well_known_name(self):
        self.setup_runtime();self.assertTrue(s.run("--available"))
        self.assertFalse(any(c.args[3].endswith(".Lock") for c in self.m["bus"].call_args_list))
        self.assertTrue(s.run(""))
        self.assertEqual(self.m["bus"].call_args.args,("--session",":1.9","/org/freedesktop/ScreenSaver","org.freedesktop.ScreenSaver.Lock"))
    def test_inactive_session_unverified_executable_other_session_or_uid_fails_closed(self):
        self.setup_runtime()
        self.m["props"].return_value={**VM,"Active":"no"};self.assertFalse(s.run(""))
        self.m["props"].return_value=VM;self.m["exe"].return_value=False;self.assertFalse(s.run(""))
        self.m["exe"].return_value=True;self.m["getsame"].side_effect=lambda pid: SID if pid==os.getpid() else "/org/freedesktop/login1/session/other"
        self.assertFalse(s.run(""))
        self.m["getsame"].side_effect=None;self.m["id"].side_effect=lambda _o,_k:1001;self.assertFalse(s.run(""))
        self.assertFalse(any(c.args[3].endswith(".Lock") for c in self.m["bus"].call_args_list))
    def test_missing_logind_cannot_start_locker(self):
        self.setup_runtime();self.m["bus"].side_effect=None;self.m["bus"].return_value=None
        self.assertFalse(s.run("--configured"));self.assertFalse(s.run(""))
    def test_owner_reply_must_be_unique(self):
        for out,expect in [("(':1.34',)",":1.34"),("('org.freedesktop.ScreenSaver',)",None),(None,None),("",None),("('ls; foo',)",None)]:
            with patch.object(s,"fdo",return_value=out): self.assertEqual(s.unique_owner(),expect)
    def test_lost_owner_never_reports_requested_lock(self):
        self.setup_runtime();self.m["bus"].side_effect=lambda *args: "(objectpath '"+SID+"',)" if args[3].endswith(".GetSession") else None
        self.assertFalse(s.run(""))
if __name__=="__main__":unittest.main()
