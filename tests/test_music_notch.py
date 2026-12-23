"""New shell entry point; no external bus, HOME metadata or personal player required."""
import os,sys,unittest
from pathlib import Path
from unittest.mock import patch
os.environ.setdefault("QT_QPA_PLATFORM","offscreen")
from PyQt6.QtCore import Qt
from PyQt6.QtWidgets import QApplication
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/"live/root/usr/local/share/vetra"))
from music_notch import MusicNotch,heights,cover
from music_link import Link
app=QApplication.instance() or QApplication([])

class MusicTests(unittest.TestCase):
    def setUp(self):
        self.hidden=False;self.launched=[]
        self.patches=[patch.object(Link,"start",autospec=True),patch.object(Link,"write",autospec=True),patch.object(app,"still",False,create=True)]
        self.start,self.write,_=[x.start() for x in self.patches]
        self.panel=MusicNotch(Qt.WindowType.FramelessWindowHint,lambda:self.hidden,self.launched.append)
        app.processEvents()
    def tearDown(self):
        self.panel.close();self.panel.clock.stop();self.panel.motion.stop();self.panel.deleteLater()
        for p in self.patches:p.stop()
    def state(self,status):self.panel.receive({"track":dict(status=status,owner=":1.55",title="Título",artist="Artista",prev=False,next=True,play=True)})
    def test_idle_only_then_player(self):
        p=self.panel;self.assertFalse(p.track);self.assertFalse(p.motion.isActive())
        app.still=True;p.expand(True);self.assertTrue(p.body.isVisible());self.assertEqual(p.face.accessibleName(),"Nada a tocar")
        self.assertFalse(p.prev.isVisible());self.assertEqual(p.play.accessibleName(),"Abrir Multimédia")
        p.play.click();self.assertEqual(self.launched,[["vetra","media"]]);self.assertFalse(p.open)
    def test_true_capability_routing_and_live_metadata(self):
        self.state("Playing");p=self.panel
        self.assertTrue(p.motion.isActive());self.assertEqual(p.play.accessibleName(),"Pausa")
        self.assertFalse(p.prev.isEnabled());self.assertTrue(p.next.isEnabled())
        p.play.click();self.write.assert_called_once_with(p.link,{"method":"PlayPause","owner":":1.55"})
        self.state("Paused");self.assertFalse(p.motion.isActive());self.assertEqual(p.play.accessibleName(),"Reproduzir")
        self.assertEqual(p.face.accessibleName(),"Título · Artista")
    def test_lock_scrubs_late_messages_and_stops_frame_clock(self):
        self.state("Playing");p=self.panel;p.expand(True)
        self.hidden=True;p.syncPrivacy(True);self.assertFalse(p.isVisible());self.assertFalse(p.track);self.assertTrue(p.artwork.isNull());self.assertFalse(p.open)
        self.state("Playing");p.command("PlayPause");self.assertFalse(p.track);self.assertFalse(p.motion.isActive());self.write.assert_not_called()
        self.hidden=False;p.syncPrivacy(False);self.assertTrue(p.isVisible());self.assertFalse(p.track)
    def test_reduce_motion_and_curves(self):
        app.still=True;self.state("Playing");self.assertFalse(self.panel.motion.isActive())
        self.panel.expand(True);self.assertEqual(self.panel.progress,1.);self.assertFalse(self.panel.anim.state().value)
        a,b=heights(0.),heights(.016)
        self.assertTrue(all(.12<x<=1 for x in (*a,*b)));self.assertGreater(max(abs(i-j) for i,j in zip(a,b)),.001)
        self.assertEqual(heights(0,False),heights(8,False));self.assertTrue(cover("https://example.invalid/art.jpg").isNull())
class HelperShutdown(unittest.TestCase):
    def test_owner_delete_and_app_exit_reap_helpers(self):
        # Real Qt processes (separate interpreters so abrupt native teardown is
        # observable). Synthetic worker exercises both EOF and SIGTERM-resistance
        # without requiring a session bus, sound hardware, user files or /proc.
        import music_link, shutil, subprocess, tempfile
        with tempfile.TemporaryDirectory() as tmp:
            d=Path(tmp);shutil.copy(music_link.__file__,d/"music_link.py")
            (d/"music_bus.py").write_text("""
import json,os,signal,sys
if os.getenv("STUB")=="stubborn":signal.signal(signal.SIGTERM,signal.SIG_IGN)
print(json.dumps({"pid":os.getpid()}),flush=True)
if os.getenv("STUB")=="stubborn":
    while True:signal.pause()
else:sys.stdin.buffer.read()
""")
            case="""
import os,sys
from PyQt6.QtCore import QCoreApplication,QObject,QTimer
from music_link import Link
app=QCoreApplication([]);owner=QObject();link=Link(owner,"export");pids=[]
def ready(r):
    pids.append(r["pid"])
    if sys.argv[1]=="destroy":
        owner.deleteLater();QTimer.singleShot(100,app.quit)
    elif sys.argv[1]=="stop":
        link.stop();link.stop();QTimer.singleShot(0,app.quit)
    else:QTimer.singleShot(0,app.quit)
link.message.connect(ready);link.start()
QTimer.singleShot(4000,lambda:app.exit(4));rc=app.exec()
assert rc==0 and len(pids)==1,(rc,pids)
try:os.kill(pids[0],0)
except ProcessLookupError:pass
else:raise AssertionError("MPRIS helper survived application/owner shutdown")
"""
            for route,stub in (("quit","ordinary"),("destroy","stubborn"),("stop","stubborn")):
                with self.subTest(route=route):
                    done=subprocess.run([sys.executable,"-c",case,route],cwd=d,
                        env=dict(os.environ,STUB=stub),stdout=subprocess.PIPE,stderr=subprocess.STDOUT,text=True,timeout=12)
                    self.assertEqual(done.returncode,0,done.stdout)
                    self.assertNotIn("Destroyed while process",done.stdout)
if __name__=="__main__":unittest.main()
