"""Read the actual X11 Caps Lock indicator for the active greeter password field.

No global key hook, text access, polling, or assumptions about the keyboard's LED bit layout.
xset is provided by Debian's existing x11-xserver-utils; unknown state is never shown as "on".
"""
import re
from PyQt6.QtCore import QEvent, QObject, QProcess, QProcessEnvironment, QTimer, Qt
from PyQt6.QtGui import QGuiApplication
from PyQt6.QtWidgets import QLineEdit

_NAMED_CAPS = re.compile(rb"\bCaps Lock\s*:\s*(on|off)\b", re.IGNORECASE)


def parse_state(output):
    match = _NAMED_CAPS.search(output)
    if match is None:
        return None
    return match.group(1).lower() == b"on"


class CapsIndicator(QObject):
    def __init__(self, entry, callback):
        super().__init__(entry)
        self.entry = entry
        self.window = entry.window()
        self.report = callback
        self.last = object()
        self.generation = 0
        self.inflight = 0
        self.requested = False
        self.proc = QProcess(self)
        self.proc.setProgram("/usr/bin/xset")
        self.proc.setArguments(["-q"])
        env = QProcessEnvironment.systemEnvironment()
        env.insert("LC_ALL", "C")
        self.proc.setProcessEnvironment(env)
        self.burst = QTimer(self)
        self.burst.setSingleShot(True)
        self.burst.timeout.connect(self._query)
        self.limit = QTimer(self)
        self.limit.setSingleShot(True)
        self.limit.setInterval(650)
        self.limit.timeout.connect(self._expired)
        self.proc.finished.connect(self._finished)
        self.proc.errorOccurred.connect(self._error)
        entry.installEventFilter(self)
        if self.window is not entry:
            self.window.installEventFilter(self)
        self.refresh()

    def _active(self):
        return (QGuiApplication.platformName() == "xcb" and self.entry.isEnabled()
                and self.window.isActiveWindow() and self.entry.isVisible()
                and self.entry.echoMode() == QLineEdit.EchoMode.Password)

    def _publish(self, state):
        if state is not self.last:
            self.last = state
            self.report(state)

    def refresh(self):
        """May also be called after a conversation phase changes without any event."""
        self.generation += 1
        if not self._active():
            # A second PAM prompt may arrive before the first timer fires.
            # Invalidate the previous publication now, not a few ms later.
            self.requested = False
            self.burst.stop()
            self._publish(None)
            return
        self.requested = True
        self.burst.start(18)  # let the actual keyboard/server update first

    def _query(self):
        if not self._active():
            self.requested = False
            self._publish(None)
            return
        if self.proc.state() != QProcess.ProcessState.NotRunning:
            return  # the previous request schedules the pending refresh on exit
        self.requested = False
        self.inflight = self.generation
        self.proc.start()
        self.limit.start()

    def _expired(self):
        # A dead/unresponsive X connection must never block the UI or leave a stale warning.
        if self.proc.state() != QProcess.ProcessState.NotRunning:
            self.inflight = -1
            self._publish(None)
            self.proc.kill()

    def _error(self, error):
        if error == QProcess.ProcessError.FailedToStart:
            self.limit.stop()
            self._publish(None)

    def _finished(self, code, status):
        self.limit.stop()
        output = bytes(self.proc.readAllStandardOutput())
        self.proc.readAllStandardError()
        if self.inflight == self.generation and self._active():
            state = parse_state(output) if code == 0 and status == QProcess.ExitStatus.NormalExit else None
            self._publish(state)
        elif not self._active():
            self._publish(None)
        if self.requested:
            self.burst.start(0)

    def eventFilter(self, obj, e):
        kind = e.type()
        if kind in (QEvent.Type.Show, QEvent.Type.Hide, QEvent.Type.FocusIn,
                    QEvent.Type.EnabledChange, QEvent.Type.WindowActivate, QEvent.Type.WindowDeactivate):
            self.refresh()
        elif obj is self.entry and kind in (QEvent.Type.KeyPress, QEvent.Type.KeyRelease):
            if e.key() == Qt.Key.Key_CapsLock and not e.isAutoRepeat():
                self.refresh()
        return False


def watch_caps(entry, callback):
    return CapsIndicator(entry, callback)
