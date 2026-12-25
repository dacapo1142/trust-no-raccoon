#!/usr/bin/env python3
"""Broken sources on the board (test build in RAM, see test_board.py): no words may appear.  python3 test_faults.py 1|2|w
   1  TRNG A without its high voltage, TRNG C stops for the last 3 of its 51 s     2  TRNG B reads its own switches, TRNG C reads a pin that stands still
   w  the program hangs with the high voltage on: the watchdog has to reset the chip, which then answers to picotool"""
import glob, os, select, subprocess, sys, termios, time, tty
bad = 0
def check(what, good, note=""):
    global bad; bad += not good; print("%-4s %s %s" % ("ok" if good else "BAD", what, note), flush=True)
end = time.time() + 8
while not glob.glob("/dev/cu.usbmodem*") and time.time() < end: time.sleep(.2)
fd = os.open(glob.glob("/dev/cu.usbmodem*")[0], os.O_RDWR | os.O_NOCTTY); tty.setraw(fd)
def ask(c, wait=10):
    os.write(fd, c.encode()); b, end = b"", time.time() + wait
    while not b.rstrip().endswith(b"\nEND"):
        if time.time() > end: raise SystemExit("no answer to %s: %r" % (c, b[-200:]))
        if select.select([fd], [], [], .2)[0]: b += os.read(fd, 65536)
    return b.decode("ascii", "replace").replace("\r", "")
how = sys.argv[1]
if "page 7" in ask("s"): ask("a")                       # the warning after a fresh start
if " h w 0 1 2 " not in ask("?"): raise SystemExit("the board runs an older test build: send u, then load the new one")
if how == "w":
    t = ask("h"); check("high voltage on", "high voltage on" in t and "HV_EN 1" in t); os.write(fd, b"w"); t0 = time.time()
    while glob.glob("/dev/cu.usbmodem*") and time.time() - t0 < 5: time.sleep(.01)
    sec = time.time() - t0; os.close(fd); check("the watchdog ended it", sec < 1.5, "USB gone after %.2f s" % sec)
    for _ in range(20):
        r = subprocess.run(["picotool", "info"], capture_output=True, text=True)
        if r.returncode == 0: break
        time.sleep(.3)
    check("the board is back in the boot loader (all pins at rest)", r.returncode == 0)
else:
    ask(how); t = ask("a", 100); print(t); want = {"1": "states 2 2 3 3", "2": "states 2 3 3 2"}[how]
    check("refused, and only the broken sources are marked", want in t and "page 4" in t and "HV_EN 0" in t)
    t = ask("0"); t = ask("b"); check("button B: back to the start page", "page 0" in t)
os._exit(bad > 0)
