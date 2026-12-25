#!/usr/bin/env python3
"""Runs commands of capture.c on the board and appends the raw data to files.

    python3 record.py FOLDER "NAME COMMAND" ["NAME COMMAND x TIMES" ...]     e.g. "b-seq B 65536" "a-restart a 50 x 20"
    python3 record.py --load                                                 puts capture.elf into the RAM, never the flash

FOLDER/NAME.bin gets the data, FOLDER/log.txt what else the board says. For C a file NAME.len lists each segment's bytes."""
import glob, os, select, subprocess, sys, termios, time, tty
HERE = os.path.dirname(os.path.abspath(__file__)); PORT = "/dev/cu.usbmodem*"
def until(what, sec):
    end = time.time() + sec
    while time.time() < end:
        if what(): return True
        time.sleep(.1)
    return False
def open_port():
    if not until(lambda: glob.glob(PORT), 8): sys.exit("no serial port: is capture.elf running? (--load)")
    fd = os.open(glob.glob(PORT)[0], os.O_RDWR | os.O_NOCTTY); tty.setraw(fd); return fd
def load():
    if glob.glob(PORT):
        fd = open_port(); os.write(fd, b"\nu\n"); until(lambda: not glob.glob(PORT), 10); os.close(fd)
    if not until(lambda: subprocess.run(["picotool", "info"], capture_output=True).returncode == 0, 10): sys.exit("no board in the boot loader")
    subprocess.run(["picotool", "load", "-x", HERE + "/build/capture.elf"], check=True, stdout=subprocess.DEVNULL)
    if not until(lambda: glob.glob(PORT), 10): sys.exit("it did not start")
    time.sleep(.5); print("capture.elf runs, from RAM")
def run(fd, command, data, lens):
    """sends one command; writes binary blocks to data; returns the text of the answer"""
    buf, text = bytearray(), []
    os.write(fd, command.encode() + b"\n")
    def more():
        if not select.select([fd], [], [], 60)[0]: sys.exit("no answer to %s; so far %r" % (command, text[-3:]))
        got = os.read(fd, 1 << 16)
        if not got: sys.exit("the board is gone")
        buf.extend(got)
    while True:
        while b"\n" not in buf: more()
        i = buf.index(b"\n"); l = bytes(buf[:i]).strip().decode("ascii", "replace"); del buf[:i + 1]
        if l.startswith("RAW "):
            n = int(l.split()[2])
            while len(buf) < n: more()
            data.write(buf[:n]); lens.append(n); del buf[:n]
        elif l == "END": return text
        elif l: text.append(l)
def main():
    if sys.argv[1] == "--load": return load()
    out = sys.argv[1]; os.makedirs(out, exist_ok=True); fd = open_port(); log = open(out + "/log.txt", "a")
    while select.select([fd], [], [], .1)[0]: os.read(fd, 1 << 16)
    def say(*a): s = time.strftime("%Y-%m-%d %H:%M:%S ") + " ".join(map(str, a)); print(s, flush=True); log.write(s + "\n"); log.flush()
    for job in sys.argv[2:]:
        name, command = job.split(" ", 1); command, _, times = command.partition(" x ")
        t0 = time.time(); lens = []
        say("I", *run(fd, "I", None, []))
        with open("%s/%s.bin" % (out, name), "ab") as f:
            for i in range(int(times or 1)):
                t = run(fd, command, f, lens); f.flush()
                if not t[-1].startswith("ok") or "HV_EN 0" not in t[-1]: say(name, command, "FAILED", t); sys.exit(1)
        if command[0] == "C": open("%s/%s.len" % (out, name), "a").write("".join("%d\n" % n for n in lens))
        say(name, command, "x", times or 1, *t, "%d bytes, %.1f s" % (sum(lens), time.time() - t0))
    say("I", *run(fd, "I", None, []))
main()
