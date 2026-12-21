"""Vetra's local LightDM conversation view. LightDM and Debian PAM own authentication.

This process does not query shadow, save credentials, or implement a second login path.
It runs as the display manager's unprivileged greeter on its own X display.
"""
import sys
from pathlib import Path
from PyQt6.QtCore import QDateTime,QLocale,Qt,QTimer
from PyQt6.QtWidgets import QApplication,QLineEdit
# LightDM invokes Python with -I. Import this one root-packaged sibling
# explicitly: neither cwd, user site nor an inherited PYTHONPATH is trusted.
import importlib.util
def _seat_module(name):
    spec=importlib.util.spec_from_file_location("vetra_login_"+name,Path(__file__).resolve().with_name(name+".py"))
    mod=importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod
_depth=_seat_module("seat_depth")
_visual=_seat_module("seat_view")
_visual.depth=_depth
_buttons=_seat_module("seat_buttons")
_caps=_seat_module("seat_caps")
SeatView,Backdrop,native_font,BRAND=_visual.SeatView,_visual.Backdrop,_visual.native_font,_visual.BRAND


class Gate(SeatView):
    def __init__(self, backend):
        super().__init__()
        self.backend=backend
        self.phase="account"
        self.account=""
        self.locked=bool(backend.get_lock_hint())
        self.hint=backend.get_select_user_hint() or ""
        self.setWindowTitle("Entrada · Vetra")
        self.build(BRAND)
        factory=getattr(backend,"seat_options",None)
        self.controls=_buttons.SeatControls(self,factory(self) if callable(factory) else None)
        self.caps_watcher=_caps.watch_caps(self.entry,self.indicate_caps)
        self.initialized=True
        self.caps_hint.setVisible(False)
        self.entry.returnPressed.connect(self.submit)
        self.action.clicked.connect(self.submit)
        self.back.clicked.connect(self.change_account)
        self.t=QTimer(self)
        self.t.timeout.connect(self.tick)
        self.t.start(15000)
        self.tick()
        backend.connect("show-prompt", self.prompt)
        backend.connect("show-message", self.message)
        backend.connect("authentication-complete", self.complete)
        self.account_view()
        if self.locked and self.hint:
            QTimer.singleShot(0,lambda:self.begin(self.hint))

    def tick(self):
        now=QDateTime.currentDateTime()
        loc=QLocale("pt_PT")
        self.clock.setText(loc.toString(now,"HH:mm"))
        day=loc.toString(now,"dddd, d 'de' MMMM")
        self.date.setText(day[:1].upper()+day[1:])
        if self.locked:self.month.set_day(now.date())
        if self.isVisible():
            self.place_content()

    def feedback(self, text=""):
        self.note.setText(text[:340])
        self.note.setVisible(bool(text))
        self.place_content()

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
        self.visual_state("account")

    def busy(self, phase):
        self.phase = phase
        self.action.setEnabled(False)
        self.entry.setEnabled(False)
        self.back.hide()

        self.visual_state()

    def begin(self, name):
        self.account = name
        self.entry.clear()
        self.feedback()
        self.caption.setText("Conta local · "+name)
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

        self.visual_state("prompt")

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
        self.visual_state("retry")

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
    @staticmethod
    def seat_options(parent):
        return _buttons.OptionProbe(parent)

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
