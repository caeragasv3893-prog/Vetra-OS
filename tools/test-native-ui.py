#!/usr/bin/env python3
"""Exercise the actual Vetra WM and Qt shell in a disposable, authenticated Xvfb.

Requires the desktop's Python/Qt/Xlib dependencies plus Xvfb and xauth.
Example: python3 tools/test-native-ui.py --geometry 1920x1080 --scale 1.5 --evidence /tmp/vetra-ui
Use --tcp with --display-number N only in sandboxes without Unix-domain sockets.
This does not boot an ISO, change host settings or use an existing desktop.
"""
from __future__ import annotations

import argparse
import contextlib
import json
import os
from pathlib import Path
import runpy
import secrets
import shutil
import subprocess as sp
import sys
import tempfile
import time
import traceback


def args():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--source", type=Path, default=Path(__file__).resolve().parents[1] / "live/root/usr/local/share/vetra")
    p.add_argument("--geometry", default="1920x1080")
    p.add_argument("--scale", type=float, default=1.0)
    p.add_argument("--display-number", type=int)
    p.add_argument("--tcp", action="store_true")
    p.add_argument("--dock-preview", action="store_true", help="Require grouped window previews and real minimized-window restoration (wmctrl, xdotool).")
    p.add_argument("--evidence", type=Path)
    p.add_argument("--inside", action="store_true", help=argparse.SUPPRESS)
    return p.parse_args()


