"""Presentation and state only. Fixture conversations, no real accounts/disks or OS calls."""
from pathlib import Path
import sys,unittest
from unittest.mock import patch
ROOT=Path(__file__).resolve().parents[1]
sys.path[:0]=[str(ROOT/"tests"),str(ROOT/"live/root/usr/local/share/vetra")]
from PyQt6.QtWidgets import QApplication
from PyQt6.QtTest import QTest
from PyQt6.QtCore import Qt
from test_greeter import Fixture
import greeter,installer
class FakeProcess:
    def readAllStandardOutput(self):return b''
    def deleteLater(self): pass
DISK={'device':'/dev/vdb','bytes':16*1024**3,'model':'VETRA VIRTUAL DISK','id':'0123456789abcdef0123456789abcdef:254:16','confirm':'INSTALAR VDB ABCDEF'}
class SeatAndDisk(unittest.TestCase):
    @classmethod
    def setUpClass(cls):cls.app=QApplication.instance() or QApplication(['qa'])
    def test_disc_identity_not_elided_or_reported_as_unselected(self):
        w=installer.Installer();self.addCleanup(w.close);w.show();self.app.processEvents()
        def fixture():
            w.mode='list';w.proc=FakeProcess();w.disks=[DISK.copy()];w.ended(0,None)
        with patch.object(w,'refresh',fixture):w.change(1)
        self.assertIsNone(w.selected());self.assertFalse(w.next.isEnabled())
        w.list.setCurrentRow(0);self.assertTrue(w.next.isEnabled())
        for data in ('/dev/vdb','16.0 GiB',DISK['model'],DISK['id']):
            self.assertIn(data,w.list.item(0).data(Qt.ItemDataRole.AccessibleTextRole))
        self.assertIn(DISK['id'],w.notice.toolTip());self.assertIn('/dev/vdb',w.notice.text());self.assertGreaterEqual(w.notice.height(),w.notice.fontMetrics().height());self.assertNotIn("Seleciona um destino",w.notice.text())
        w.user.setText('conta-de-teste');w.change(3)
        self.assertIn(DISK['id'],w.plan.text());self.assertIn(DISK['model'],w.targetName.text())
        self.assertFalse(w.next.isEnabled());self.assertFalse(w.consent.isChecked());self.assertEqual(w.confirm.text(),'')
    def test_appearance_changes_and_denial_cannot_grant_access(self):
        b=Fixture('teste',True);w=greeter.Gate(b);self.addCleanup(w.close);w.resize(900,600);w.show()
        self.app.processEvents();b.emit('show-prompt','Password:','secret')
        w.set_reduced(True);w.set_bold_clock(True);w.toggle_contrast();self.assertTrue(w.well.solid)
        self.assertEqual(w.entry.placeholderText(),'Palavra-passe');self.assertFalse(w.entry.alignment() & Qt.AlignmentFlag.AlignHCenter)
        QTest.keyClicks(w.entry,'disposable');QTest.keyClick(w.entry,Qt.Key.Key_Escape);self.assertEqual(w.entry.text(),'');self.assertEqual(w.phase,'prompt');self.assertEqual(w.material_strength,0.)
        QTest.keyClicks(w.entry,'resposta-de-teste');self.assertEqual(w.material_strength,1.)
        w.submit();self.assertEqual(w.entry.placeholderText(),'A verificar…');self.assertTrue(w.action.waiting);self.assertFalse(w.pulseTimer.isActive());self.assertEqual(b.starts,0)
        b.emit('authentication-complete')
        self.assertEqual(w.phase,'retry');self.assertTrue(w.note.isVisible());self.assertTrue(w.entry.text()=='');self.assertFalse(w.action.waiting)
        self.assertEqual(b.starts,0);w.action.click();self.assertEqual(b.accounts,['teste','teste'])
        b.emit('show-prompt','Password:','secret');self.assertEqual(w.entry.echoMode(),w.entry.EchoMode.Password)
        w.set_reduced(False);self.assertEqual(b.starts,0)
