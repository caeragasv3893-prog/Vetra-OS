"""Constrain the compositor lifetime to the desktop that launched it (Linux)."""
import ctypes
import os
import signal
import sys

def main(expected,argv):
    if not argv or not os.path.isabs(argv[0]) or os.path.basename(argv[0])!="picom":return 2
    if expected<=1 or os.getppid()!=expected:return 1
    # In a short-lived single-threaded helper, never preexec_fn in the Qt process.
    libc=ctypes.CDLL(None,use_errno=True)
    if libc.prctl(1,signal.SIGTERM,0,0,0)!=0 or os.getppid()!=expected:return 1
    os.execv(argv[0],argv)

if __name__=="__main__":
    try:raise SystemExit(main(int(sys.argv[1]),sys.argv[2:]))
    except (OSError,ValueError,IndexError):raise SystemExit(2)
