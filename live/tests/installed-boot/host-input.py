"""Keyboard driver for this test's newly-created QEMU fixture. Does not connect to a user's display."""
import os
from pathlib import Path
import select
import socket
import stat
import sys
import time

def main():
    directory=Path(sys.argv[1]).resolve();tag=sys.argv[2]
    assert tag in ("bios","uefi") and directory.parent==Path(os.environ.get("TMPDIR","/tmp")).resolve()
    assert directory.stat().st_uid==os.getuid() and directory.stat().st_mode & 0o077==0
    assert (directory/"VETRA_CREATED_CI_GUEST").is_file()
    log=directory/("serial-"+tag)
    password=(directory/"test-secret").read_text().strip()
    assert len(password)==24 and password.isascii() and password.isalnum()
    with socket.socket(socket.AF_UNIX) as q:
        q.settimeout(4)
        for _ in range(100):
            try:q.connect(str(directory/"keyboard.sock"));break
            except (FileNotFoundError,ConnectionRefusedError):time.sleep(.1)
        else:raise RuntimeError("fixture QEMU monitor unavailable")
        def prompt():
            data=b""
            while b"(qemu)" not in data:
                b=q.recv(2048)
                if not b:raise RuntimeError("guest monitor closed")
                data=(data+b)[-8192:]
        prompt()
        def key(k):
            # Key codes are constant or single alphanumeric generated test characters.
            q.sendall(("sendkey "+k+" 40\n").encode());prompt();time.sleep(.065)
        def type_(s):
            for c in s:key(c)
            key("ret")
        def retry():
            # QPushButton accepts Space when focused, in either a Qt main window or dialog.
            key("spc");time.sleep(1.0);type_(password)
        actions=[("GREETER_READY",lambda:(time.sleep(.7),type_("betatester"),time.sleep(1),type_("incorrectpass"))),
                 ("LOGIN_REJECTED",retry),("LOGIN_OK",lambda:(time.sleep(1.5),key("meta_l-l"))),
                 ("LOCK_READY",lambda:(time.sleep(.8),type_("betatester"))),
                 ("LOCK_NEEDS_WRONG",lambda:type_("incorrectpass")),
                 ("LOCK_REJECTED",retry)]
        done=set();end=time.monotonic()+240
        while time.monotonic()<end:
            content=log.read_text(errors="replace") if log.exists() else ""
            if "VETRA_CI_SAME_SESSION_UNLOCKED" in content:return
            if "VETRA_INSTALLED_BOOT_FAILED" in content:raise RuntimeError("guest check failed")
            for name,act in actions:
                if name not in done and "VETRA_CI_"+name in content:
                    act();done.add(name)
            time.sleep(.25)
        raise RuntimeError("guest did not attest login and lock roundtrip")

if __name__=="__main__":main()
