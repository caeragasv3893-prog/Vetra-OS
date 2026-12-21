"""A Qt terminal with a Linux pseudoterminal and pyte's VT parser."""
import fcntl
import os
import pty
import signal
import struct
import termios
import pyte
from PyQt6.QtCore import Qt,QSocketNotifier,QTimer
from PyQt6.QtGui import QFont,QTextCursor
from PyQt6.QtWidgets import QPlainTextEdit

class Console(QPlainTextEdit):
    def __init__(self,updates=False,args=()):
        super().__init__()
        self.setReadOnly(True)
        self.setLineWrapMode(QPlainTextEdit.LineWrapMode.NoWrap)
        self.setStyleSheet("background:#131b2b;color:#e3efff;font:11pt 'DejaVu Sans Mono';padding:10px;border:none;")
        self.screen=pyte.Screen(88,22)
        self.stream=pyte.ByteStream(self.screen)
        self.pid,self.fd=pty.fork()
        if not self.pid:
            try:
                os.chdir(os.path.expanduser("~"))
                os.environ["TERM"]="xterm"
                if updates:
                    os.execl("/usr/local/bin/vetra-updates","vetra-updates")
                if args and args[0] in ("install","backup","ssh","rdp","pacotes"):
                    os.execv("/usr/local/bin/vetra-task",["vetra-task",*args])
                if args and os.path.isdir(args[0]): os.chdir(args[0])
                os.execl("/bin/bash","bash","-i")
            finally:
                os._exit(1)
        self.alive=True
        self.notifier=QSocketNotifier(self.fd,QSocketNotifier.Type.Read,self)
        self.notifier.activated.connect(self.receive)
        QTimer.singleShot(100,self.fit)

    def receive(self):
        try: data=os.read(self.fd,16384)
        except OSError: data=b""
        if not data:
            self.notifier.setEnabled(False)
            os.close(self.fd)
            os.waitpid(self.pid,os.WNOHANG)
            self.alive=False
            self.appendPlainText("Processo terminado.")
            return
        self.stream.feed(data)
        self.setPlainText("\n".join(self.screen.display))
        pos=self.screen.cursor
        cursor=self.textCursor()
        block=self.document().findBlockByNumber(pos.y)
        if block.isValid():
            cursor.setPosition(block.position()+min(pos.x,block.length()-1))
            cursor.movePosition(QTextCursor.MoveOperation.Right,QTextCursor.MoveMode.KeepAnchor)
            self.setTextCursor(cursor)

    def fit(self):
        if not getattr(self,"alive",False): return
        font=self.fontMetrics()
        cols=max(10,self.viewport().width()//font.horizontalAdvance("M")-1)
        rows=max(3,self.viewport().height()//font.lineSpacing()-1)
        self.screen.resize(lines=rows,columns=cols)
        fcntl.ioctl(self.fd,termios.TIOCSWINSZ,struct.pack("HHHH",rows,cols,0,0))

    def resizeEvent(self,event):
        super().resizeEvent(event)
        self.fit()

    def keyPressEvent(self,event):
        if not self.alive: return
        K=Qt.Key
        keys={K.Key_Return:b"\r",K.Key_Enter:b"\r",K.Key_Backspace:b"\x7f",K.Key_Tab:b"\t",
              K.Key_Up:b"\x1b[A",K.Key_Down:b"\x1b[B",K.Key_Right:b"\x1b[C",K.Key_Left:b"\x1b[D",
              K.Key_Home:b"\x01",K.Key_End:b"\x05",K.Key_Delete:b"\x1b[3~",K.Key_Escape:b"\x1b"}
        if event.modifiers() & Qt.KeyboardModifier.ControlModifier and K.Key_A<=event.key()<=K.Key_Z:
            data=bytes([event.key()-K.Key_A+1])
        else: data=keys.get(event.key(),event.text().encode())
        if data: os.write(self.fd,data)

    def finish(self):
        if self.alive:
            self.notifier.setEnabled(False)
            os.close(self.fd)
            try: os.kill(self.pid,signal.SIGHUP)
            except ProcessLookupError: pass
        return True
