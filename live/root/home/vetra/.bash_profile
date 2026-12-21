if [ ! -e /etc/vetra/installed ] && [ "$(tty)" = /dev/tty1 ] && [ -z "${DISPLAY:-}" ]; then
    export LANG=pt_PT.UTF-8
    export XDG_CURRENT_DESKTOP=Vetra
    export QT_QPA_PLATFORM=xcb
    export QT_AUTO_SCREEN_SCALE_FACTOR=0
    export XDG_RUNTIME_DIR="${XDG_RUNTIME_DIR:-/run/user/$(id -u)}"
    exec startx /usr/local/bin/vetra-session -- :0 vt1 -keeptty -nolisten tcp
fi
