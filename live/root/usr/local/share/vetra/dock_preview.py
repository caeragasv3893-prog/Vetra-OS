"""On-demand previews of consenting Vetra windows for the desktop dock.

Only the owning native widget renders its contents. No screen grab, root-window
read, compositor dependency, persistent thumbnail, or input/control channel.
"""
import os
import socket
import stat
import struct
import time
from pathlib import Path

from PyQt6.QtCore import QEvent, QObject, QPoint, QSize, Qt, QTimer
from PyQt6.QtGui import QImage, QPainter, QRegion, QPixmap
from PyQt6.QtNetwork import QLocalServer, QLocalSocket
from PyQt6.QtWidgets import QLineEdit, QWidget

MAX_W, MAX_H = 280, 160
HEADER = struct.Struct("!HH")
LIMIT = HEADER.size + MAX_W * MAX_H * 4


def endpoint(wid, pid):
    """Refuse shared/misconfigured or symlinked runtime directories."""
    try:
        runtime = Path(os.environ["XDG_RUNTIME_DIR"])
        mode = runtime.lstat()
        if (not runtime.is_absolute() or not stat.S_ISDIR(mode.st_mode)
                or mode.st_uid != os.getuid() or mode.st_mode & 0o077):
            return None
        if not (0 < int(wid) <= 0xffffffff and 0 < int(pid) <= 0x7fffffff):
            return None
        path = str(runtime / f"vetra-p-{int(pid):x}-{int(wid):x}")
        return path if len(os.fsencode(path)) < 100 else None
    except (OSError, KeyError, TypeError, ValueError):
        return None


def local_peer(sock):
    try:
        with socket.socket(fileno=os.dup(int(sock.socketDescriptor()))) as fd:
            _, uid, _ = struct.unpack("3i", fd.getsockopt(socket.SOL_SOCKET, socket.SO_PEERCRED, 12))
        return uid == os.getuid()
    except (OSError, ValueError, AttributeError):
        return False


def picture(window):
    if (not window.isVisible() or window.isMinimized() or not window.width()
            or not window.height() or window.property("vetraPrivatePreview")):
        return None
    if any(field.isVisibleTo(window) and field.echoMode() != QLineEdit.EchoMode.Normal
           for field in window.findChildren(QLineEdit)):
        return None
    size = window.size().scaled(QSize(MAX_W, MAX_H), Qt.AspectRatioMode.KeepAspectRatio)
    if size.isEmpty():
        return None
    image = QImage(size, QImage.Format.Format_RGBA8888)
    image.fill(window.palette().window().color())
    painter = QPainter(image)
    try:
        painter.setRenderHints(QPainter.RenderHint.SmoothPixmapTransform | QPainter.RenderHint.Antialiasing)
        painter.scale(size.width() / window.width(), size.height() / window.height())
        window.render(painter, QPoint(), QRegion(),
                      QWidget.RenderFlag.DrawWindowBackground | QWidget.RenderFlag.DrawChildren)
    finally:
        painter.end()
    count = image.width() * image.height() * 4
    return HEADER.pack(image.width(), image.height()) + image.constBits().asstring(count)


class _Service(QObject):
    def __init__(self, window):
        super().__init__(window)
        self.window = window
        self.last = -1.
        self.server = QLocalServer(self)
        self.server.setMaxPendingConnections(3)
        self.server.setSocketOptions(QLocalServer.SocketOption.UserAccessOption)
        self.server.newConnection.connect(self.accept)
        window.installEventFilter(self)
        if window.isVisible():
            QTimer.singleShot(0, self.start)

    def start(self):
        if self.server.isListening() or not self.window.isVisible(): return
        path = endpoint(int(self.window.winId()), os.getpid())
        if path: self.server.listen(path)

    def eventFilter(self, obj, e):
        if e.type() == QEvent.Type.Show:
            QTimer.singleShot(0, self.start)
        return False

    def accept(self):
        while self.server.hasPendingConnections():
            client = self.server.nextPendingConnection()
            client.disconnected.connect(client.deleteLater)
            now = time.monotonic()
            data = None
            if local_peer(client) and now - self.last >= .24:
                self.last = now
                data = picture(self.window)
            if data:
                client.write(data)
            client.disconnectFromServer()


def serve_window(window):
    """Install on a first-party Qt window. Doesn't create or activate a window."""
    if not hasattr(window, "_vetra_dock_previews"):
        window._vetra_dock_previews = _Service(window)


def request_window(owner, wid, pid, ready):
    """Async, bounded, fixed-size local protocol. Missing/hidden windows stay labels."""
    path = endpoint(wid, pid)
    if path is None:
        return
    client = QLocalSocket(owner)
    client.setReadBufferSize(LIMIT + 1)
    timer = QTimer(client)
    timer.setSingleShot(True)
    buffer = bytearray()
    done = False

    def finish(pix=None):
        nonlocal done
        if done: return
        done = True
        timer.stop()
        client.abort()
        client.deleteLater()
        if pix is not None: ready(pix)

    def take():
        if done or not client.isOpen() or client.bytesAvailable() <= 0: return
        buffer.extend(bytes(client.readAll()))
        if len(buffer) > LIMIT:
            finish()
            return
        if len(buffer) < HEADER.size: return
        w, h = HEADER.unpack_from(buffer)
        n = HEADER.size + w*h*4
        if not (0 < w <= MAX_W and 0 < h <= MAX_H) or len(buffer) > n:
            finish()
        elif len(buffer) == n:
            raw = bytes(buffer[HEADER.size:])
            image = QImage(raw, w, h, 4*w, QImage.Format.Format_RGBA8888).copy()
            finish(QPixmap.fromImage(image))

    client.readyRead.connect(take)
    client.disconnected.connect(lambda: (take(), finish()))
    client.errorOccurred.connect(lambda *_: (take(), finish()))
    timer.timeout.connect(finish)
    timer.start(800)
    client.connectToServer(path)
