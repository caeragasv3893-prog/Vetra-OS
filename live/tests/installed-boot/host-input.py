"""Keyboard driver for this test's newly-created QEMU fixture. Does not connect to a user's display."""
import os
from pathlib import Path
import select
import re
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
        def write_fixture_text(text):
            # Fixed harmless ASCII input to the synthetic user's desktop. No
            # commands, paths or typed characters are taken from external files.
            assert text in ("vetra notes vetraseatwitness","notaguardadadepois")
            for c in text:key("spc" if c==" " else c)
        # Every form action has a fresh guest-side visible + keyboard focus
        # attestation. Do not guess when a password field is ready.
        actions=[("GREETER_READY",lambda:type_("betatester")),
                 ("LOGIN_WRONG_READY",lambda:type_("incorrectpass")),
                 ("LOGIN_REJECTED",lambda:key("spc")),("LOGIN_SECRET_READY",lambda:type_(password)),
                 ("LOGIN_OK",lambda:key("meta_l-t")),
                 ("APP_TERMINAL_READY",lambda:(write_fixture_text("vetra notes vetraseatwitness"),key("ret"))),
                 ("APP_NOTE_READY",lambda:(write_fixture_text("notaguardadadepois"),key("meta_l-l"))),
                 ("LOCK_USER_READY",lambda:type_("betatester")),
                 ("LOCK_WRONG_READY",lambda:type_("incorrectpass")),
                 ("LOCK_REJECTED",lambda:key("spc")),("LOCK_SECRET_READY",lambda:type_(password)),
                 ("APP_RESTORED_READY",lambda:key("ctrl-s"))]
        done=set();end=time.monotonic()+600
        while time.monotonic()<end:
            content=log.read_text(errors="replace") if log.exists() else ""
            if "VETRA_CI_APP_DRAFT_PRESERVED" in content:return
            if "VETRA_INSTALLED_BOOT_FAILED" in content:raise RuntimeError("guest check failed")
            targets=re.findall(r"VETRA_CI_CLICK_FIELD ([0-9]{1,5}) ([0-9]{1,5})",content)
            if targets and len(targets) not in done:
                x,y=map(int,targets[-1])
                assert 0<=x<=32767 and 0<=y<=32767
                for event in (f"mouse_move {x} {y}","mouse_button 1","mouse_button 0"):
                    q.sendall((event+"\n").encode());prompt();time.sleep(.12)
                done.add(len(targets))
            for name,act in actions:
                if name not in done and "VETRA_CI_"+name in content:
                    act();done.add(name)
            time.sleep(.25)
        raise RuntimeError("guest did not attest login and lock roundtrip")

if __name__=="__main__":main()
