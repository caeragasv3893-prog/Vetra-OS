"""Modifier isolation and local-only search invariants, without logging user input."""
import sys, tempfile, unittest
from pathlib import Path
from threading import Event
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'live/root/usr/local/share/vetra'))
from super_tap import Gesture
from global_search import Names,valid_local

class Gestures(unittest.TestCase):
    def events(self,*seq):
        g=Gesture();return [g.event(*e) for e in seq].count(True)
    def test_tap_both_sides(self):
        for k in (101,102):self.assertEqual(self.events((k,1,1),(k,0,222)),1)
    def test_mod_held_first(self):
        self.assertEqual(self.events((0,1,0),(101,1,1),(0,0,5),(101,0,80)),0)
    def test_chord_first_release_last(self):
        for seq in (((0,0,30),(101,0,60)),((101,0,30),(0,0,60))):
            self.assertEqual(self.events((101,1,1),(0,1,2),*seq),0)
    def test_overlap_super_and_hold(self):
        self.assertEqual(self.events((101,1,10),(102,1,12),(101,0,26),(102,0,40)),0)
        self.assertEqual(self.events((101,1,10),(101,1,100,True),(101,0,1600)),0)
    def test_no_phantom_after_repeat_or_wrap(self):
        self.assertEqual(self.events((0,1,3),(0,1,9,True),(0,0,25),(101,1,0xfffffff8),(101,0,24)),1)
    def test_pressed_during_unlock(self):
        g=Gesture();g.reset(1);self.assertFalse(g.event(101,1,3));self.assertFalse(g.event(101,0,10))

class LocalFiles(unittest.TestCase):
    def test_no_link_hidden_or_outside(self):
        class Sig:
            def __init__(self):self.results=[]
            def emit(self,epoch,found,partial):self.results=found
        class Sink:
            def __init__(self):self.files=Sig()
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp);home=root/'home';home.mkdir()
            (home/'Plan.txt').write_text('');(home/'.Plan.txt').write_text('')
            secret=root/'Plan-secret.txt';secret.write_text('')
            (home/'Plan-link.txt').symlink_to(secret)
            (home/'folder').symlink_to(root,target_is_directory=True)
            sink=Sink();Names(home,'plan',0,Event(),sink).run()
            self.assertEqual([r[0] for r in sink.files.results],['Plan.txt'])
            self.assertFalse(valid_local(home,secret,False))
            self.assertFalse(valid_local(home,home/'Plan-link.txt',False))
            self.assertFalse(valid_local(home,home/'.Plan.txt',False))
            self.assertFalse(valid_local(home,home/'Plan.txt',True))

if __name__=='__main__':unittest.main()
