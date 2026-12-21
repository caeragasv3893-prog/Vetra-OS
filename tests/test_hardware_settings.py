"""Portable hardware adapter and native widget contracts; never change a real device."""
import io,json,os,sys,types,tempfile,unittest
from contextlib import contextmanager
from pathlib import Path
from unittest.mock import patch,Mock
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/"live/root/usr/local/share/vetra"))
from hardware import BlueDevices,NM,DeviceError,ap_mode,displays,execute,guard,sinks,supply,energy
MODE_A="eDP-1 connected primary 1920x1080+0+0\n   1920x1080  60.00*+\n   1280x720  60.00\nDP-1 disconnected\n"
MODE_B="eDP-1 connected primary 1280x720+0+0\n   1920x1080  60.00+\n   1280x720  60.00*\n"
class Adapters(unittest.TestCase):
    def test_disconnected_outputs_not_offered(self):
        self.assertEqual(displays(MODE_A),{"eDP-1":{"current":"1920x1080","modes":["1920x1080","1280x720"],"rate":"60.00"}})
    def test_rollback_on_timeout(self):self._rollback(None)
    def test_rollback_on_escape(self):self._rollback("restore\n")
    def test_rollback_on_parent_death(self):self._rollback("")
    def test_close_ui_pipe_rolls_back_in_independent_process(self):
        import subprocess
        import select
        with tempfile.TemporaryDirectory() as td:
            state=Path(td)/"display"; state.write_text(MODE_A)
            script=Path(td)/"xrandr"
            script.write_text("#!"+sys.executable+"\nimport sys\nfrom pathlib import Path\n"
                +f"m=Path({str(state)!r}); a={MODE_A!r}; b={MODE_B!r}\n"
                 "if sys.argv[1]=='--query': print(m.read_text())\n"
                 "else: m.write_text(b if sys.argv[4]=='1280x720' else a)\n")
            script.chmod(0o700)
            proc=subprocess.Popen([sys.executable,str(ROOT/"live/root/usr/local/share/vetra/hardware.py"),
                "display-guard","eDP-1","1280x720"],stdin=subprocess.PIPE,stdout=subprocess.PIPE,
                stderr=subprocess.DEVNULL,start_new_session=True,env={**os.environ,"PATH":td+os.pathsep+os.environ.get("PATH","")})
            try:
                self.assertTrue(select.select([proc.stdout],[],[],3)[0])
                self.assertEqual(proc.stdout.readline(),b"ready\n");self.assertEqual(state.read_text(),MODE_B)
                proc.stdin.close();self.assertEqual(proc.wait(timeout=3),2)
                self.assertEqual(state.read_text(),MODE_A)
            finally:
                if proc.poll() is None:proc.kill();proc.wait()
                proc.stdout.close()
                if not proc.stdin.closed:proc.stdin.close()
    def test_confirm_new_mode(self):self._rollback("keep\n",kept=True)
    def _rollback(self,decision,kept=False):
        actual=[MODE_A];writes=[]
        def fake(*args):
            if args[1]=="--query":return actual[0]
            writes.append(args)
            actual[0]=MODE_B if args[4]=="1280x720" else MODE_A
            return ""
        with patch("hardware.call",side_effect=fake),patch("hardware.select.select",return_value=([1] if decision is not None else [],[],[])):
            self.assertEqual(guard("eDP-1","1280x720",.01,io.StringIO(decision or ""),lambda:None),"kept" if kept else "restored")
        self.assertEqual(actual[0],MODE_B if kept else MODE_A)
        if not kept:self.assertEqual(writes[-1][-2:],("--rate","60.00"))
    def test_reject_stale_mode_no_mutation(self):
        with patch("hardware.call",return_value=MODE_A) as c:
            with self.assertRaises(DeviceError):guard("eDP-1","INVALID")
            self.assertEqual(c.call_count,1)
    def test_external_resize_is_not_confirmed_or_overwritten(self):
        changed=MODE_A.replace("1920x1080","800x600")
        with patch("hardware.call",side_effect=[MODE_A,"",MODE_B,changed,changed]) as c,patch("hardware.select.select",return_value=([1],[],[])):
            with self.assertRaises(DeviceError):guard("eDP-1","1280x720",.01,io.StringIO("keep\n"),lambda:None)
        self.assertEqual(len([v for v in c.call_args_list if "--output" in v.args]),1)
    def test_incomplete_rollback_is_not_reported_as_success(self):
        with patch("hardware.call",side_effect=[MODE_A,"",MODE_B,MODE_B,"",MODE_B]),patch("hardware.select.select",return_value=([],[],[])):
            with self.assertRaises(DeviceError):guard("eDP-1","1280x720",.01,io.StringIO(""),lambda:None)
    def test_security_flavours(self):
        self.assertEqual([ap_mode(*x) for x in [(0,0,0),(1,0,1024),(1,256,256),(1,0,512),(1,0,2048),(1,0,0)]],
                         ["open","sae","wpa-psk","enterprise","owe","unsupported"])
    def test_wifi_never_logs_or_persists_secret(self):
        nm=object.__new__(NM)
        entry=dict(path="/aps/2",device="/wlan/1",raw="616263",ssid="abc",mode="wpa-psk")
        nm.wifi=lambda:{"aps":[entry]};nm.manager=Mock();nm.manager.AddAndActivateConnection2.return_value=("/profile","/connection",{})
        nm.obj=lambda x:x;nm.prop=lambda *a:2;nm.db=types.SimpleNamespace(Boolean=bool,ByteArray=bytes,ObjectPath=str,Dictionary=lambda x,signature:x)
        self.assertTrue(nm.connect({**entry,"secret":"password-INPUT-fixture"}))
        c,dev,ap,opts=nm.manager.AddAndActivateConnection2.call_args.args
        self.assertEqual(opts,{"persist":"volatile"});self.assertFalse(c["connection"]["autoconnect"])
        self.assertEqual(c["802-11-wireless-security"]["psk"],"password-INPUT-fixture")
        with self.assertRaises(DeviceError):nm.connect({**entry,"path":"/stale","secret":"not-logged"})
        with self.assertRaises(DeviceError):nm.connect({**entry,"mode":"enterprise","secret":"not-logged"})
        self.assertEqual(nm.manager.AddAndActivateConnection2.call_count,1)
    def test_sound_mean_volume_and_default(self):
        response=[{"name":"a","description":"Auriculares","mute":False,"volume":{"left":{"value_percent":"60%"},"right":{"value_percent":"80%"}}}]
        with patch("hardware.call",side_effect=[json.dumps(response),"a\n"]):
            self.assertEqual(sinks(),[dict(name="a",title="Auriculares",mute=False,volume=70,default=True)])
    def test_stale_sound_device_unmodifiable(self):
        with patch("hardware.sinks",return_value=[]),patch("hardware.call") as c:
            with self.assertRaises(DeviceError):execute("volume",{"device":"stale","value":33})
            c.assert_not_called()
    def test_battery_and_unavailable_power(self):
        with tempfile.TemporaryDirectory() as td:
            p=Path(td)/"BAT0";p.mkdir()
            for k,v in {"type":"Battery","capacity":"80","status":"Charging"}.items():(p/k).write_text(v)
            self.assertEqual(supply(Path(td)),[dict(name="BAT0",percent=80,status="Charging")])
            (p/"scope").write_text("Device");self.assertEqual(supply(Path(td)),[])
        with patch("hardware.supply",return_value=[]),patch("hardware.optional",return_value=""):
            self.assertEqual(energy(),dict(batteries=[],brightness=None,profiles=[],profile=""))

