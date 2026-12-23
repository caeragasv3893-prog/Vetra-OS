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
if __name__=="__main__":unittest.main()
