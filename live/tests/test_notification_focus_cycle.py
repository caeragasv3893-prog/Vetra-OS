"""Regression: an X11 popup can already be unmapped before Qt delivers its FocusOut."""
import sys
import unittest
from pathlib import Path
from unittest.mock import Mock, patch

sys.path.insert(0,str(Path(__file__).resolve().parents[1]/"root/usr/local/share/vetra"))
from notification_menu import NotificationMenu


class ReopenAfterUnmap(unittest.TestCase):
    def setUp(self):
        self.menu=Mock()
        self.menu._waitingForFocusOut=False
        self.menu.isVisible.return_value=False
        self.menu.locked.return_value=False
        self.handle=self.menu.windowHandle.return_value

    def test_waits_until_old_focus_loss_has_finished(self):
        with patch("notification_menu.QApplication") as app:
            app.focusWindow.return_value=self.handle
            NotificationMenu.present(self.menu)
        self.assertTrue(self.menu._waitingForFocusOut)
        self.menu.show.assert_not_called()
        with patch("notification_menu.QTimer.singleShot") as schedule:
            NotificationMenu._lastFocusChanged(self.menu,self.handle)
            schedule.assert_not_called()
            NotificationMenu._lastFocusChanged(self.menu,None)
            schedule.assert_called_once_with(0,self.menu._finishOpen)
        self.menu.present.assert_not_called()
        NotificationMenu._finishOpen(self.menu)
        NotificationMenu._finishOpen(self.menu)
        self.menu.present.assert_called_once()
        self.assertFalse(self.menu._waitingForFocusOut)

    def test_second_click_cancels_pending_open(self):
        self.menu._waitingForFocusOut=True
        NotificationMenu.toggle(self.menu)
        NotificationMenu._finishOpen(self.menu)
        self.menu.present.assert_not_called()

    def test_session_lock_cancels_queued_open(self):
        self.menu._waitingForFocusOut=True
        self.menu.findChildren.return_value=[]
        NotificationMenu.dismissPrivate(self.menu)
        NotificationMenu._finishOpen(self.menu)
        self.menu.present.assert_not_called()


if __name__=="__main__":
    unittest.main()