class Bluetooth(unittest.TestCase):
    def setUp(self):
        self.b=object.__new__(BlueDevices)
        self.objs={
            "/bt":{"org.bluez.Adapter1":{"Alias":"Fixture","Powered":True}},
            "/bt/a":{"org.bluez.Device1":{"Adapter":"/bt","Alias":"Phones","Paired":True,"Connected":False}},
            "/bt/b":{"org.bluez.Device1":{"Adapter":"/bt","Alias":"Speaker","Paired":False,"Connected":False,"RSSI":-54}},
            "/bt/c":{"org.bluez.Device1":{"Adapter":"/bt","Alias":"Old cache","Paired":False,"Connected":False}}}
        self.b.manager=Mock();self.b.manager.GetManagedObjects.side_effect=lambda **kw:self.objs
        self.api=Mock();self.dev=Mock();self.props=Mock()
        self.b.iface=lambda path,iface: {"org.bluez.Adapter1":self.api,"org.bluez.Device1":self.dev,"org.freedesktop.DBus.Properties":self.props}[iface]
    def test_idle_uses_known_devices_without_discovery(self):
        self.assertEqual([x["name"] for x in self.b.read()["devices"]],["Phones"])
        self.api.StartDiscovery.assert_not_called()
    def test_scan_reports_nearby_not_stale_cache(self):
        with patch("hardware.time.sleep"):
            self.assertEqual([x["name"] for x in self.b.scan("/bt")["devices"]],["Phones","Speaker"])
        self.api.StartDiscovery.assert_called_once();self.api.StopDiscovery.assert_called_once()
    def test_scan_releases_session_on_read_failure(self):
        with patch("hardware.time.sleep"),patch.object(self.b,"read",side_effect=[{"adapters":[{"path":"/bt","powered":True}]},ValueError()]):
            with self.assertRaises(ValueError):self.b.scan("/bt")
        self.api.StopDiscovery.assert_called_once()
    def test_connect_requires_paired_same_adapter_and_confirmed_state(self):
        with self.assertRaises(DeviceError):self.b.link("/bt","/bt/b",True)
        with self.assertRaises(DeviceError):self.b.link("/other","/bt/a",True)
        self.dev.Connect.assert_not_called()
        self.props.Get.return_value=True;self.assertTrue(self.b.link("/bt","/bt/a",True));self.dev.Connect.assert_called_once()
        self.objs["/bt/a"]["org.bluez.Device1"]["Connected"]=True
        self.props.Get.return_value=False;self.assertTrue(self.b.link("/bt","/bt/a",False));self.dev.Disconnect.assert_called_once()
    def test_refused_connection_cannot_report_success(self):
        self.props.Get.return_value=False
        with patch("hardware.time.sleep"),self.assertRaises(DeviceError):self.b.link("/bt","/bt/a",True)
    def test_blocked_device_never_connected(self):
        self.objs["/bt/a"]["org.bluez.Device1"]["Blocked"]=True
        with self.assertRaises(DeviceError):self.b.link("/bt","/bt/a",True)
        self.dev.Connect.assert_not_called()

