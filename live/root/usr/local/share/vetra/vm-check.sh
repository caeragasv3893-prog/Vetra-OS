#!/bin/bash
set -eu
for n in {1..120}; do
    if test -f "$XDG_RUNTIME_DIR/vetra-ready"; then break; fi
    sleep .25
done
test -f "$XDG_RUNTIME_DIR/vetra-ready"
wmctrl -m | grep 'Name: Vetra'
test ! -d "$HOME/Documents"
test -d "$HOME/Documentos"
echo VETRA_DESKTOP_READY
for n in {1..150}; do
    if wmctrl -l | grep -q Ficheiros; then
        echo VETRA_FILES_READY
        break
    fi
    sleep .25
done
