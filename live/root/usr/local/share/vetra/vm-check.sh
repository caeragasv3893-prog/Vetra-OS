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
            if p and bytes(p.value).decode("utf8","replace")=="Vetra · Foco e tarefas":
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
# backing rectangle, must grow through intermediate sizes. Inspect real dial,
# list text and action pixels inside each responsive layout, even at 640×480.
avail=root.get_geometry()
if avail.width>=1078:assert fixed[2]==550,("unexpected default width",fixed)
pad,header=24,34
bodyw=fixed[2]-2*pad
compact=bodyw<414
cw=bodyw if compact else 184
left=89 if compact else 16
bw=(cw-left-18)//2
action_x=pad+left+bw+6;action_y=header+(51 if compact else 168)
def content():
    raw=root.get_image(fixed[0],fixed[1],fixed[2],min(fixed[3],avail.height-fixed[1]),X.ZPixmap,0xffffffff).data
    def count(x,y,w,h,kind):
        n=0
        for row in range(y,y+h):
            offset=(row*fixed[2]+x)*4
            for i in range(offset,offset+4*w,4):
                b,g,r=raw[i:i+3]
                if (max(b,g,r)<100 if kind=="dark" else min(b,g,r)>205 and max(b,g,r)-min(b,g,r)<20):n+=1
        return n
    dial=count(pad+(8 if compact else 16),header+(7 if compact else 13),74,74,"ink")
    labels=count(pad+(0 if compact else 198),header+(95 if compact else 0),bodyw-(0 if compact else 198)-4,108,"ink")
    plate=count(action_x+2,action_y+2,bw-4,24,"ink")
    letters=count(action_x+7,action_y+7,bw-14,14,"dark")
    return (dial,labels,plate,letters) if dial>115 and labels>75 and plate>bw*9 and letters>12 else None
for cycle in range(2):
    point(4,avail.height-60);wait(lambda:height()<=36)
    point(cx,15)
    profile=[];deadline=time.monotonic()+1.3
    while time.monotonic()<deadline and (not profile or profile[-1]<240):
        h=height()
        if not profile or profile[-1]!=h:profile.append(h)
        time.sleep(.012)
    assert any(36<h<235 for h in profile) and profile[-1]>=240,("missing real morph",profile)
    time.sleep(.30)
    assert wait(content)
    if not cycle:
        print("VETRA_CAPTURE focus",flush=True);time.sleep(1.3)
        print("VETRA_FOCUS_CONTENT_OK",wait(content),profile,flush=True)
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
