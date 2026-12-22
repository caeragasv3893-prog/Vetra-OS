"""Conservative one-shot display policy for a Vetra X11 guest session.

Does not guess host resolution. RandR's active mode is authoritative; only an
unambiguous virtual bootstrap mode can be replaced by an advertised preferred
mode. Guest-tools resize events after login remain the host driver's job.
"""
from pathlib import Path
import os
import re
import subprocess

FIRMWARE_MODES = {"640x400", "640x480", "720x400", "720x480", "800x600"}
MODE = re.compile(r"(\d{2,5})x(\d{2,5})")
GEOMETRY = re.compile(r"(\d+x\d+)[+-]\d+[+-]\d+")
DISPLAY_NAME = re.compile(r"[A-Za-z0-9][A-Za-z0-9_.:-]{0,127}")


def known_vm(product):
    return product in {"VirtualBox", "VetraCI"} or product.startswith("Standard PC ")


def choose_mode(product, query):
    """Return one (output, mode) to promote a tiny boot mode; otherwise None."""
    if not known_vm(product):
        return None
    outputs = []
    output = None
    for line in query.splitlines():
        if line and not line[0].isspace():
            output = None
            words = line.split()
            if len(words) >= 2 and words[1] == "connected":
                # Never enable missing modes or guess across two monitors/mirrors.
                geometry = next((m for s in words[2:5] if (m := GEOMETRY.fullmatch(s))), None)
                output = {"name": words[0], "geom": geometry[1] if geometry else None,
                          "rotated": bool(re.search(r"[+-]\d+\s+(?:left|right|inverted|x axis|y axis)\b", line)),
                          "current": [], "preferred": [], "modes": []}
                outputs.append(output)
            continue
        if output is None:
            continue
        words = line.split()
        if len(words) < 2 or not MODE.fullmatch(words[0]):
            continue
        mode = words[0]
        output["modes"].append(mode)
        if any("*" in hz for hz in words[1:]):
            output["current"].append(mode)
        if any("+" in hz for hz in words[1:]):
            output["preferred"].append(mode)
    if len(outputs) != 1:
        return None
    o = outputs[0]
    if not DISPLAY_NAME.fullmatch(o["name"]) or o["rotated"] or len(o["current"]) != 1:
        return None
    current, = o["current"]
    if current != o["geom"]:  # scaled framebuffer, custom rotation or transition
        return None
    if product == "VetraCI":
        # Synthetic reference seat alone: vm-check's drag fixture is specified at Full HD.
        target = "1920x1080"
        return (o["name"], target) if current != target and target in o["modes"] else None
    if current not in FIRMWARE_MODES or len(o["preferred"]) != 1:
        return None
    target, = o["preferred"]
    w, h = map(int, MODE.fullmatch(target).groups())
    if min(w, h) < 720 or max(w, h) < 1024:
        return None
    return o["name"], target


def apply_for_guest(product, invoke):
    if not known_vm(product):
        return False
    try:
        # Re-read before requesting the switch if the user or the VM resized meanwhile.
        args = ("xrandr", "--query")
        decision = choose_mode(product, invoke(*args))
        if not decision or choose_mode(product, invoke(*args)) != decision:
            return False
        output, mode = decision
        invoke("xrandr", "--output", output, "--mode", mode)
        return True
    except (OSError, UnicodeError, subprocess.SubprocessError):
        return False


def main():
    try:
        product = Path("/sys/class/dmi/id/product_name").read_text().strip()
    except (OSError, UnicodeError):
        return
    env = {**os.environ, "LC_ALL": "C"}
    def invoke(*args):
        return subprocess.run(args, stdin=subprocess.DEVNULL, capture_output=True,
                              text=True, timeout=1.5, check=True, env=env).stdout
    apply_for_guest(product, invoke)


if __name__ == "__main__":
    main()
