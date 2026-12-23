"""Public-art contrast & motion regressions; no private image / credential needed."""
from pathlib import Path
import sys,unittest
here=Path(__file__).resolve().parents[1]
sys.path[:0]=[str(here/"tests"),str(here/"live/root/usr/local/share/vetra")]
from PyQt6.QtCore import Qt
from PyQt6.QtGui import QPixmap,QColor
from PyQt6.QtWidgets import QApplication
from PyQt6.QtTest import QTest
from test_greeter import Fixture
import greeter

def luminance(c):
    ch=[v/12.92 if v<=.04045 else ((v+.055)/1.055)**2.4 for v in (c.redF(),c.greenF(),c.blueF())]
    return sum(a*b for a,b in zip(ch,(.2126,.7152,.0722)))

class SeatTypography(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app=QApplication.instance() or QApplication(["qa"])
    def seat(self, color="white", sz=(1280,800)):
        b=Fixture("teste",True);g=greeter.Gate(b);g.set_reduced(True)
        g.stock=QPixmap(60,40);g.stock.fill(QColor(color))
        g.resize(*sz);g.show();g.raise_();g.activateWindow()
        self.assertTrue(QTest.qWaitForWindowActive(g,1500));self.app.processEvents()
        b.emit("show-prompt","Password:","secret");self.app.processEvents()
        self.addCleanup(g.close);return g,b
    def test_date_and_clock_accessibility_across_white_and_dark_art(self):
        for color in ("#ffffff","#10141c"):
            g,_=self.seat(color)
            px=g.grab().toImage();bg=g.cached.toImage()
            self.assertEqual(g.clock_dark,color=="#ffffff")
            for widget in (g.clock,g.date,g.appearance_button):
                area=widget.geometry();results=[]
                for x in range(area.left()+2,area.right()-1,2):
                    for y in range(area.top()+2,area.bottom()-1,2):
                        pt=(round(x*px.devicePixelRatio()),round(y*px.devicePixelRatio()))
                        a,b=sorted((luminance(px.pixelColor(*pt)),luminance(bg.pixelColor(*pt))))
                        if (b+.05)/(a+.05)>=4.5:results.append(pt)
                self.assertGreater(len(results),10,(color,widget.objectName(),len(results)))
            g.close()
    def test_reduced_motion_and_typing_do_not_dim_time_or_move_field(self):
        g,b=self.seat();stamp=g.clock.geometry();field=g.well.mapToGlobal(g.well.rect().center());before=g.grab().toImage()
        QTest.keyClick(g.entry,Qt.Key.Key_A);self.app.processEvents()
        self.assertEqual(g.clock.geometry(),stamp);self.assertEqual(g.well.mapToGlobal(g.well.rect().center()),field)
        self.assertTrue(g.entry.hasFocus());self.assertEqual(b.starts,0)
        after=g.grab().toImage()
        self.assertEqual(before.copy(stamp),after.copy(stamp))
        self.assertEqual(g.progress,1.)
    def test_arrival_actually_settles_on_the_clock_without_blocking_entry(self):
        g,b=self.seat();rest=g.clock.y();g.set_reduced(False);g.transition("arrival")
        start=g.clock.y();self.assertLess(start,rest)
        QTest.keyClick(g.entry,Qt.Key.Key_A)
        QTest.qWait(70);self.assertGreater(g.clock.y(),start)
        QTest.qWait(340);self.assertEqual(g.clock.y(),rest);self.assertEqual(g.entry.text(),"a");self.assertEqual(b.starts,0)
        g.set_reduced(True);g.transition("arrival");self.assertEqual(g.clock.y(),rest)
    def test_time_rollover_keeps_cells_centered(self):
        g,_=self.seat();geo=g.clock.geometry()
        for stamp in ("00:00","11:11","20:59","21:00"):
            g.clock.setText(stamp);g.place_content();self.assertEqual(g.clock.geometry(),geo)
            self.assertTrue(g.clock.rect().contains(g.clock.face().boundingRect().toAlignedRect()))
    def test_small_viewport_uses_whole_unstretched_figures_and_space_for_input(self):
        for sz in ((640,480),(800,600),(320,320)):
            g,_=self.seat(sz=sz);g.clock.setText("08:08");g.place_content()
            self.assertTrue(g.rect().contains(g.clock.geometry()));self.assertTrue(g.clock.rect().contains(g.clock.face().boundingRect().toAlignedRect()))
            self.assertLess(g.clock.geometry().bottom(),g.card.y())
            self.assertTrue(g.rect().contains(g.card.geometry()));g.close()

if __name__=="__main__":unittest.main()