def inside(opts):
    # This branch runs only on the fresh X server, HOME and runtime started below.
    from Xlib import X, XK, display
    from Xlib.ext import xtest
    from PyQt6.QtCore import QPoint, QRect, Qt, QTimer
    from PyQt6.QtTest import QTest
    from PyQt6.QtWidgets import QApplication, QAbstractButton, QSlider

    source = opts.source.resolve()
    sys.path.insert(0, str(source))
    app_exec = QApplication.exec
    metrics = {}
    checks = []

    def check(name, condition):
        if not condition:
            raise AssertionError(name)
        checks.append(name)

    def settle(pred, name, timeout=3.0):
        end = time.monotonic() + timeout
        while not pred() and time.monotonic() < end:
            QTest.qWait(20)
        check(name, pred())

    def bounds(widget):
        return QRect(widget.mapToGlobal(QPoint(0, 0)), widget.size())

    def snapshot(screen, name):
        if opts.evidence:
            QTest.qWait(180)  # allow the X server to paint and present the mapped surface
            pix = screen.grabWindow(0)
            if pix.isNull() or not pix.save(str(opts.evidence / (name + ".png"))):
                raise RuntimeError(f"Could not capture {name} on the test display")

    def exercise():
        app = QApplication.instance()
        result = 1
        conn = None
        clients = []
        try:
            from data import modify, prefs
            conn = display.Display()
            root = conn.screen().root
            def keys(*names):
                codes = [conn.keysym_to_keycode(XK.string_to_keysym(k)) for k in names]
                for code in codes: xtest.fake_input(conn, X.KeyPress, code)
                for code in reversed(codes): xtest.fake_input(conn, X.KeyRelease, code)
                conn.sync()

            def wm_ready():
                prop = root.get_full_property(conn.intern_atom("_NET_SUPPORTING_WM_CHECK"), X.AnyPropertyType)
                if prop is None or not len(prop.value): return False
                guard = conn.create_resource_object("window", prop.value[0])
                name = guard.get_full_property(conn.intern_atom("_NET_WM_NAME"), X.AnyPropertyType)
                return name is not None and bytes(name.value) == b"Vetra"

            settle(wm_ready, "Vetra WM owns the isolated display")
            panel = next(w for w in app.topLevelWidgets() if hasattr(w, "launcher") and hasattr(w, "quick") and hasattr(w, "tray"))
            screen = app.primaryScreen()
            work = screen.geometry()
            metrics.update(logical=[work.width(), work.height()], dpr=screen.devicePixelRatio(),
                           physical=[root.get_geometry().width, root.get_geometry().height])
            check("native output size", metrics["physical"] == list(map(int, opts.geometry.split("x"))))
            check("requested Qt scale", abs(metrics["dpr"] - opts.scale) < 0.02)

            def surfaces():
                for name, widget in [("dock", panel), ("workspace bar", panel.brand), ("status bar", panel.tray)]:
                    check(f"{name} fully on screen", widget.isVisible() and work.contains(bounds(widget)))
                check("top bars do not overlap", not bounds(panel.brand).intersects(bounds(panel.tray)))
                # Clickable elements should keep separate hit regions even when the layout shrinks.
                buttons = [b for b in panel.findChildren(QAbstractButton) if b.isVisible()]
                check("dock has app buttons", len(buttons) >= 3)
                for i, b in enumerate(buttons):
                    rect = bounds(b)
                    check("dock button fits", bounds(panel).contains(rect) and min(rect.width(), rect.height()) >= 24)
                    check("dock buttons do not overlap", all(not rect.intersects(bounds(other)) for other in buttons[i+1:]))
                return buttons

            surfaces()
            snapshot(screen, "desktop-dark")
            opener = next((b for b in panel.tray.findChildren(QAbstractButton)
                           if "controlos" in (b.toolTip() + b.accessibleName()).casefold()), None)
            check("quick controls has a named top-bar button", opener is not None)
            QTest.mouseClick(opener, Qt.MouseButton.LeftButton)
            settle(panel.quick.isVisible, "top-bar click opens quick controls")
            QTest.qWait(350)
            check("quick controls fits", work.contains(bounds(panel.quick)))
            faders = [b for b in panel.quick.findChildren(QSlider) if b.isVisible()]
            check("two independent faders", len(faders) == 2 and not bounds(faders[0]).intersects(bounds(faders[1])))
            for b in faders:
                check("fader accessible and visible", bool(b.accessibleName()) and bounds(panel.quick).contains(bounds(b)))
            snapshot(screen, "quick-dark")
            keys("Escape")
            settle(lambda: not panel.quick.isVisible(), "Escape closes quick controls")
            keys("Control_L", "Escape")
            settle(panel.launcher.isVisible, "Ctrl+Esc opens overview through X11")
            search = panel.launcher.search
            settle(search.hasFocus, "overview focuses search")
            QTest.keyClicks(search, "nota")
            settle(lambda: bool(panel.launcher.result) and all("nota" in str(item).casefold() for item in panel.launcher.result),
                   "overview search filters results")
            keys("Escape")
            settle(lambda: not search.text(), "Escape first clears a query")
            keys("Escape")
            settle(lambda: not panel.launcher.isVisible(), "second Escape dismisses overview")

            modify(theme="Pérola", still=True)
            settle(lambda: app.still and prefs().get("theme") == "Pérola", "reduced motion preference applied", 4)
            QTest.qWait(600)
            surfaces()
            snapshot(screen, "desktop-light")
            QTest.mouseClick(opener, Qt.MouseButton.LeftButton)
            settle(panel.quick.isVisible, "light quick controls opens")
            snapshot(screen, "quick-light")
            keys("Escape")
            settle(lambda: not panel.quick.isVisible(), "light quick controls dismisses")
            if opts.dock_preview:
                for name in ("wmctrl", "xdotool"):
                    check(f"{name} available for native restoration", shutil.which(name) is not None)

                def xprop(name):
                    prop=root.get_full_property(conn.intern_atom(name), X.AnyPropertyType)
                    return [] if prop is None else list(prop.value)

                def move(widget):
                    pt = widget.mapToGlobal(widget.rect().center())
                    dpr = screen.devicePixelRatio()
                    xtest.fake_input(conn, X.MotionNotify, x=round(pt.x()*dpr), y=round(pt.y()*dpr))
                    conn.sync()

                ids = []
                for folder in ("Imagens", "Documentos"):
                    old = set(xprop("_NET_CLIENT_LIST"))
                    proc = sp.Popen([sys.executable, str(source/"files.py"), str(Path.home()/folder)])
                    clients.append(proc)
                    settle(lambda: bool(set(xprop("_NET_CLIENT_LIST"))-old), f"native Files opens {folder}", 5)
                    xid = (set(xprop("_NET_CLIENT_LIST"))-old).pop()
                    ids.append(xid)
                    settle(lambda:xprop("_NET_ACTIVE_WINDOW")==[xid], "new Files is active")
                hidden, focused = ids
                sp.run(["xdotool", "windowminimize", str(hidden)], check=True)
                def is_hidden():
                    w = conn.create_resource_object("window", hidden)
                    prop = w.get_full_property(conn.intern_atom("_NET_WM_STATE"), X.AnyPropertyType)
                    return prop is not None and conn.intern_atom("_NET_WM_STATE_HIDDEN") in prop.value
                settle(is_hidden, "first Files really minimized")
                item = panel.findChild(QAbstractButton, "vetraDock_files")
                check("Files has a uniquely named dock button", item is not None)
                move(item)
                def current_peek():
                    return next((w for w in app.topLevelWidgets()
                                 if w.objectName()=="vetraDockPeek" and w.isVisible()), None)
                settle(lambda:current_peek() is not None, "hover opens the grouped preview without click")
                peek = current_peek()
                cards = [peek.findChild(QAbstractButton, f"vetraDockWindow_{x}") for x in ids]
                check("both real XIDs and accessible titles present",
                      all(b is not None and b.isVisible() and b.accessibleName() for b in cards))
                check("different folders can be distinguished without images",
                      all(name in btn.accessibleName() for name, btn in zip(("Imagens", "Documentos"), cards)))
                check("previews fit screen", work.contains(bounds(peek)))
                check("hover did not steal focus", xprop("_NET_ACTIVE_WINDOW")==[focused])
                snapshot(screen, "dock-two-files")
                move(cards[0])
                QTest.qWait(120)
                check("preview survives crossing the dock gap", peek.isVisible())
                for kind in (X.ButtonPress, X.ButtonRelease):
                    xtest.fake_input(conn, kind, 1)
                conn.sync()
                settle(lambda:xprop("_NET_ACTIVE_WINDOW")==[hidden] and not is_hidden(),
                       "clicking the minimized preview restores the exact window")
                settle(lambda:current_peek() is None, "activating a preview dismisses it")
            result = 0
        except BaseException:
            traceback.print_exc()
        finally:
            for proc in clients:
                if proc.poll() is None: proc.terminate()
                try: proc.wait(timeout=2)
                except sp.TimeoutExpired: proc.kill(); proc.wait()
            if conn: conn.close()
            report = {"passed": result == 0, "checks": checks, **metrics}
            if opts.evidence:
                (opts.evidence / "ui-checks.json").write_text(json.dumps(report, indent=2, ensure_ascii=False))
            print(json.dumps(report, ensure_ascii=False), flush=True)
            app.exit(result)

    # Install the probe immediately before the real shell starts its normal event loop.
    def run_event_loop():
        QTimer.singleShot(1100, exercise)
        return app_exec()
    QApplication.exec = staticmethod(run_event_loop)
    runpy.run_path(str(source / "shell.py"), run_name="__main__")


