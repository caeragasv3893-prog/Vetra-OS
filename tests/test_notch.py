"""Regression tests for the task panel. No X server or user files required."""
import os
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
from PyQt6.QtCore import Qt
from PyQt6.QtWidgets import QApplication

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "live/root/usr/local/share/vetra"))
import notch

app = QApplication.instance() or QApplication([])


class TaskPanelTests(unittest.TestCase):
    def test_completing_tasks_while_open_keeps_every_row_readable(self):
        with tempfile.TemporaryDirectory() as tmp, patch.object(app, "still", True, create=True):
            path = Path(tmp) / "Tarefas.txt"
            path.write_text("A\nB\nC\nD\nE\n", encoding="utf-8")
            with patch.object(notch, "TASKS", path):
                panel = notch.Notch(Qt.WindowType.FramelessWindowHint, lambda: False, lambda _: None)
                try:
                    panel.expand(True)
                    frame = panel.geometry()
                    for remaining in range(5, -1, -1):
                        app.processEvents()
                        self.assertEqual(panel.geometry(), frame)
                        self.assertEqual(len(panel.tasks), min(remaining, 4))
                        self.assertGreaterEqual(panel.body.height(), panel.body.sizeHint().height())
                        for i in range(panel.list.count()):
                            row = panel.list.itemAt(i).widget()
                            self.assertTrue(row.isVisible())
                            self.assertGreaterEqual(row.height(), row.sizeHint().height())
                        if remaining:
                            panel.list.itemAt(0).widget().click()
                    self.assertEqual(path.read_text(encoding="utf-8"), "")
                finally:
                    panel.clock.stop()
                    panel.close()
                    panel.deleteLater()


if __name__ == "__main__":
    unittest.main()
