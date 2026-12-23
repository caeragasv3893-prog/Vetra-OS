"""Artwork/geometry tests on Qt; no account or credential data or VM interactions."""
from pathlib import Path
import sys,unittest
here=Path(__file__).resolve().parents[1]
sys.path[:0]=[str(here/"tests"),str(here/"live/root/usr/local/share/vetra")]
from PyQt6.QtWidgets import QApplication
from PyQt6.QtCore import QPointF
from test_greeter import Fixture
import greeter

class Clock(unittest.TestCase):
    @classmethod
    def setUpClass(cls):cls.app=QApplication.instance() or QApplication(["qa"])
    def make(self,w,h):
        b=Fixture("teste",True);g=greeter.Gate(b);g.set_depth_style(True);g.set_reduced(True);g.resize(w,h);g.show();self.app.processEvents()
        b.emit("show-prompt","Password:","secret");self.app.processEvents();self.addCleanup(g.close);return g
    def test_default_has_large_centered_clock_and_depth_is_optional(self):
        b=Fixture("teste",True);g=greeter.Gate(b);g.resize(1920,1200);g.show();self.app.processEvents()
        self.addCleanup(g.close);b.emit("show-prompt","Password:","secret")
        self.assertGreater(g.clock.width()/g.width(),.27)
        self.assertLess(g.clock.width()/g.width(),.55)
        self.assertLessEqual(abs(g.clock.geometry().center().x()-g.rect().center().x()),1)
        self.assertLess(g.clock.y()/g.height(),.26);self.assertGreater(g.card.y()/g.height(),.76)
        self.assertFalse(g.month.isVisible());self.assertIs(g.clock,g.standard_clock)
        g.set_depth_style(True);self.assertIs(g.clock,g.art_clock);self.assertTrue(g.entry.isEnabled())
        g.set_depth_style(False);self.assertIs(g.clock,g.standard_clock);self.assertEqual(g.phase,"prompt")
        self.assertEqual(b.starts,0)
    def test_occlusion_is_real_and_digits_remain_legible(self):
        for size in [(640,480),(1280,800),(1920,1200)]:
            g=self.make(*size);c=g.clock
            self.assertLess(g.date.geometry().bottom(),c.y())
            self.assertLess(c.geometry().bottom(),g.card.y())
            self.assertGreater(c.width()/g.width(),.50);self.assertGreater(c.height()/g.height(),.30)
            for x in ("08:08","11:11","23:59","04:44"):
                c.setText(x);raw,vis=c.paths()
                cover=0;total=0
                for yy in range(3,c.height(),5):
                    for xx in range(2,c.width(),5):
                        pt=QPointF(xx,yy)
                        if raw.contains(pt):
                            total+=1
                            if not c.ink_clip.contains(pt):cover+=1
                frac=cover/total;self.assertGreater(frac,.003,(size,x,frac));self.assertLess(frac,.14,(size,x,frac))
            self.assertTrue(g.entry.isEnabled());self.assertEqual(g.phase,"prompt");g.close()
    def test_wide_calendar_contains_only_public_day_and_month(self):
        g=self.make(1280,800);self.assertTrue(g.month.isVisible());self.assertEqual(g.month.accessibleName(),"Calendário público")
        self.assertIn(str(g.month.day.year()),g.month.accessibleDescription())
        self.assertFalse(g.clock.geometry().intersects(g.month.geometry()))
        g.resize(640,480);self.app.processEvents();self.assertFalse(g.month.isVisible())
if __name__=="__main__":unittest.main()
