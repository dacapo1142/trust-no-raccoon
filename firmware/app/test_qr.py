#!/usr/bin/env python3
"""The QR page, drawn by the firmware's own code on this computer and read back by ZBar, a decoder that knows nothing of
it (zbarimg: brew install zbar, or apt install zbar-tools)."""
import ctypes as C, hashlib, os, subprocess, sys, tempfile
import numpy as np
from PIL import Image
HERE = os.path.dirname(os.path.abspath(__file__)); TMP = tempfile.mkdtemp(); lib = os.path.join(TMP, "ui.so"); bad = 0
subprocess.run(["clang", "-shared", "-fPIC", "-O1", "-Wall", "-Wextra", "-fsanitize=undefined", "-fsanitize-trap=undefined", "-DHOST_TEST", "-o", lib, HERE + "/core.c", HERE + "/qr.c", HERE + "/ui.c", "-lm"], check=True)
L = C.CDLL(lib); FB = (C.c_uint8 * 12000).in_dll(L, "fb"); words = open(HERE + "/english.txt").read().split(); rng = np.random.default_rng(7)
def check(what, good, note=""):
    global bad; bad += not good; print("%-4s %s %s" % ("ok" if good else "BAD", what, note), flush=True)
def index(seed): b = C.create_string_buffer(seed, 32); ix = (C.c_uint16 * 24)(); L.bip39(b, ix); return ix
def modules(ix): r = (C.c_uint32 * 29)(); L.seed_qr(ix, r); return np.array([[r[y] >> x & 1 for x in range(29)] for y in range(29)], bool)
def page(ix): L.ui_qr(ix); return np.unpackbits(np.frombuffer(bytes(FB), np.uint8).reshape(240, 50), axis=1) * 255
def read(pictures):
    """what zbarimg finds in each picture"""
    n = []
    for i, p in enumerate(pictures): n.append(os.path.join(TMP, "%05d.png" % i)); Image.fromarray(p.astype(np.uint8)).save(n[-1])
    out = [subprocess.run(["zbarimg", "-q", "--raw", "-Sdisable", "-Sqrcode.enable", f], capture_output=True, text=True).stdout.strip() for f in n]
    for f in n: os.remove(f)
    return out
def digits(ix): return "".join("%04d" % i for i in ix)
# the first test vector of the SeedQR specification
ws = "attack pizza motion avocado network gather crop fresh patrol unusual wild holiday candy pony ranch winter theme error hybrid van cereal salon goddess expire".split()
want = "011513251154012711900771041507421289190620080870026613431420201617920614089619290300152408010643"
check("published SeedQR example, from the picture of the page", read([page((C.c_uint16 * 24)(*map(words.index, ws)))]) == [want])
ixs = [index(bytes([v]) * 32) for v in (0, 0x7f, 0x80, 0xff)] + [(C.c_uint16 * 24)(*[v] * 24) for v in (0, 999, 1111, 2047)] + [index(rng.bytes(32)) for _ in range(300)]
got = read([page(ix) for ix in ixs]); check("%d pages read back: the digits, and with them the words" % len(ixs), all(g == digits(ix) and [words[int(g[4 * i:4 * i + 4])] for i in range(24)] == [words[j] for j in ix] for g, ix in zip(got, ixs)), "%d right" % sum(g == digits(ix) for g, ix in zip(got, ixs)))
# damage: up to 11 of the 70 bytes wrong; level M repairs 13; only right check bytes make that possible
free = [(y, x) for y in range(9, 21) for x in range(9, 29) if not 20 <= x <= 24]; pics, dirt = [], ixs[8:108]
for ix in dirt:
    m = modules(ix)
    for k in rng.choice(len(free), 11, replace=False): m[free[k]] ^= True
    pics.append(255 * ~np.kron(np.pad(m, 4), np.ones((6, 6), bool)))
got = read(pics); check("100 codes with 11 wrong modules each are repaired", all(g == digits(ix) for g, ix in zip(got, dirt)), "%d right" % sum(g == digits(ix) for g, ix in zip(got, dirt)))
L.ui_qr(ixs[9]); p = np.unpackbits(np.frombuffer(bytes(FB), np.uint8).reshape(240, 50), axis=1); check("four white modules around it", p[9:33, 9:231].all() and p[207:231, 9:231].all() and p[9:231, 9:33].all() and p[9:231, 207:231].all())
print("%d things wrong" % bad); sys.exit(bad > 0)
