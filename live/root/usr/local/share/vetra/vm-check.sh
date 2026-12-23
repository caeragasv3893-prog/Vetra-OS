#!/bin/bash
# Called only by the headless test guest. Disposable test disk and no network.
set -eu
trap 'echo VETRA_VM_FAILED at $LINENO' ERR
wait_for() {
    local n
    for n in {1..100}; do
        if "$@" >/dev/null 2>&1; then return 0; fi
        sleep .15
    done
    echo "Missing: $*"
    wmctrl -lxG
    return 1
}
has() { wmctrl -l | grep -q "$1"; }
focused() { xdotool getactivewindow getwindowname | grep -q "$1"; }
wait_for test -f "$XDG_RUNTIME_DIR/vetra-ready"
wmctrl -m | grep 'Name: Vetra'
test ! -d "$HOME/Documents"
test -d "$HOME/Documentos"
# A pristine desktop has no manufactured shortcuts. Drag a real file and verify its saved position.
python3 -c 'from data import DESK;(DESK/"vetra-arrastar.txt").write_text("Vetra")'
sleep 1.4
read -r sw sh < <(xdotool getdisplaygeometry)
target_col=1
export target_col
xdotool mousemove "$((sw-65))" 89 mousedown 1
sleep .3
xdotool mousemove "$((sw-65-100*target_col))" 89
sleep .4
xdotool mouseup 1
sleep .4
python3 - <<'PY'
from data import *
assert prefs().get("positions",{}).get(str(DESK/"vetra-arrastar.txt"))==[int(os.environ["target_col"]),0],prefs()
(DESK/"vetra-arrastar.txt").unlink()
modify(positions={})
p=DESK/"teste.txt"
p.write_text("Vetra")
preserve(p)
archive=pack([p])
assert (unpack(archive)/p.name).read_text()=="Vetra"
recycle([p])
assert not p.exists()
restore(recycled()[0][2])
assert p.read_text()=="Vetra"
p.unlink()
archive.unlink()
(DESK/"teste"/"teste.txt").unlink()
(DESK/"teste").rmdir()
from inbox import local
local().dismiss()
PY
read -r sw sh < <(xdotool getdisplaygeometry)
echo "VETRA_RESOLUTION ${sw}x${sh}"
xdotool mousemove 196 240 click 1
echo VETRA_DESKTOP_READY
for n in {1..320}; do
    if has Ficheiros; then break; fi
    sleep .15
done
has Ficheiros
echo VETRA_FILES_READY
sleep 7
xdotool mousemove "$((sw-162))" 22 click 1
sleep 1.3
echo VETRA_QUICK
sleep 3
xdotool key Escape
sleep .35
wmctrl -lxG
xdotool key ctrl+t
sleep .4
xdotool key ctrl+Tab
sleep .3
xdotool key ctrl+w
wait_for focused Ficheiros
vetra notes &
wait_for focused Notas
# Exercise real cross-process thumbnails on the disposable guest, not on the host screen.
note_wid=$(xdotool getactivewindow)
note_pid=$(xdotool getwindowpid "$note_wid")
python3 - "$note_wid" "$note_pid" <<'PREVIEW'
import sys
from pathlib import Path
from PyQt6.QtCore import QObject, QTimer
from PyQt6.QtWidgets import QApplication
from dock_preview import MAX_H, MAX_W, endpoint, request_window

app = QApplication(["vetra-test-preview"])
owner = QObject()
wid, pid = map(int, sys.argv[1:])
socket_path = endpoint(wid, pid)
assert socket_path is not None, "missing private preview endpoint"
received = []

def ready(pix):
    if not pix.isNull() and 0 < pix.width() <= MAX_W and 0 < pix.height() <= MAX_H:
        received.append((pix.width(), pix.height()))
        app.quit()

def try_once():
    if Path(socket_path).is_socket():
        request_window(owner, wid, pid, ready)

retry = QTimer()
retry.timeout.connect(try_once)
retry.start(1050)
QTimer.singleShot(0, try_once)
QTimer.singleShot(5000, app.quit)
app.exec()
assert received, "expected a real, visible Notes preview via same-user local transport"
print("VETRA_DOCK_PREVIEW_OK", *received[0])
PREVIEW
xdotool key alt+Tab
wait_for focused Ficheiros
xdotool key super+Left
sleep .35
read -r sw sh < <(xdotool getdisplaygeometry)
wid=$(xdotool getactivewindow)
# Usable width after reserving the menu bar and bottom Dock.
aw=$(wmctrl -d | awk 'NR==1{split($9,a,"x"); print a[1]}')
xdotool getwindowgeometry --shell "$wid" | grep -x "WIDTH=$((aw/2))"
xdotool key super+Up
sleep .35
xdotool getwindowgeometry --shell "$wid" | grep -x "WIDTH=$aw"
xdotool key super+Down
sleep .35
xdotool windowminimize "$wid"
wait_for focused Notas
wmctrl -ia "$wid"
wait_for focused Ficheiros
xdotool key alt+F4
wait_for focused Notas
xdotool key alt+F4
xdotool key super+2
sleep .4
wmctrl -d | grep '^1  *\*'
xdotool key super+1
sleep .4
wmctrl -d | grep '^0  *\*'
echo VETRA_WM_OK
# Check the mapped X11 surface in the disposable guest. Moving across children
# must neither remap the window nor leave a large input shape over the desktop.
python3 - <<'PYTEST'
import time
from Xlib import X,display,error
from Xlib.ext import shape
d=display.Display()
root=d.screen().root
title=d.intern_atom("_NET_WM_NAME")
def locate():
    for w in root.query_tree().children:
        try:
            p=w.get_full_property(title,X.AnyPropertyType)
            if p and bytes(p.value).decode("utf8","replace")=="Vetra · Música":
                return w
        except error.XError:pass
