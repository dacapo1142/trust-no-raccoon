#!/usr/bin/env python3
"""Listen to the two buttons (command k of main.c): listen.py <seconds> [presses in all].
Without the second number it stops when both were pressed three times."""
import glob, os, re, select, sys, time, tty
p = glob.glob("/dev/cu.usbmodem*")
if not p: raise SystemExit("no serial port: is the test program running?")
fd = os.open(p[0], os.O_RDWR | os.O_NOCTTY); tty.setraw(fd)
t0, last, down, n, log, buf, idle = time.time(), {"A": "up", "B": "up"}, {}, {"A": 0, "B": 0}, [], b"", True
done = None
while time.time() - t0 < float(sys.argv[1]) and not (done and time.time() - done > 4):
    if idle: os.write(fd, b"k"); idle = False
    if select.select([fd], [], [], 0.1)[0]: buf += os.read(fd, 4096)
    while b"\n" in buf:
        l, buf = buf.split(b"\n", 1); l = l.decode("ascii", "replace").strip()
        if l == "END": idle = True
        m = re.match(r"t (\d+) ms A (\w+) B (\w+)", l)
        if not m: continue
        now = {"A": m.group(2), "B": m.group(3)}; at = time.time() - t0
        for k in "AB":
            if now[k] != last[k]:
                if now[k] == "DOWN": down[k] = at; n[k] += 1; log.append("%7.2f s  %s down%s" % (at, k, "  (the other is down too)" if now["AB".replace(k, "")] == "DOWN" else ""))
                else: log.append("%7.2f s  %s up, held %.2f s" % (at, k, at - down.get(k, at)))
        last = now
    if not done and (sum(n.values()) >= int(sys.argv[2]) if len(sys.argv) > 2 else min(n.values()) >= 3): done = time.time()
os.close(fd)
print("\n".join(log) or "nothing was pressed"); print("presses:", n, "at the end:", last, "listened %.0f s" % (time.time() - t0))
