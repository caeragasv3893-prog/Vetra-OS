"""Nonprivileged seat actions only against a local test fixture; never restart the host."""
import sys,unittest
from pathlib import Path
here=Path(__file__).resolve().parents[1]
sys.path[:0]=[str(here/"live/root/usr/local/share/vetra"),str(here/"tests")]
from PyQt6.QtWidgets import QApplication,QDialog,QDialogButtonBox
from test_greeter import Fixture
import greeter,seat_options

class Layout:
    def __init__(self,id):self.id=id
    def get_name(self):return self.id
    def get_description(self):return self.id
class API:
    def __init__(self):self.current=Layout("pt");self.events=[];self.can=True
    def get_layout(self):return self.current
    def get_layouts(self):return [Layout("pt"),Layout("us"),Layout("xx")]
    def set_layout(self,obj):self.current=obj
    def get_can_restart(self):return self.can
    def get_can_shutdown(self):return False
    def restart(self):self.events.append("restart");return True
    def shutdown(self):raise AssertionError("policy denied")
class Rights(unittest.TestCase):
    def test_only_advertised_options(self):
        a=API();s=seat_options.inspect(a)
        self.assertEqual(s["current"],"pt");self.assertEqual({i for i,n in s["choices"]},{"pt","us"});self.assertEqual(s["power"],["restart"])
    def test_requery_power_on_dispatch(self):
        a=API();self.assertEqual(seat_options.inspect(a)["power"],["restart"])
        a.can=False
        for action in ("restart","shutdown","bad"):self.assertFalse(seat_options.run(a,["power",action])["ok"])
        self.assertEqual(a.events,[])
    def test_observed_layout_not_invented(self):
        a=API();self.assertFalse(seat_options.run(a,["layout","xx"])["ok"])
        self.assertTrue(seat_options.run(a,["layout","us"])["ok"]);self.assertEqual(a.current.get_name(),"us")
        a.set_layout=lambda _:None
        self.assertFalse(seat_options.run(a,["layout","pt"])["ok"])

class Provider:
    def __init__(self):self.events=[];self.api=API()
    def request(self,args,fn):
        self.events.append(args);fn(seat_options.run(self.api,args))
class Actions(unittest.TestCase):
    @classmethod
    def setUpClass(cls):cls.app=QApplication.instance() or QApplication(["qa"])
    def show(self,lock=False):
        self.p=Provider();b=Fixture("teste" if lock else "",lock)
        b.seat_options=lambda _:self.p
        self.w=greeter.Gate(b);self.w.resize(640,480);self.w.show();self.app.processEvents()
        self.addCleanup(self.w.close)
    def test_power_confirmation_defaults_to_cancel_and_isolated_action(self):
        self.show();c=self.w.controls;self.assertTrue(c.power.isVisible());c.ask("restart")
        self.assertTrue(c.confirm.isVisible());self.assertNotIn(["power","restart"],self.p.events)
        c.confirm.reject();self.app.processEvents()
        self.assertIsNone(c.confirm);self.assertNotIn(["power","restart"],self.p.events)
        c.ask("shutdown");self.assertIsNone(c.confirm)
        c.ask("restart");c.confirm.accept();self.app.processEvents()
        self.assertEqual(self.p.api.events,["restart"]);self.assertEqual(self.w.phase,"account")
    def test_no_power_on_locked_seat_no_fake_keyboard(self):
        self.show(True);c=self.w.controls;self.assertFalse(c.power.isVisible());c.ask("restart");self.assertIsNone(c.confirm)
        self.assertTrue(c.keyboard.isVisible());c.change("us");self.assertEqual(c.keyboard.text(),"US")
        c.updated({});self.assertTrue(c.keyboard.isHidden());self.assertFalse(c.power.isVisible())
    def test_caps_only_visible_for_actual_secret(self):
        self.show();w=self.w;w.indicate_caps(True);self.assertFalse(w.caps_hint.isVisible())
        w.begin("teste");w.backend.emit("show-prompt","Password:","secret")
        w.indicate_caps(True);self.assertTrue(w.caps_hint.isVisible())
        w.indicate_caps(None);self.assertFalse(w.caps_hint.isVisible())
        w.backend.emit("show-prompt","Nome:","text");w.indicate_caps(True);self.assertFalse(w.caps_hint.isVisible())
if __name__=="__main__":unittest.main()
