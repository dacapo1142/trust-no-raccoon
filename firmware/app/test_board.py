#!/usr/bin/env python3
"""The test build on the board (FW port, RAM only: picotool load -x build/seed_trng_test.elf), checked from here.

    python3 test_board.py FOLDER            one whole run; the raw data go to FOLDER

Recomputes keys, XOR and words from the raw data with hashlib, compares the pages on the display's picture with the ones
drawn here, and looks through the whole RAM for what should be gone after button B. The words of a test run have been
on this computer: never use them."""
import ctypes as C, glob, hashlib, os, select, shutil, subprocess, sys, tempfile, termios, time, tty
import numpy as np
from PIL import Image
HERE = os.path.dirname(os.path.abspath(__file__)); OUT = sys.argv[1]; os.makedirs(OUT, exist_ok=True); bad = 0
def check(what, good, note=""):
    global bad; bad += not good; print("%-4s %s %s" % ("ok" if good else "BAD", what, note), flush=True)
def port(wait=8):
    end = time.time() + wait
    while time.time() < end:
        p = glob.glob("/dev/cu.usbmodem*")
        if p: return os.open(p[0], os.O_RDWR | os.O_NOCTTY)
        time.sleep(.2)
    raise SystemExit("no serial port: is the test build running?")
fd = port(); tty.setraw(fd); buf = b""
def more(end):
    global buf
    if time.time() > end: raise SystemExit("no answer; so far: %r" % buf[-300:])
    if select.select([fd], [], [], .2)[0]: buf += os.read(fd, 1 << 16)
def ask(letter, wait=10):
    """the text of the answer and the binary blocks in it"""
    global buf
    while select.select([fd], [], [], .05)[0]: os.read(fd, 1 << 16)
    buf = b""; os.write(fd, letter.encode()); end = time.time() + wait; text, raw = [], {}
    while True:
        while b"\n" not in buf: more(end)
        l, buf = buf.split(b"\n", 1); l = l.strip().decode("ascii", "replace")
        if l.startswith("RAW "):
            _, n, size = l.split()
            while len(buf) < int(size): more(end)
            raw[n], buf = buf[:int(size)], buf[int(size):]
        elif l == "END": return "\n".join(text), raw
        elif l: text.append(l)
words = open(HERE + "/english.txt").read().split()
def picture(b): return np.unpackbits(np.frombuffer(b, np.uint8).reshape(240, 50), axis=1)

lib = os.path.join(tempfile.mkdtemp(), "ui.dylib"); subprocess.run(["clang", "-shared", "-O1", "-DHOST_TEST", "-o", lib, HERE + "/core.c", HERE + "/qr.c", HERE + "/ui.c"], check=True)
L = C.CDLL(lib); FB = (C.c_uint8 * 12000).in_dll(L, "fb")
t, _ = ask("s")
if "page 7" in t: L.ui_warning(); _, r = ask("f"); check("fresh start: the warning, high voltage off", "lit 1 HV_EN 0" in t and r["fb"] == bytes(FB)); ask("a")
else: print("     no warning: it was turned off, or this is not a fresh start")
t, _ = ask("s"); print(t); check("button A: start page, high voltage off, self test", "page 0 lit 1 HV_EN 0 LCD5V_EN 1 self test passed" in t)
_, r = ask("r", 30); fresh = r["ram"]                  # pieces that are there before, such as parts of the logo, are no trace of the words
t0 = time.time(); t, raw = ask("g", 120); sec = time.time() - t0; print(t)
for n, b in raw.items(): open(os.path.join(OUT, n + ".bin"), "wb").write(b)
open(os.path.join(OUT, "answer.txt"), "w").write(t)
check("all four sources healthy, words shown, high voltage off again", "page 1 lit 1 HV_EN 0" in t and "states 2 2 2 2" in t, "%.0f s, raw bytes %s" % (sec, {n: len(b) for n, b in raw.items()}))
if set(raw) == set("MBCA"):
    key = {n: hashlib.sha256(b"seed-trng/" + n.encode() + raw[n]).digest() for n in "MBCA"}
    seed = bytes(a ^ b ^ c ^ d for a, b, c, d in zip(*key.values())); v = int.from_bytes(seed + hashlib.sha256(seed).digest()[:1], "big"); ix = [v >> 11 * (23 - i) & 2047 for i in range(24)]
    L.ui_words((C.c_uint16 * 24)(*ix)); _, r = ask("f"); check("the page of words shows what Python computed from the raw data", r["fb"] == bytes(FB))
    ask("a"); L.ui_qr((C.c_uint16 * 24)(*ix)); _, r = ask("f"); qr = r["fb"]; check("the QR page as well", qr == bytes(FB)); Image.fromarray(picture(qr) * 255).save(os.path.join(OUT, "qr.png"))
    if shutil.which("zbarimg"): check("read back from the board's own picture by zbarimg", subprocess.run(["zbarimg", "-q", "--raw", "-Sdisable", "-Sqrcode.enable", os.path.join(OUT, "qr.png")], capture_output=True, text=True).stdout.strip() == "".join("%04d" % i for i in ix))
    m = (C.c_uint32 * 29)(); L.seed_qr((C.c_uint16 * 24)(*ix), m); rows = np.array(m, "<u4").tobytes()
    ask("a"); L.ui_proof(C.create_string_buffer(b"".join(key[n] for n in "MBCA"), 128), C.create_string_buffer(seed, 32)); _, r = ask("f"); check("the page of the four keys and the result as well", r["fb"] == bytes(FB))
    ask("a"); _, r = ask("f"); Image.fromarray(picture(r["fb"]) * 255).save(os.path.join(OUT, "values.png")); ask("a"); ask("a")               # round to the QR page again
    swap = lambda b: np.frombuffer(b[:len(b) // 4 * 4], "<u4").byteswap().tobytes()
    def left(ram):
        found = []
        for n, b in dict(key, seed=seed, words=np.array(ix, "<u2").tobytes(), qr_rows=rows, qr_picture=b"".join(qr[50 * y + 8:50 * y + 24] for y in range(90, 150, 6)), rawM=raw["M"][:256], rawB=raw["B"][-256:], rawC=raw["C"][:256], rawA=raw["A"][-256:]).items():
            for how, x in (("", b), (" swapped", swap(b))):
                k = sum(ram.count(x[i:i + 8]) for i in range(0, len(x) - 7, 4) if x[i:i + 8] not in fresh)
                if k: found.append("%s%s x%d" % (n, how, k))
        k = sum(ram.count(b"%2d %s" % (n + 1, words[i].encode())) for n, i in enumerate(ix))
        return found + ["text x%d" % k] * (k > 0)
    _, r = ask("r", 30); before = left(r["ram"]); check("the search finds the secrets while they are on the display", any(x.startswith("seed") for x in before) and any(x.startswith("words") for x in before) and any(x.startswith("qr_picture") for x in before), str(before))
    t, _ = ask("b"); check("button B held: start page", "page 0 lit 1" in t); _, r = ask("r", 30); after = left(r["ram"]); check("nothing of them is left in the RAM (%d bytes)" % len(r["ram"]), not after, str(after))
    _, r = ask("f"); L.ui_start(C.c_bool(False)); check("the display shows the start page", r["fb"] == bytes(FB))
print("%d things wrong" % bad); sys.exit(bad > 0)