os.environ.setdefault("QT_QPA_PLATFORM","offscreen")
from PyQt6.QtWidgets import QApplication,QPushButton,QCheckBox,QSlider,QComboBox
from PyQt6.QtCore import Qt
from PyQt6.QtTest import QTest
import hardware_ui as ui
app=QApplication.instance() or QApplication(["vetra-test"])
class Fake:
    """Synthetic device state communicated to native widgets only."""
    def __init__(self):
        self.calls=[]
        self.data={"display":displays(MODE_A),"net":dict(radio=True,switchable=True,devices=[dict(wifi=True,iface="wlan-test",state=100)],
          aps=[dict(path="/ap",device="/dev",raw="61",mode="open",active=False,strength=83,ssid="Teste")]),
          "bluetooth":dict(adapters=[dict(name="Adaptador de teste",path="/bt",powered=False)],devices=[]),
          "sound":[dict(name="a",title="Saída de teste",volume=60,mute=False,default=True)],
          "energy":dict(batteries=[dict(name="BAT0",status="Charging",percent=80)],brightness=55,profile="balanced",profiles=["balanced","power-saver"])}
    def send(self,key,p,done):
        self.calls.append((key,p));done(dict(ok=True,data=self.data.get(key,True)))
class Widgets(unittest.TestCase):
    def setUp(self):
        self.fake=Fake()
        self.w=ui.Workspace("display",self.fake);self.w.resize(820,525);self.w.show();app.processEvents()
    def tearDown(self):self.w.close();self.w.deleteLater()
    def page(self,key):
        self.w.nav.setCurrentRow([r[0] for r in ui.titles].index(key))
        return self.w.pages[key]
    def button(self,page,name):return next(b for b in page.findChildren(QPushButton) if b.text()==name)
    def test_native_filter_matches_actions_without_accents(self):
        self.w.find.setText("resolucao")
        self.assertEqual([self.w.nav.item(i).text() for i in range(self.w.nav.count()) if not self.w.nav.item(i).isHidden()],["Ecrã"])
        self.w.find.setText("wifi-nada");self.assertFalse(self.w.empty.isHidden())
        self.w.find.clear();self.assertTrue(self.w.empty.isHidden())
    def test_open_access_page_mirrors_external_preferences_without_writes(self):
        page=self.page("access")
        sil=next(x for x in page.findChildren(ui.SettingSwitch) if x.text()=="Usar superfícies opacas")
        with patch("data.prefs",return_value={"solid_surfaces":True}),patch("data.modify") as writer:
            self.w.sync_skin();self.assertTrue(sil.isChecked());writer.assert_not_called()
        with patch("data.prefs",return_value={}),patch("data.modify") as writer:
            self.w.sync_skin();self.assertFalse(sil.isChecked());writer.assert_not_called()
    def test_compact_picker_keeps_real_page_selection(self):
        self.w.resize(620,450);app.processEvents()
        self.assertTrue(self.w.rail.isHidden());self.assertFalse(self.w.compactNav.isHidden())
        self.w.compactNav.setCurrentIndex(6)
        self.assertEqual(self.w.nav.currentRow(),6);self.assertEqual(self.w.stack.currentIndex(),6)
        self.w.resize(820,525);app.processEvents()
        self.assertFalse(self.w.rail.isHidden());self.assertTrue(self.w.compactNav.isHidden())
        self.assertEqual(self.w.nav.currentRow(),6)
    def test_only_selected_hardware_page_polled(self):self.assertEqual([k for k,p in self.fake.calls],["display"])
    def test_bluetooth_uses_actual_state(self):
        p=self.page("bluetooth");QTest.mouseClick(self.button(p,"Ativar Bluetooth"),Qt.MouseButton.LeftButton)
        self.assertIn(("bt-power",dict(adapter="/bt",on=True)),self.fake.calls)
    def test_discovered_bluetooth_never_connects_automatically(self):
        rows=[dict(adapter="/bt",path="/bt/b",name="Não emparelhado",paired=False,connected=False,blocked=False)]
        self.fake.data["bt-scan"]={"adapters":[dict(name="Adaptador",path="/bt",powered=True)],"devices":rows}
        self.fake.data["bluetooth"]={"adapters":[dict(name="Adaptador",path="/bt",powered=True)],"devices":[]}
        p=self.page("bluetooth")
        self.button(p,"Procurar equipamentos").click()
        self.assertFalse(self.button(p,"Ligar equipamento").isEnabled())
        self.assertFalse([x for x in self.fake.calls if x[0]=="bt-link"])
    def test_wifi_open_only_when_user_clicks(self):
        p=self.page("net");self.assertFalse(any(k=="connect" for k,v in self.fake.calls))
        self.button(p,"Ligar nesta sessão").click()
        self.assertTrue(any(k=="connect" and v["path"]=="/ap" and not v["secret"] for k,v in self.fake.calls))
    def test_missing_devices_disable_writes(self):
        self.fake.data["sound"]=[];p=self.page("sound")
        self.assertFalse(p.findChild(QSlider).isEnabled());self.assertFalse(self.button(p,"Silenciar").isEnabled())
        self.fake.data["bluetooth"]={"adapters":[],"devices":[]};b=self.page("bluetooth")
        self.assertFalse(self.button(b,"Ativar Bluetooth").isEnabled())
    def test_accessibility_persists_switches(self):
        p=self.page("access")
        switch=next(c for c in p.findChildren(QCheckBox) if c.text()=="Reduzir movimento")
        with patch.object(ui.data,"modify") as write:
            before=switch.isChecked();switch.click();write.assert_called_once_with(still=not before)

if __name__=="__main__":unittest.main()
