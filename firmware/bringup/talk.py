#!/usr/bin/env python3
"""Send one-letter commands to the stage 1 test program and keep the answers (system Python, no packages).

    picotool load -x build/bringup.elf          loads it into RAM and starts it; the flash is not touched
    python3 talk.py i c b ...                   each answer goes to data/<time>-<letter>.txt and, if short, to the screen
"""
import glob, os, select, sys, termios, time, tty

HERE = os.path.dirname(os.path.abspath(__file__))
os.makedirs(os.path.join(HERE, "data"), exist_ok=True)

def port(wait=8):
    end = time.time() + wait
    while time.time() < end:
        p = glob.glob("/dev/cu.usbmodem*")
        if p: return p[0]
        time.sleep(0.2)
    raise SystemExit("no serial port: is the test program running?")

def ask(fd, letter, wait):
    while select.select([fd], [], [], 0.05)[0]: os.read(fd, 65536)
    os.write(fd, letter.encode())
    buf, end = b"", time.time() + wait
    while time.time() < end and not buf.rstrip().endswith(b"\nEND"):
        if select.select([fd], [], [], 0.2)[0]: buf += os.read(fd, 65536)
    text = buf.decode("ascii", "replace").replace("\r", "")
    return text, text.rstrip().endswith("END")

fd = os.open(port(), os.O_RDWR | os.O_NOCTTY)
tty.setraw(fd)
for n, letter in enumerate(sys.argv[1:]):
    text, whole = ask(fd, letter, {"k": 25, "b": 20}.get(letter, 10))
    name = os.path.join(HERE, "data", "%s-%02d-%s.txt" % (time.strftime("%Y%m%d-%H%M%S"), n, letter))
    open(name, "w").write(text)
    print("== %s: %d characters, %s -> %s" % (letter, len(text), "whole" if whole else "CUT OFF", os.path.basename(name)))
    if len(text) < 2500: print(text)
    elif text: print(text.split("\n")[0])
os.close(fd)
