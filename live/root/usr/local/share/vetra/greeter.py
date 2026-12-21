"""Vetra's local LightDM conversation view. LightDM and Debian PAM own authentication.

This process does not query shadow, save credentials, or implement a second login path.
It runs as the display manager's unprivileged greeter on its own X display.
"""
import sys
from pathlib import Path
from PyQt6.QtCore import QDateTime, QLocale, Qt, QTimer, QSize, QSizeF, QRectF, QRect, QEvent, QPointF
from PyQt6.QtGui import QColor, QFont, QImageReader, QPainter, QLinearGradient, QPixmap, QPainterPath, QPen, QFontDatabase
from PyQt6.QtWidgets import (QApplication, QFrame, QHBoxLayout, QLabel, QLineEdit,
    QPushButton, QVBoxLayout, QWidget)

DATA = Path(__file__).resolve().parent
BRAND = Path("/usr/share/icons/hicolor/scalable/apps/vetra.svg")


def label(text="", name=""):
    w = QLabel(text)
    w.setTextFormat(Qt.TextFormat.PlainText)
    w.setObjectName(name)
    return w


def native_font():
    families = QFontDatabase.families()
    name = next((f for f in ("Inter", "Inter Variable", "Noto Sans", "DejaVu Sans") if f in families), "Sans Serif")
    return QFont(name,11)


class ContinueButton(QPushButton):
    """Directional action mark drawn at the actual pixel ratio, not a font/bitmap arrow."""
    def paintEvent(self, event):
        super().paintEvent(event)
        p=QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        p.setPen(QPen(QColor("#27282c" if self.isEnabled() else "#9899a4"), 1.5,
                      Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap, Qt.PenJoinStyle.RoundJoin))
        x,y=self.width()-23,self.height()/2
        path=QPainterPath(QPointF(x-5,y))
        path.lineTo(x+4,y); path.moveTo(x,y-4); path.lineTo(x+4,y); path.lineTo(x,y+4)
        p.drawPath(path)


class Backdrop(QWidget):
    """Vitrail: an original, locally baked frosted-light field. No desktop capture."""
    def __init__(self):
        super().__init__(None, Qt.WindowType.FramelessWindowHint)
        r=QImageReader(str(DATA/"greeter-art"/"aurora.jpg"))
        self.photo=QPixmap.fromImage(r.read())

    def artbox(self):
        w,h=self.width(),self.height()
        pad=max(6,min(13,round(w*.009)))
        if w>=790 and h>=485:
            return QRect(pad,pad,round(w*.535)-pad,h-2*pad)
        return QRect(pad,pad,w-2*pad,max(76,min(round(h*.31),210)))

    def paintEvent(self,_):
        p=QPainter(self)
        p.setRenderHints(QPainter.RenderHint.Antialiasing | QPainter.RenderHint.SmoothPixmapTransform)
        # Native content stays on ink. The atmospheric field belongs to its own page, not a form card.
        p.fillRect(self.rect(),QColor("#090a0d"))
        frame=QRectF(self.artbox())
        clip=QPainterPath()
        clip.addRoundedRect(frame,19,19)
        p.setClipPath(clip)
        if not self.photo.isNull():
            size=QSizeF(self.photo.size())
            size.scale(frame.size(),Qt.AspectRatioMode.KeepAspectRatioByExpanding)
            box=QRectF(0,0,size.width(),size.height())
            box.moveCenter(frame.center())
            p.drawPixmap(box,self.photo,QRectF(self.photo.rect()))
        else:
            g=QLinearGradient(frame.topLeft(),frame.bottomRight())
            for stop,color in ((0,"#66458b"),(.30,"#423d86"),(.68,"#231b38"),(1,"#11111b")):
                g.setColorAt(stop,QColor(color))
            p.fillRect(frame,g)
        p.setClipping(False)


