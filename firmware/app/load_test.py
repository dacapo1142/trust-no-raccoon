#!/usr/bin/env python3
"""Puts the test build into the board's RAM and starts it. A test build that is running is sent back to the boot loader
first; the port has to stay open until it is gone, because the board reads its input only while somebody listens."""
import glob, os, subprocess, sys, termios, time, tty
HERE = os.path.dirname(os.path.abspath(__file__)); PORT = "/dev/cu.usbmodem*"
def until(what, sec):
    end = time.time() + sec
    while time.time() < end:
        if what(): return True
        time.sleep(.1)
    return False
p = glob.glob(PORT)
if p:
    fd = os.open(p[0], os.O_RDWR | os.O_NOCTTY | os.O_NONBLOCK); tty.setraw(fd); os.write(fd, b"u")
    if not until(lambda: not glob.glob(PORT), 10): sys.exit("the board does not leave its program")
    os.close(fd)
if not until(lambda: subprocess.run(["picotool", "info"], capture_output=True).returncode == 0, 10): sys.exit("no board in the boot loader")
subprocess.run(["picotool", "load", "-x", HERE + "/build/seed_trng_test.elf"], check=True, stdout=subprocess.DEVNULL)
if not until(lambda: glob.glob(PORT), 10): sys.exit("the test build did not start")
time.sleep(.5); print("test build running")
