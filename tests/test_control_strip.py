"""Run from the checkout with QT_QPA_PLATFORM=offscreen; no real devices required."""
import os
os.environ.setdefault("QT_QPA_PLATFORM","offscreen")

import sys
import tempfile
import unittest
from pathlib import Path
from PyQt6.QtCore import QDate, Qt, QPoint, QDeadlineTimer
from PyQt6.QtWidgets import QApplication,QToolButton,QTableView
from PyQt6.QtTest import QTest

src=Path(__file__).resolve().parents[1]/"live/root/usr/local/share/vetra"
sys.path.insert(0,str(src))
from control_strip import Fader, QuickRow, StripClock, StatusCluster, DeviceIO, output_level, volume_level
from strip_calendar import StripCalendar

app=QApplication.instance() or QApplication([])
def wait_until(f,ms=1800):
    t=QDeadlineTimer(ms)
    while not f() and not t.hasExpired(): QTest.qWait(8)
    return bool(f())

class StripTests(unittest.TestCase):
    def test_select_primary_active_output(self):
        raw="""HDMI-1 connected 1920x1080+0+0
    Gamma: 1.0:1.0:1.0
    Brightness: 0.45
eDP-1 connected primary 1920x1080-1920+0
    Brightness: 0.67
DP-1 disconnected
    Brightness: 0.12"""
        self.assertEqual(output_level(raw),("eDP-1",67))
        self.assertEqual(output_level("X connected 640x480+0+0\n   Brightness: nope"),("",None))
        self.assertEqual(output_level("DP-1 disconnected"),("",None))
        self.assertEqual(output_level("A connected 1920x1080+0+0\n Gamma: 0:0:0\n Brightness: 0"),("",None))

    def test_volume_zero_and_amplification(self):
        for val in (0,10,100,125):
            self.assertEqual(volume_level(f"Volume: front-left: 55 / {val}% / -12dB"),val)
        self.assertIsNone(volume_level("no sinks"))

    def test_disabled_fader_and_pointer(self):
        f=Fader('audio');f.setRange(0,100);f.show()
        self.assertEqual(f.accessibleName(),"Volume")
        xy=QPoint(round(f.rail().center().x()), round(f.rail().center().y()))
        QTest.mouseClick(f,Qt.MouseButton.LeftButton,Qt.KeyboardModifier.NoModifier,xy)
        self.assertTrue(49<=f.value()<=51)
        before=f.value()
        QTest.keyClick(f,Qt.Key.Key_Up)
        self.assertEqual(f.value(),before+1)
        f.setDisabled(True)
        QTest.mouseClick(f,Qt.MouseButton.LeftButton,Qt.KeyboardModifier.NoModifier,QPoint(30,40))
        self.assertEqual(f.value(),before+1)
        f.close()

    def test_switch_keyboard_and_clock(self):
        row=QuickRow("Modo escuro","theme");row.show();row.setFocus()
        self.assertFalse(row.isChecked());QTest.keyClick(row,Qt.Key.Key_Space);self.assertTrue(row.isChecked())
        clock=StripClock();clock.setTime("21 dez","10:05")
        self.assertIn("21 dez, 10:05",clock.accessibleName())
        self.assertTrue(StatusCluster().accessibleName());row.close()

    def test_device_writer_first_and_last_only(self):
        io=DeviceIO(app)
        with tempfile.TemporaryDirectory() as td:
            out=Path(td)/"trace"
            script="from pathlib import Path;import sys;p=Path(sys.argv[1]);f=p.open('a');f.write(sys.argv[2]+'\\n');f.close()"
            for value in range(20):
                io.write("volume",[sys.executable,"-c",script,str(out),str(value)])
            self.assertTrue(wait_until(lambda:not io.active and not io.live))
            self.assertEqual(out.read_text().splitlines(),["0","19"])

    def test_missing_host_utility_settles_without_block(self):
        io=DeviceIO(app);res=[]
        io.query(["vetra-test-command-not-installed"],res.append)
        self.assertTrue(wait_until(lambda:bool(res)))
        self.assertEqual(res,[""])
        self.assertFalse(io.live)

    def test_calendar_localized_and_navigable(self):
        w=StripCalendar();w.show();w.setFocus()
        self.assertTrue(w.locale().name().startswith("pt"))
        self.assertEqual(w.firstDayOfWeek(),Qt.DayOfWeek.Monday)
        d=QDate(2025,12,24);w.setSelectedDate(d)
        view=w.findChild(QTableView);view.setFocus();QTest.keyClick(view,Qt.Key.Key_Right);self.assertEqual(w.selectedDate(),d.addDays(1))
        nxt=w.findChild(QToolButton,"qt_calendar_nextmonth");self.assertIsNotNone(nxt)
        QTest.mouseClick(nxt,Qt.MouseButton.LeftButton)
        self.assertEqual((w.yearShown(),w.monthShown()),(2026,1));w.close()

    def test_calendar_leap_day_and_six_week_month(self):
        w=StripCalendar(full=True)
        w.resize(500,400)
        w.show()
        w.setSelectedDate(QDate(2024,2,28))
        QTest.keyClick(w.view,Qt.Key.Key_Right)
        self.assertEqual(w.selectedDate(),QDate(2024,2,29))
        w.setSelectedDate(QDate(2026,3,31))
        self.assertEqual(w.model.rowCount(),6)
        self.assertEqual(w.model.date(w.model.index(5,1)),QDate(2026,3,31))
        w.advance(1)
        self.assertEqual(w.selectedDate(),QDate(2026,4,30))
        w.close()

if __name__=="__main__": unittest.main()
