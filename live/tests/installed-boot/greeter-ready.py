"""Disposable CI only. Observe focus in the shipping greeter; never read input.

No mock backend, focus changes, event injection, screenshots, password or X
cookie access. Only public form geometry, role and revision are exported in a
test-only 0700 runtime directory. The private file is gone at every reboot.
"""
import importlib.util
import os
from pathlib import Path
import sys
from PyQt6.QtCore import QTimer
from PyQt6.QtWidgets import QApplication, QLineEdit

SOURCE = Path("/usr/local/share/vetra/greeter.py")
STATE = Path("/run/vetra-ci-greeter-ready")


def role(app):
    gate = app.activeWindow()
    if not gate or not gate.isVisible() or not gate.isActiveWindow(): return "none"
    field = app.focusWidget()
    if not field or not field.isVisible() or not field.isEnabled() or not field.hasFocus(): return "none"
    phase = getattr(gate, "phase", None)
    if phase == "retry" and field is getattr(gate, "action", None): return "retry"
    if not isinstance(field, QLineEdit) or field is not getattr(gate, "entry", None): return "none"
    if not field.isVisibleTo(gate) or field.isReadOnly(): return "none"
    mode = field.echoMode()
    if phase == "account" and mode == QLineEdit.EchoMode.Normal: return "account"
    if phase == "prompt" and mode == QLineEdit.EchoMode.Password: return "secret"
    return "none"


def watch(app, directory=STATE):
    pid = str(os.getpid())
    last = None
    seq = 0

    def observe():
        nonlocal last,seq
        current = role(app)
        # With no X window manager, activation can be deferred until the
        # first real pointer click. Export only the visible field centre,
        # in QEMU absolute tablet coordinates. Never manipulate focus here.
        if current=="none" and not (directory/(pid+".target")).exists():
            for win in app.topLevelWidgets():
                if not win.isVisible() or getattr(win,"phase",None) not in ("account","prompt"):continue
                entry=win.entry
                if not entry.isVisible() or not entry.isEnabled() or entry.isReadOnly(): continue
                pt=entry.mapToGlobal(entry.rect().center())
                rect=win.screen().geometry()
                if not rect.contains(pt):continue
                x=round((pt.x()-rect.x())*32767/rect.width())
                y=round((pt.y()-rect.y())*32767/rect.height())
                (directory/(pid+".target")).write_text(f"{x} {y}",encoding="ascii")
        if current == last: return
        seq += 1
        tmp=directory/(pid+".new")
        with tmp.open("w",encoding="ascii") as f: f.write(str(seq)+" "+current+"\n")
        tmp.replace(directory/pid)
        last=current
    timer=QTimer(app)
    timer.timeout.connect(observe)
    timer.start(80)
    app._fixture_focus_timer=timer


def run():
    assert sys.argv[1:]==[str(SOURCE)]
    assert Path("/sys/class/dmi/id/product_name").read_text().strip()=="VetraInstallCI"
    assert STATE.is_dir() and STATE.stat().st_uid==os.getuid() and os.getuid()!=0
    assert (STATE.stat().st_mode & 0o077)==0
    os.umask(0o077)
    spec=importlib.util.spec_from_file_location("vetra_greeter_native",SOURCE)
    greeter=importlib.util.module_from_spec(spec)
    spec.loader.exec_module(greeter)
    # The *only* attachment is a read-only QTimer in QApplication. main(),
    # Gate, LightDMBackend and every PAM method are the untouched originals.
    class ObservedApplication(QApplication):
        def __init__(self,*args):
            super().__init__(*args)
            watch(self)
    greeter.QApplication=ObservedApplication
    return greeter.main()


if __name__=="__main__": sys.exit(run())
