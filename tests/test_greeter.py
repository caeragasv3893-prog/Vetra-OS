"""Qt widget checks, using a local conversation fixture, never a real credential.

These tests exercise view state, not LightDM, a VT, the PAM policy or the security of a lock.
Run the separate installed-VM gate before enabling locking for a target display stack.
"""
import os
import sys
import unittest
from pathlib import Path
from unittest.mock import patch
ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT / "live/root/usr/local/share/vetra"))
from PyQt6.QtWidgets import QApplication, QLineEdit
from PyQt6.QtCore import Qt
from PyQt6.QtTest import QTest
import greeter


class Fixture:
    def __init__(self, hint="", locked=False):
        self.hint, self.locked = hint, locked
        self.callbacks = {}
        self.starts = 0
        self.accounts = []
        self.responses = 0
        self.granted = False
        self.start_ok = True
    def connect(self, name, cb): self.callbacks[name] = cb
    def emit(self, name, *args): self.callbacks[name](self, *args)
    def get_select_user_hint(self): return self.hint
    def get_lock_hint(self): return self.locked
    def authenticate(self, name): self.accounts.append(name); return True
    def get_is_authenticated(self): return self.granted
    def is_secret(self, kind): return kind == "secret"
    def respond(self, _response): self.responses += 1; return True
    def cancel_authentication(self): self.granted=False; self.emit("authentication-complete"); return True
    def start_session_sync(self, name): assert name == "vetra"; self.starts += 1; return self.start_ok