def wait(check):
    end=time.monotonic()+4
    while time.monotonic()<end:
        result=check()
        if result:return result
        time.sleep(.04)
    raise AssertionError("Timeout waiting for the top panel")
win=wait(locate)
def geometry():
    g=win.get_geometry()
    assert win.get_attributes().map_state==X.IsViewable
    return (g.x,g.y,g.width,g.height)
fixed=geometry()
cx=fixed[0]+fixed[2]//2
def height():
    assert geometry()==fixed
    rows=win.shape_get_rectangles(shape.SK.Input).rectangles
    return max(r.y+r.height for r in rows)-min(r.y for r in rows)
def point(x,y):
    root.warp_pointer(x,y)
    d.sync()
point(4,root.get_geometry().height-60)
wait(lambda:height()<=36)
for _ in range(3):
    point(cx,15)
    wait(lambda:height()>115)
    point(cx+40,65)
    time.sleep(.26)
    assert height()>115
    point(4,root.get_geometry().height-60)
    time.sleep(.065)
    point(cx,15)
    time.sleep(.23)
    assert height()>115
    point(4,root.get_geometry().height-60)
    wait(lambda:height()<=36)
    time.sleep(.12)
assert height()<=36
# The native X window stays stationary. Its XShape silhouette, not its static
# backing rectangle, must grow through intermediate sizes. In an empty
# live session the real music panel shows its note, text and actionable player button.
avail=root.get_geometry()
assert fixed[2]==min(388,max(200,avail.width-32)),fixed
def ink(raw,x,y,w,h):
    return sum(1 for row in range(y,y+h) for col in range(x,x+w)
               if min(raw[(row*fixed[2]+col)*4:(row*fixed[2]+col)*4+3])>=150)
def content():
    raw=root.get_image(fixed[0],fixed[1],fixed[2],fixed[3],X.ZPixmap,0xffffffff).data
    note=ink(raw,40,36,31,31); title=ink(raw,91,27,fixed[2]-124,25)
    detail=ink(raw,91,52,fixed[2]-124,19);button=ink(raw,81,85,132,34)
    return (note,title,detail,button) if note>12 and title>40 and detail>30 and button>35 else None
for cycle in range(2):
    point(4,avail.height-60);wait(lambda:height()<=36)
    point(cx,15)
    profile=[];deadline=time.monotonic()+1.3
    while time.monotonic()<deadline and (not profile or profile[-1]<152):
        h=height()
        if not profile or profile[-1]!=h:profile.append(h)
        time.sleep(.012)
    assert any(36<h<150 for h in profile) and profile[-1]==152,("missing real morph",profile)
    time.sleep(.30)
    assert wait(content)
    if not cycle:
        print("VETRA_CAPTURE music",flush=True);time.sleep(1.3)
        print("VETRA_MUSIC_CONTENT_OK",wait(content),profile,flush=True)
    point(4,avail.height-60);wait(lambda:height()<=36)
print("VETRA_TOP_PANEL_OK",fixed)
PYTEST
if [[ $sw == 1920 && $sh == 1080 ]]; then
    xdotool mousemove "$((sw-44))" 20 click 1
    sleep .8
    echo VETRA_CAPTURE calendar
    sleep 1.4
    xdotool key Escape
    xdotool mousemove "$((sw-1))" "$((sh/2))"
    sleep 1.1
    xdotool mousemove "$((sw-26))" "$((sh/2))"
    sleep .25
    echo VETRA_CAPTURE modes
    sleep 1.3
    xdotool mousemove 195 241
    sleep .6