def main():
    opts = args()
    if opts.inside:
        if os.environ.get("VETRA_UI_TEST_CHILD") != "1":
            raise RuntimeError("The test controls its own isolated X server.")
        return inside(opts)
    src = opts.source.resolve()
    width, height = map(int, opts.geometry.split("x"))
    if not (320 <= width <= 8192 and 320 <= height <= 8192 and .5 <= opts.scale <= 4):
        raise SystemExit("Unsupported test geometry or scale.")
    evidence = opts.evidence.resolve() if opts.evidence else None
    if evidence: evidence.mkdir(parents=True, exist_ok=True)
    number = opts.display_number
    if number is None:
        number = next((n for n in range(140, 400) if not Path(f"/tmp/.X{n}-lock").exists()), None)
    if number is None or not 1 <= number <= 999 or Path(f"/tmp/.X{number}-lock").exists():
        raise SystemExit("X display occupied; choose a different --display-number.")
    xserver = os.environ.get("XVFB") or shutil.which("Xvfb")
    if not xserver or not shutil.which("xauth"):
        raise SystemExit("Install Xvfb and xauth, or set XVFB to its executable.")
    with tempfile.TemporaryDirectory(prefix="vetra-ui-") as tmp:
        base = Path(tmp)
        home, runtime = base/"home", base/"run"
        for p in (home, runtime): p.mkdir(mode=0o700)
        auth = base / "xauth"
        auth.touch(mode=0o600)
        disp = f"{'127.0.0.1' if opts.tcp else ''}:{number}"
        sp.run(["xauth", "-f", str(auth), "add", disp, "MIT-MAGIC-COOKIE-1", secrets.token_hex(16)], check=True)
        env = dict(os.environ, HOME=str(home), DISPLAY=disp, XAUTHORITY=str(auth), XDG_RUNTIME_DIR=str(runtime),
                   XDG_CONFIG_HOME=str(home/".config"), XDG_CACHE_HOME=str(home/".cache"), XDG_DATA_HOME=str(home/".local/share"),
                   QT_QPA_PLATFORM="xcb", QT_SCALE_FACTOR=str(opts.scale), VETRA_UI_TEST_CHILD="1",
                   DBUS_SESSION_BUS_ADDRESS=f"unix:path={runtime}/absent-bus", PULSE_SERVER=f"unix:{runtime}/absent-pulse")
        env.pop("WAYLAND_DISPLAY", None)
        state = home/".local/share/vetra"
        state.mkdir(parents=True)
        for folder in ("Documentos", "Imagens", "Transferências", "Ambiente de Trabalho"):
            (home/folder).mkdir()
        (state/"desktop.json").write_text('{"theme":"Noite"}')
        xv = [xserver, f":{number}", "-screen", "0", f"{width}x{height}x24", "-auth", str(auth)]
        xv += ["-listen", "tcp", "-nolisten", "unix", "-nolisten", "local"] if opts.tcp else ["-nolisten", "tcp"]
        with contextlib.ExitStack() as stack:
            def start(argv):
                proc = sp.Popen(argv, env=env)
                def stop():
                    if proc.poll() is None: proc.terminate()
                    try: proc.wait(timeout=3)
                    except sp.TimeoutExpired: proc.kill(); proc.wait()
                stack.callback(stop)
                return proc
            server = start(xv)
            for _ in range(75):
                if server.poll() is not None: raise RuntimeError("Xvfb did not start")
                if sp.run(["xdpyinfo"], env=env, stdout=sp.DEVNULL, stderr=sp.DEVNULL).returncode == 0: break
                time.sleep(.08)
            else: raise RuntimeError("Xvfb not ready")
            start([sys.executable, str(src/"wm.py")])
            cmd = [sys.executable, str(Path(__file__).resolve()), "--inside", "--source", str(src), "--scale", str(opts.scale), "--geometry", opts.geometry]
            if evidence: cmd += ["--evidence", str(evidence)]
            if opts.dock_preview: cmd += ["--dock-preview"]
            return sp.run(cmd, env=env, timeout=50).returncode


if __name__ == "__main__":
    sys.exit(main())