class Gates(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = QApplication.instance() or QApplication(["qa"])
    def make(self, locked=False, hint=""):
        self.b=Fixture(hint,locked)
        self.w=greeter.Gate(self.b)
        self.w.resize(900,600);self.w.show();self.app.processEvents()
        self.addCleanup(self.w.close)
    def enter(self, text):
        self.w.entry.setText(text)
        QTest.keyClick(self.w.entry, Qt.Key.Key_Return)
        self.app.processEvents()
    def test_password_prompt_denial_and_explicit_retry(self):
        self.make()
        self.enter("  conta-teste  ")
        self.assertEqual(self.b.accounts,["conta-teste"])
        self.b.emit("show-prompt","Password:","secret")
        self.assertEqual(self.w.entry.echoMode(),QLineEdit.EchoMode.Password)
        self.assertEqual(self.w.field_label.text(),"Palavra-passe")
        self.enter("resposta-da-fixture")
        self.assertEqual(self.w.entry.text(),"")
        self.assertEqual(self.b.responses,1)
        self.b.emit("authentication-complete")
        self.assertEqual(self.w.phase,"retry");self.assertEqual(self.b.starts,0)
        self.w.action.click();self.assertEqual(self.b.accounts,["conta-teste"]*2)
    def test_multiple_pam_prompts_and_verified_success(self):
        self.make();self.enter("conta")
        for q,k in [("Palavra-passe:","secret"),("Código de verificação:","secret"),("Nome:","text")]:
            self.b.emit("show-prompt",q,k)
            self.enter("resposta-de-teste")
        self.assertEqual(self.b.responses,3)
        self.b.granted=True;self.b.emit("authentication-complete")
        self.assertEqual(self.b.starts,1)
        self.b.emit("authentication-complete");self.assertEqual(self.b.starts,1)
    def test_session_start_fails_without_faking_success(self):
        self.make();self.enter("conta")
        self.b.granted=True;self.b.start_ok=False;self.b.emit("authentication-complete")
        self.assertEqual(self.b.starts,1);self.assertEqual(self.w.phase,"retry")
    def test_absent_account_is_not_sent(self):
        self.make();self.enter("   ");self.assertFalse(self.b.accounts)
    def test_cancel_does_not_create_session(self):
        self.make();self.enter("conta");self.b.emit("show-prompt","Password:","secret")
        self.w.back.click()
        self.assertEqual(self.w.phase,"account");self.assertEqual(self.w.entry.text(),"")
        self.b.emit("authentication-complete");self.assertEqual(self.b.starts,0)
    def test_lock_hint_is_not_an_authorization(self):
        self.make(True,"conta")
        self.assertEqual(self.b.accounts,["conta"])
        self.b.emit("show-prompt","Password:","secret")
        self.assertFalse(self.w.back.isVisible())
        self.enter("resposta-de-teste")
        self.b.emit("authentication-complete");self.assertEqual(self.b.starts,0)
    def test_plain_text_even_for_unusual_pam_prompt(self):
        self.make();self.enter("conta");self.b.emit("show-prompt","<b>Questão</b>","text")
        self.assertEqual(self.w.field_label.textFormat(),Qt.TextFormat.PlainText)
    def test_form_fits_and_remains_readable(self):
        self.make()
        for width,height in [(640,480),(1280,800),(1920,1080)]:
            self.w.resize(width,height);self.app.processEvents()
            self.assertTrue(self.w.rect().contains(self.w.card.geometry()))
            self.assertGreater(self.w.entry.width(),230)
    def test_native_wallpaper_covers_both_field_and_clock(self):
        self.make()
        for width,height in [(640,480),(800,600),(1280,800),(1920,1080)]:
            self.w.resize(width,height);self.app.processEvents()
            self.assertEqual(self.w.artbox(),self.w.rect())
            self.assertTrue(self.w.artbox().contains(self.w.card.geometry()))
            self.assertTrue(self.w.artbox().contains(self.w.clock.geometry()))
            self.assertTrue(self.w.artbox().contains(self.w.date.geometry()))

    def test_denial_fits_small_display_without_hiding_retry(self):
        self.make();self.w.resize(640,480);self.enter("conta")
        self.b.emit("show-prompt","Password:","secret")
        self.enter("resposta-da-fixture");self.b.emit("authentication-complete");self.app.processEvents()
        self.assertTrue(self.w.rect().contains(self.w.card.geometry()))
        self.assertTrue(self.w.action.isVisible())
        self.assertTrue(self.w.back.isVisible())
        self.assertTrue(self.w.artbox().contains(self.w.card.geometry()))
        self.assertFalse(self.w.card.geometry().intersects(self.w.mark.geometry()))

    def test_lock_has_its_own_full_seat_and_no_extra_dismissal(self):
        self.make(True,"teste")
        self.b.emit("show-prompt","Password:","secret")
        for width,height in [(640,480),(800,600),(1280,800),(1920,1080)]:
            self.w.resize(width,height);self.app.processEvents()
            self.assertEqual(self.w.artbox(),self.w.rect())
            self.assertTrue(self.w.rect().contains(self.w.card.geometry()))
            self.assertLess(self.w.date.geometry().bottom(),self.w.card.geometry().top())
            self.assertLess(abs(self.w.clock.geometry().center().x()-self.w.width()/2),2)
            self.assertTrue(self.w.entry.isEnabled())
        self.enter("resposta-da-fixture")
        self.assertEqual(self.b.responses,1)
        self.b.emit("authentication-complete")
        self.assertEqual(self.b.starts,0)

    def test_pam_question_wraps_without_hiding_response_or_action(self):
        for locked in (False,True):
            self.make(locked,"teste" if locked else "")
            self.w.resize(640,480)
            if not locked:self.enter("teste")
            question="Introduz o código de verificação de seis dígitos apresentado pela aplicação da tua organização."
            self.b.emit("show-prompt",question,"secret");self.app.processEvents()
            self.assertTrue(self.w.field_label.wordWrap())
            self.assertGreater(self.w.field_label.height(),self.w.field_label.fontMetrics().height())
            self.assertTrue(self.w.rect().contains(self.w.card.geometry()))
            self.assertGreaterEqual(self.w.card.height(),self.w.action.y()+self.w.action.height())
            self.assertEqual(self.b.starts,0)
            self.w.close()

    def test_arrival_does_not_swallow_or_delay_keys(self):
        self.make();self.w.activateWindow();self.w.raise_();self.w.entry.setFocus()
        self.w.transition("arrival")
        QTest.keyClicks(self.w.entry,"conta")
        self.assertEqual(self.w.entry.text(),"conta")
        QTest.keyClick(self.w.entry,Qt.Key.Key_Return)
        self.b.emit("show-prompt","Password:","secret")
        QTest.keyClicks(self.w.entry,"senha-apenas-fixture")
        self.assertEqual(self.w.entry.text(),"senha-apenas-fixture")
        self.assertEqual(self.w.entry.echoMode(),QLineEdit.EchoMode.Password)
        QTest.keyClick(self.w.entry,Qt.Key.Key_Return)
        self.assertEqual(self.b.responses,1);self.assertEqual(self.w.entry.text(),"")

    def test_reduced_motion_settles_without_touching_conversation(self):
        self.make();self.w.transition("arrival")
        self.assertIsNotNone(self.w.motion)
        self.w.set_reduced(True)
        self.assertTrue(self.w.motion_toggle.isChecked())
        self.assertEqual(self.w.progress,1.)
        self.enter("conta");self.b.emit("show-prompt","Password:","secret")
        self.assertEqual(self.w.progress,1.)
        self.assertIsNone(self.w.motion)
        self.w.motion_toggle.click()
        self.assertFalse(self.w.reduced);self.assertEqual(self.w.phase,"prompt")

    def test_inline_arrow_is_a_real_named_keyboard_action(self):
        self.make();self.w.entry.setText("conta")
        QTest.keyClick(self.w.action,Qt.Key.Key_Return)
        self.assertEqual(self.b.accounts,["conta"])
        self.b.emit("show-prompt","Password:","secret")
        self.assertEqual(self.w.action.accessibleName(),"Entrar")
        self.enter("tentativa");self.b.emit("authentication-complete")
        self.assertEqual(self.w.action.accessibleName(),"Tentar novamente")
        QTest.keyClick(self.w.action,Qt.Key.Key_Return)
        self.assertEqual(self.b.accounts,["conta","conta"]);self.assertEqual(self.b.starts,0)

    def test_seat_fills_screen_even_without_a_window_manager(self):
        self.make()
        seat = greeter.SeatScreens(self.app, self.w)
        self.app.processEvents()
        self.assertEqual(self.w.geometry(), self.app.primaryScreen().geometry())
        self.assertTrue(self.w.isVisible())
        # Release signal subscriptions when this isolated widget test ends.
        self.app.screenAdded.disconnect(seat.refresh)
        self.app.screenRemoved.disconnect(seat.refresh)
        self.app.primaryScreenChanged.disconnect(seat.refresh)
        for screen in self.app.screens():
            screen.geometryChanged.disconnect(seat.refresh)

    def test_unavailable_backend_cannot_show_a_login_form(self):
        with patch.object(greeter,"LightDMBackend",side_effect=RuntimeError()):
            with patch.object(greeter,"Gate") as gate,patch.object(greeter,"QApplication",return_value=self.app):
                self.assertEqual(greeter.main(),1);gate.assert_not_called()


if __name__=="__main__":
    unittest.main()