fi
# Regressions that previously passed the app-launch smoke without saving a note.
note="$HOME/Documentos/ci-note.txt"
printf 'Vetra' > "$note"
vetra notes "$note" &
note_pid=$!
wait_for focused Notas
xdotool key ctrl+End
xdotool type ' testado'
xdotool key ctrl+s
sleep .5
grep -qx 'Vetra testado' "$note"
xdotool key alt+F4
wait "$note_pid"
vetra notes "$note" &
note_pid=$!
wait_for focused Notas
xdotool key ctrl+f
xdotool type 'testado'
xdotool key Escape
xdotool key alt+F4
wait "$note_pid"
rm "$note"
echo VETRA_NOTES_SAVE_OK
# Drag Notes from the second row to the middle workspace on the reference display.
if [[ $sw == 1920 && $sh == 1080 ]]; then
    xdotool key ctrl+Escape
    sleep 2
    xdotool mousemove 497 821 mousedown 1
    sleep .25
    xdotool mousemove 720 580
    sleep .2
    xdotool mousemove 958 359
    sleep .5
    echo VETRA_CAPTURE drag
    sleep 2
    xdotool mouseup 1
    wait_for focused Notas
    wmctrl -d | grep '^1  *\*'
    echo VETRA_DROP_OK
    xdotool key alt+F4
    sleep .4
    xdotool key super+1
    sleep .6
fi
python3 - <<'PY'
from PyQt6.QtGui import QGuiApplication, QPdfWriter, QPainter
app=QGuiApplication([])
writer=QPdfWriter("/tmp/Vetra.pdf")
p=QPainter(writer)
p.drawText(100,300,"Vetra OS")
p.end()
PY
for pair in calc:Calculadora settings:Definições monitor:Monitor photos:Imagens terminal:Terminal pdf:Documentos media:Multimédia display:Ecrã web:Navegador personal:Personalizar tasks:Tarefas agenda:Calendário writer:Escrever tables:Tabelas slides:Slides mail:Correio store:Loja voice:Gravador capture:Captura history:Histórico trash:Reciclagem backup:Cópias remote:Remoto devices:Dispositivos archive:Arquivo; do
    name=${pair%:*}
    title=${pair#*:}
    if [[ $name == pdf ]]; then
        vetra pdf /tmp/Vetra.pdf &
        title="Vetra.pdf"
    else
        vetra "$name" &
    fi
    app_pid=$!
    wait_for focused "$title"
    sleep .65
    if [[ $name == settings || $name == personal ]]; then
        echo "VETRA_CAPTURE $name"
        sleep 3
    fi
    if [[ $name == calc ]]; then
        xdotool key 2 3 Return
        wait_for focused "23"
    fi
    xdotool key alt+F4
    for n in {1..50}; do
        if ! kill -0 "$app_pid" 2>/dev/null; then break; fi
        sleep .1
    done
    if kill -0 "$app_pid" 2>/dev/null; then
        echo "VETRA_VM_FAILED $name still running"
        exit 1
    fi
    wait "$app_pid"
    echo "VETRA_APP_OK $name"
done
# Verify actual Qt raster sizes and local-thumbnail IPC on the guest OS.
# Offscreen avoids distracting the shell while rendering a test widget.
QT_QPA_PLATFORM=offscreen python3 tests/test_vector_icons.py
QT_QPA_PLATFORM=offscreen python3 tests/dock_preview_smoke.py
echo VETRA_DOCK_PRIVATE_FIXTURE_OK
# Exercise desktop repaint regions and concurrent preferences in isolated temporary homes.
QT_QPA_PLATFORM=offscreen python3 tests/test-desktop-refresh.py --require-partial
python3 tests/test_preferences.py
# Installed service discovery on the actual guest bus; no third-party notification content.
python3 tests/notification_bus_smoke.py
VETRA_ISOLATED_TEST=1 python3 tests/notification_panel_x11.py
echo VETRA_NOTIFICATION_PANEL_OK
echo VETRA_NOTIFICATION_BUS_OK
QT_QPA_PLATFORM=offscreen python3 tests/notification_ui_smoke.py
# Native, local-only MPRIS control and the single-Super search shortcut.
VETRA_DISPOSABLE_X11_TEST=1 python3 tests/music_search_guest.py
# Real application data fixture runs in a newly created HOME; no user documents.
python3 tests/native_apps_smoke.py
echo VETRA_NATIVE_APPS_OK
# Native Explorer workflow and search/transfer invariants on private fixtures.
VETRA_SRC=/usr/local/share/vetra python3 tests/test_file_search.py
PYTHONPATH=/usr/local/share/vetra python3 tests/test_file_ops.py
VETRA_SRC=/usr/local/share/vetra python3 tests/explorer_workflow_smoke.py
VETRA_SRC=/usr/local/share/vetra python3 tests/file_commands_ui_probe.py
echo VETRA_EXPLORER_OK
test -f /run/vetra-persistent
echo VETRA_PERSIST_OK > "$HOME/Documentos/ci-check.txt"
sync
# Verify the other theme in the same live session.
python3 -c 'from data import modify; modify(theme="Pérola")'
xdotool mousemove 180 215
sleep 2.7
echo VETRA_SUITE_OK
