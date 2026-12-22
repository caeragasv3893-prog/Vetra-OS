"""Small capability/privacy contract tests; no real desktop or personal data."""
import os,sys,unittest
from types import SimpleNamespace
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/"live/root/usr/local/share/vetra"))
from glass_session import GlassSession,permitted,one,compositor_args
class LiveMaterial(unittest.TestCase):
    def test_explicit_and_accessibility(self):
        self.assertTrue(permitted({}))
        for conf in ({'live_glass':False},{'solid_surfaces':True},{'theme':'Contraste'},{'still':True},{'live_glass':'false'}):
            self.assertFalse(permitted(conf))
    def test_protocol_is_one_typed_xid(self):
        for x in (None,SimpleNamespace(format=8,value=[1]),SimpleNamespace(format=32,value=[1,2]),SimpleNamespace(format=32,value=[])):
            self.assertEqual(one(x),0)
        self.assertEqual(one(SimpleNamespace(format=32,value=[3113])),3113)
    def test_never_claim_a_foreign_manager(self):
        mgr=SimpleNamespace(proc=SimpleNamespace(pid=3113),pid_atom=42)
        def holder(pid):
            return SimpleNamespace(id=13,get_full_property=lambda atom,typ:SimpleNamespace(format=32,value=[pid]))
        self.assertFalse(GlassSession.owns(mgr,None));self.assertFalse(GlassSession.owns(mgr,holder(3114)))
        self.assertTrue(GlassSession.owns(mgr,holder(3113)))
    def test_damage_only_no_fullscreen_capture_and_no_replace(self):
        for b in ("glx","xrender"):
            cmd=compositor_args("picom",b)
            self.assertEqual(cmd[1:3],["--config","/dev/null"]);self.assertIn("--use-damage",cmd)
            self.assertNotIn("--replace",cmd);self.assertNotIn("--fading",cmd)
            # Match the client property and the explicit value 1, not just its existence.
            self.assertEqual(cmd.count("--blur-background-exclude"),1)
            self.assertEqual(cmd[cmd.index("--blur-background-exclude")+1],"!(_VETRA_GLASS@ = 1)")
            self.assertIn("dual_kawase" if b=="glx" else "gaussian",cmd)
    def test_present_or_correctness_fallback(self):
        for backend,present,sync,damage in (("xrender",True,"--vsync","--use-damage"),("xrender",False,"--no-vsync","--no-use-damage"),("glx",False,"--vsync","--use-damage")):
            cmd=compositor_args("picom",backend,present)
            self.assertIn(sync,cmd);self.assertIn(damage,cmd)