class Gate(Backdrop):
    def __init__(self, backend):
        super().__init__()
        self.backend = backend
        self.phase = "account"
        self.account = ""
        self.locked = bool(backend.get_lock_hint())
        self.hint = backend.get_select_user_hint() or ""
        self.setWindowTitle("Entrada · Vetra")
        self.setStyleSheet("""
            QLabel { color:#f0f0f4; background:transparent; }
            QLabel#wordmark { font-size:17px;font-weight:550; }
            QLabel#title { font-size:40px;font-weight:450; }
            QLabel#caption { font-size:15px;color:#a6a6b0; }
            QLabel#fieldLabel { font-size:13px;font-weight:500; }
            QLabel#note { font-size:13px;color:#efc6bc;padding-top:7px; }
            QLabel#date { color:#d5d1e4;font-size:16px; }
            QFrame#card { background:transparent;border:0; }
            QLineEdit { background:#191a20;color:#fafafc;border:1px solid #494950;border-radius:9px;padding:0 12px;font-size:15px; }
            QLineEdit:focus { border:1px solid #c9c4da;background:#202027; }
            QPushButton { background:#f1f0f5;color:#19191d;border:1px solid #f1f0f5;border-radius:9px;font-size:14px;font-weight:550; }
            QPushButton:hover { background:#fff; } QPushButton:pressed { background:#dedde6; }
            QPushButton:focus { border:2px solid #bba8ed; }
            QPushButton:disabled { background:#292930;border-color:#292930;color:#a8a8b1; }
            QPushButton#back { border:0;background:transparent;color:#c0bdca;font-weight:400;text-align:left; }
            QPushButton#back:hover,QPushButton#back:focus { color:#fff;text-decoration:underline; }
        """)
        self.mark=QWidget(self)
        top=QHBoxLayout(self.mark)
        top.setContentsMargins(0,0,0,0)
        top.setSpacing(7)
        if BRAND.exists():
            from PyQt6.QtGui import QIcon
            logo=label()
            logo.setPixmap(QIcon(str(BRAND)).pixmap(QSize(26,26),self.devicePixelRatioF()))
            top.addWidget(logo)
        top.addWidget(label("Vetra","wordmark"))
        self.clock=label("","clock")
        self.clock.setParent(self)
        self.date=label("","date")
        self.date.setParent(self)
        self.card=QFrame(self)
        self.card.setObjectName("card")
        col=QVBoxLayout(self.card)
        col.setContentsMargins(0,0,0,0)
        col.setSpacing(0)
        self.title = label("Retomar sessão" if self.locked else "Iniciar sessão", "title")
        col.addWidget(self.title)
        col.addSpacing(7)
        self.caption = label("Entra na tua conta local.", "caption")
        self.caption.setWordWrap(True)
        col.addWidget(self.caption)
        col.addSpacing(30)
        self.field_label = label("Utilizador", "fieldLabel")
        col.addWidget(self.field_label)
        col.addSpacing(7)
        self.entry = QLineEdit()
        self.entry.setFixedHeight(47)
        self.entry.setMaxLength(1024)
        self.field_label.setBuddy(self.entry)
        col.addWidget(self.entry)
        self.note = label("", "note")
        self.note.setWordWrap(True)
        self.note.hide()
        col.addWidget(self.note)
        col.addSpacing(13)
        self.action = ContinueButton("Continuar")
        self.action.setFixedHeight(46)
        col.addWidget(self.action)
        self.back = QPushButton("Outra conta")
        self.back.setObjectName("back")
        self.back.setMinimumHeight(30)
        col.addSpacing(6)
        col.addWidget(self.back, 0, Qt.AlignmentFlag.AlignLeft)
        self.back.hide()
        self.entry.returnPressed.connect(self.submit)
        self.action.clicked.connect(self.submit)
        self.back.clicked.connect(self.change_account)
        self.t = QTimer(self)
        self.t.timeout.connect(self.tick)
        self.t.start(15000)
        self.tick()
        backend.connect("show-prompt", self.prompt)
        backend.connect("show-message", self.message)
        backend.connect("authentication-complete", self.complete)
        self.card.installEventFilter(self)
        self.account_view()
        if self.locked and self.hint:
            QTimer.singleShot(0, lambda: self.begin(self.hint))

    def eventFilter(self,obj,event):
        if obj is self.card and event.type()==QEvent.Type.LayoutRequest:
            self.place_content()
        return super().eventFilter(obj,event)

    def resizeEvent(self,event):
        super().resizeEvent(event)
        if hasattr(self,"back"):
            self.place_content()

    def place_content(self):
        art=self.artbox()
        w,h=self.width(),self.height()
        split=w>=790 and h>=485
        inset=max(19,min(52,round(art.width()*.071)))
        if not split:
            inset=19
        self.mark.adjustSize()
        self.mark.move(art.left()+inset,art.top()+inset)
        clock_font=native_font()
        clock_font.setPixelSize(min(108,max(62,round(art.width()*.143))) if split else (43 if art.height()>120 else 26))
        clock_font.setWeight(QFont.Weight.Light)
        self.clock.setFont(clock_font)
        self.clock.adjustSize();self.date.adjustSize()
        if split:
            baseline=art.bottom()-inset
            self.date.move(art.left()+inset,baseline-self.date.height())
            self.clock.move(art.left()+inset-3,self.date.y()-self.clock.height()-2)
            left,right=art.right()+1,w
            width=min(370,right-left-64)
            top,bottom=0,h
        else:
            self.clock.move(art.right()-inset-self.clock.width(),art.top()+inset-4)
            self.date.move(art.left()+inset,art.bottom()-inset-self.date.height())
            left,right=0,w
            width=max(144,min(370,w-40))
            top,bottom=art.bottom()+14,h-8
        lay=self.card.layout()
        height=lay.heightForWidth(width)
        if height<0:
            height=lay.sizeHint().height()
        self.card.setGeometry(left+(right-left-width)//2,max(top,top+(bottom-top-height)//2),width,height)

    def tick(self):
        now=QDateTime.currentDateTime()
        loc=QLocale("pt_PT")
        self.clock.setText(loc.toString(now,"HH:mm"))
        day=loc.toString(now,"dddd, d 'de' MMMM")
        self.date.setText(day[:1].upper()+day[1:])
        if self.isVisible():
            self.place_content()

    def feedback(self, text=""):
        self.note.setText(text[:340])
        self.note.setVisible(bool(text))

    def account_view(self):
        self.phase = "account"
        self.entry.clear()
        self.entry.setEchoMode(QLineEdit.EchoMode.Normal)
        self.entry.setInputMethodHints(Qt.InputMethodHint.ImhNoPredictiveText)
        self.entry.setText(self.account or self.hint)
        self.entry.setReadOnly(False)
        self.entry.setEnabled(True)
        self.entry.setAccessibleName("Utilizador")
        self.entry.setPlaceholderText("Nome de utilizador")
        self.field_label.setText("Utilizador")
        self.caption.setText("Entra na tua conta local." if not self.locked else "Identifica-te para retomar a sessão.")
        self.action.setText("Continuar")
        self.action.setEnabled(True)
        self.back.hide()
        self.entry.setFocus()
        self.entry.selectAll()

    def busy(self, phase):
        self.phase = phase
        self.action.setEnabled(False)
        self.entry.setEnabled(False)
        self.back.hide()

    def begin(self, name):
        self.account = name
        self.entry.clear()
        self.feedback()
        self.caption.setText(name)
        self.busy("waiting")
        try:
            if not self.backend.authenticate(name):
                self.failed("Não foi possível iniciar a autenticação.")
        except Exception:
            self.failed("Não foi possível contactar o serviço de entrada.")

    def submit(self):
        if self.phase == "account":
            name = self.entry.text().strip()
            if name:
                self.begin(name)
        elif self.phase == "prompt":
            # Never log or retain the response. PAM can ask for more than a single secret.
            response = self.entry.text()
            self.entry.clear()
            self.feedback()
            self.busy("waiting")
            try:
                if not self.backend.respond(response):
                    self.failed("Não foi possível enviar a resposta.")
            except Exception:
                self.failed("O serviço de entrada ficou indisponível.")
            finally:
                del response
        elif self.phase == "retry":
            self.begin(self.account)

    def prompt(self, _greeter, question, kind):
        if self.phase not in ("waiting", "prompt"):
            return
        secret = self.backend.is_secret(kind)
        self.phase = "prompt"
        self.entry.clear()
        self.entry.setEchoMode(QLineEdit.EchoMode.Password if secret else QLineEdit.EchoMode.Normal)
        self.entry.setInputMethodHints((Qt.InputMethodHint.ImhHiddenText | Qt.InputMethodHint.ImhSensitiveData |
                                       Qt.InputMethodHint.ImhNoPredictiveText) if secret else Qt.InputMethodHint.ImhNoPredictiveText)
        self.entry.setEnabled(True)
        simple = str(question).strip().rstrip(":").strip().casefold()
        title = "Palavra-passe" if simple in {"password", "palavra-passe", "senha"} else str(question).strip()[:160]
        self.field_label.setText(title)
        self.entry.setAccessibleName(title)
        self.entry.setPlaceholderText("")
        self.action.setEnabled(True)
        self.action.setText("Retomar" if self.locked else "Entrar")
        self.back.setVisible(not self.locked)
        self.entry.setFocus()

    def message(self, _greeter, message, _kind):
        if self.phase not in ("account", "starting", "cancelling"):
            self.feedback(str(message))

    def failed(self, reason):
        self.phase = "retry"
        self.entry.clear()
        self.entry.setEnabled(False)
        self.feedback(reason)
        self.action.setText("Tentar novamente")
        self.action.setEnabled(True)
        self.back.setVisible(not self.locked or not self.hint)
        self.action.setFocus()

    def change_account(self):
        if self.phase == "prompt":
            self.busy("cancelling")
            try:
                if not self.backend.cancel_authentication():
                    self.failed("Não foi possível mudar de conta.")
            except Exception:
                self.failed("O serviço de entrada ficou indisponível.")
        else:
            self.account = ""
            self.feedback()
            self.account_view()

    def complete(self, _greeter):
        if self.phase == "cancelling":
            self.account = ""
            self.feedback()
            self.account_view()
            return
        if self.phase not in ("waiting", "prompt"):
            return
        self.entry.clear()
        if not self.backend.get_is_authenticated():
            self.failed("Não foi possível autenticar. Verifica os dados e tenta novamente.")
            return
        self.busy("starting")
        try:
            if not self.backend.start_session_sync("vetra"):
                self.failed("A sessão não iniciou. Tenta novamente.")
        except Exception:
            self.failed("A sessão não iniciou. Tenta novamente.")


class LightDMBackend:
    def __init__(self):
        import gi
        gi.require_version("LightDM", "1")
        from gi.repository import GLib, LightDM
        self.gi = LightDM
        self.context = GLib.MainContext.default()
        self.native = LightDM.Greeter()
        # No mock credentials or alternate validation path in production.
        if not self.native.connect_to_daemon_sync():
            raise RuntimeError("Display manager unavailable")

    def __getattr__(self, name):
        return getattr(self.native, name)

    def is_secret(self, kind):
        return kind == self.gi.PromptType.SECRET

    def dispatch(self):
        # Qt/GLib integration varies by platform. Drain only queued, nonblocking work.
        for _ in range(12):
            if not self.context.pending():
                break
            self.context.iteration(False)


class SeatScreens:
    """LightDM owns an X screen *without* a window manager; size windows explicitly."""
    def __init__(self, app, gate):
        self.app, self.gate = app, gate
        self.backgrounds = {}
        self.wired = set()
        app.screenAdded.connect(self.refresh)
        app.screenRemoved.connect(self.refresh)
        app.primaryScreenChanged.connect(self.refresh)
        self.refresh()

    def refresh(self, *_):
        screens = self.app.screens()
        if not screens:
            return
        main = self.app.primaryScreen() or screens[0]
        for screen, window in list(self.backgrounds.items()):
            if screen not in screens or screen == main:
                window.hide()
                window.deleteLater()
                del self.backgrounds[screen]
        self.wired.intersection_update(screens)
        for screen in screens:
            if screen not in self.wired:
                screen.geometryChanged.connect(self.refresh)
                self.wired.add(screen)
            if screen == main:
                window = self.gate
            else:
                window = self.backgrounds.get(screen)
                if window is None:
                    window = Backdrop()
                    window.setAttribute(Qt.WidgetAttribute.WA_ShowWithoutActivating)
                    window.setWindowFlag(Qt.WindowType.WindowDoesNotAcceptFocus)
                    self.backgrounds[screen] = window
            window.winId()
            window.windowHandle().setScreen(screen)
            window.setGeometry(screen.geometry())
            window.show()
        self.gate.raise_()
        self.gate.activateWindow()


def main():
    app = QApplication(sys.argv)
    app.setApplicationName("Entrada Vetra")
    app.setFont(native_font())
    try:
        backend = LightDMBackend()
    except Exception:
        print("Vetra: serviço de autenticação indisponível.", file=sys.stderr)
        return 1
    gate = Gate(backend)
    screens = SeatScreens(app, gate)
    pump = QTimer()
    pump.timeout.connect(backend.dispatch)
    pump.start(35)
    return app.exec()


if __name__ == "__main__":
    sys.exit(main())
