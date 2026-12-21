"""Native indicator and presentation tests. No daemon, accounts or real credentials.

Functional XKB test is opt-in: run on a *disposable* Xvfb with VETRA_DISPOSABLE_X11=1.
Never changes the keyboard state of the developer's desktop.
"""
from pathlib import Path
import os,sys,unittest
here=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(here/'live/root/usr/local/share/vetra'))
from PyQt6.QtCore import Qt
from PyQt6.QtWidgets import QApplication,QLineEdit,QVBoxLayout,QWidget
from PyQt6.QtTest import QTest
from seat_caps import watch_caps,parse_state
class Parsing(unittest.TestCase):
    def test_requires_named_caps_indicator_not_numlock_or_arbitrary_bits(self):
        self.assertIs(parse_state(b"LED mask: 00000002\n 00: Caps Lock:   off  01: Num Lock:   on"),False)
        self.assertIs(parse_state(b"03: caps lock:   ON\n"),True)
        self.assertIsNone(parse_state(b"LED mask: 00000001\n 01: Num Lock: on"))
        self.assertIsNone(parse_state(b"Caps Lock: unknown"))
    def test_inactive_or_unavailable_never_reports_caps(self):
        app=QApplication.instance() or QApplication(['Caps QA'])
        w=QLineEdit();w.setEchoMode(QLineEdit.EchoMode.Password)
        got=[];watcher=watch_caps(w,got.append);QTest.qWait(60)
        self.assertEqual(got,[None]);self.assertEqual(watcher.proc.processId(),0)
        w.close()
    def test_absent_xset_clears_previous_result(self):
        app=QApplication.instance() or QApplication(['Caps QA'])
        w=QLineEdit();got=[];watcher=watch_caps(w,got.append)
        watcher._active=lambda:True  # do not consult any live keyboard
        watcher.proc.setProgram('/path-that-does-not-exist/xset')
        got.clear();watcher._publish(True);watcher.refresh()
        QTest.qWait(120);self.assertEqual(got,[True,None]);w.close()
    def test_stalled_query_expires_without_blocking_qt(self):
        app=QApplication.instance() or QApplication(['Caps QA'])
        w=QLineEdit();got=[];watcher=watch_caps(w,got.append)
        watcher._active=lambda:True
        watcher.proc.setProgram('/bin/sleep');watcher.proc.setArguments(['3'])
        watcher.limit.setInterval(50);got.clear();watcher._publish(True);watcher.refresh();QTest.qWait(160)
        self.assertEqual(got,[True,None]);self.assertEqual(watcher.proc.processId(),0);w.close()
@unittest.skipUnless(os.environ.get('VETRA_DISPOSABLE_X11')=='1',
                    "requires an explicitly dedicated Xvfb, never run on a personal keyboard")
class Native(unittest.TestCase):
    def test_server_state_and_focus_and_hiding(self):
        from Xlib import display,X,XK
        from Xlib.ext import xtest
        # Match the exact PID of the locally spawned Xvfb to this local display.
        # A stale opt-in flag must not change an actual keyboard or a forwarded display.
        display_id=os.environ.get('DISPLAY','')
        import re
        m=re.fullmatch(r'(?:127\.0\.0\.1|localhost)?:(\d+)(?:\.\d+)?',display_id)
        pid=os.environ.get('VETRA_XVFB_PID','')
        if not m or not pid.isdecimal():self.skipTest('no local disposable Xvfb PID')
        try: command=Path('/proc',pid,'cmdline').read_bytes().split(b'\0')
        except OSError:self.skipTest('disposable Xvfb process ended')
        if not command or Path(os.fsdecode(command[0])).name!='Xvfb' or (':'+m[1]).encode() not in command:
            self.skipTest('this DISPLAY does not match the test Xvfb process')
        d=display.Display()
        if not d.has_extension("XTEST"):self.skipTest('no XTEST in disposable server')
        app=QApplication.instance() or QApplication(['Caps QA'])
        w=QWidget();layout=QVBoxLayout(w);e=QLineEdit(w);layout.addWidget(e)
        log=[];cw=watch_caps(e,log.append)
        w.show();w.raise_();w.activateWindow();e.setFocus();QTest.qWait(120)
        self.assertEqual(log[-1],None)
        e.setEchoMode(QLineEdit.EchoMode.Password);cw.refresh();QTest.qWait(140)
        self.assertIs(log[-1],False)
        key=d.keysym_to_keycode(XK.string_to_keysym('Caps_Lock'))
        if not key:self.skipTest('no mapped Caps_Lock')
        def tap():
            xtest.fake_input(d,X.KeyPress,key);xtest.fake_input(d,X.KeyRelease,key);d.sync();QTest.qWait(180)
        try:
            tap();self.assertIs(log[-1],True)
            # Back-to-back PAM prompts (or instant retry) cannot lose the
            # warning if Caps stayed on while the field was briefly disabled.
            e.setEnabled(False);e.setEnabled(True);e.setFocus();QTest.qWait(130)
            self.assertEqual(log[-2:],[None,True])
            w.hide();QTest.qWait(120);self.assertIsNone(log[-1])
            w.show();w.activateWindow();e.setFocus();QTest.qWait(160);self.assertIs(log[-1],True)
            tap();self.assertIs(log[-1],False)
            self.assertEqual(e.text(),'')
            e.setEchoMode(QLineEdit.EchoMode.Normal);cw.refresh();QTest.qWait(110);self.assertIsNone(log[-1])
        finally:w.close();d.close()
if __name__=='__main__':unittest.main()
