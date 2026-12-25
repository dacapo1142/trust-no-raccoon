#!/usr/bin/env python3
"""core.c, built on this computer, against Python's hashlib, a second BIP39 and the recordings in ../bringup/data.
The health tests have to accept every recording of the first board and to refuse each kind of broken source."""
import ctypes as C, glob, hashlib, os, subprocess, sys, tempfile
import numpy as np
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, os.path.join(HERE, "../bringup")); sys.dont_write_bytecode = True
import analyse, analyse_a
DATA = os.path.join(HERE, "../bringup/data")
lib = os.path.join(tempfile.mkdtemp(), "core.dylib")
subprocess.run(["clang", "-shared", "-fPIC", "-O2", "-Wall", "-Wextra", "-Wno-unused-parameter", "-fsanitize=undefined", "-fsanitize-trap=undefined", "-DHOST_TEST", "-o", lib, os.path.join(HERE, "core.c"), "-lm"], check=True)
L = C.CDLL(lib); u, f, b = C.c_uint, C.c_float, C.c_bool
class A(C.Structure): _fields_ = [("mean_v", f), ("sd_mv", f), ("off_mv", f), ("clipped", f), ("fresh", f), ("fresh_lo", f), ("run", u), ("common", u), ("ok", b)]
class B(C.Structure): _fields_ = [("ones", f), ("entropy", f), ("run", u), ("ok", b)]
class HC(C.Structure): _fields_ = [("khz", f), ("jitter_ns", f), ("lo", u), ("hi", u), ("ok", b)]
class CS(C.Structure): _fields_ = [("out", C.c_void_p), ("n", u), ("max", u), ("sum", C.c_uint64), ("sq", C.c_uint64), ("n_sum", u), ("n_sq", u), ("sampled", C.c_uint64), ("segments", u),
    ("last_word", C.c_uint32), ("last_t", C.c_uint32), ("last_d", C.c_uint32), ("lo", C.c_uint32), ("hi", C.c_uint32), ("base", C.c_uint32), ("rises", u), ("have_t", b), ("have_d", b), ("first", b)]
L.bip39_word.restype = L.self_test.restype = C.c_char_p
rng = np.random.default_rng(1); bad = 0
def check(what, good, note=""):
    global bad; bad += not good; print("%-4s %s %s" % ("ok" if good else "BAD", what, note))
def ptr(a): return a.ctypes.data_as(C.c_void_p)

check("self test of the firmware", L.self_test() is None)
words = open(os.path.join(HERE, "english.txt")).read().split()
def key(label, raw): return hashlib.sha256(label.encode() + raw).digest()
def mnemonic(seed):
    n = int.from_bytes(seed + hashlib.sha256(seed).digest()[:1], "big"); return [words[n >> 11 * (23 - i) & 2047] for i in range(24)]
good = True
for n in list(range(0, 200)) + [4096, 65536 + 7, 200000]:
    raw = rng.bytes(n); out = C.create_string_buffer(32)
    for s, name in enumerate("MBCA"):
        L.source_key(s, raw, C.c_size_t(n), out); good &= out.raw == key("seed-trng/" + name, raw)
check("SHA-256 of 203 lengths, four labels, same as hashlib", good)
good = True
for i in range(2000):
    k = [rng.bytes(32) for _ in range(4)]; seed = C.create_string_buffer(32); ix = (C.c_uint16 * 24)()
    L.combine(C.create_string_buffer(b"".join(k), 128), seed); L.bip39(seed, ix)
    x = bytes(p ^ q ^ r ^ s for p, q, r, s in zip(*k)); good &= seed.raw == x and [L.bip39_word(j).decode() for j in ix] == mnemonic(x)
check("XOR and BIP39 of 2000 random cases, same as Python", good)

if not glob.glob(DATA + "/*-A.txt"): print("no recordings of a board here: the health tests are left out\n%d things wrong" % bad); sys.exit(bad > 0)
def a(on, off): r = A(); on = np.asarray(on, np.uint16); off = np.asarray(off, np.uint16); L.health_a(ptr(on), len(on), ptr(off), len(off), C.byref(r)); return r
rec = [analyse_a.read(n) for n in sorted(glob.glob(DATA + "/*-A.txt") + glob.glob(DATA + "/*-O.txt"))]
on = [d["x11"] for s, _, _, d in rec if s == "on"]; off = [d["x11"] for s, _, _, d in rec if s == "off"]
for x in on:
    r = a(x, off[0]); check("TRNG A recording accepted", r.ok and abs(r.sd_mv - x.std() * 3300 / 4096) < .01, "sd %.1f mV, off %.2f, run %d, common %d, unexplained %.3f, at worst %.3f" % (r.sd_mv, r.off_mv, r.run, r.common, r.fresh, r.fresh_lo))
x = on[0]; t = np.arange(65536)
for what, y in (("high voltage off", off[0]), ("a tenth of the noise", (x - x.mean()) / 10 + x.mean()), ("other tap, clipping", rec[[s for s, *_ in rec].index("on")][3]["x121"]), ("stuck", np.full(65536, 2000)),
                ("stuck for 30 samples", np.where((t > 5000) & (t < 5030), 2000, x)), ("mid-point off by 0.4 V", np.clip(x + 500, 0, 4095))):
    r = a(y, off[0]); check("TRNG A refused: " + what, not r.ok, "sd %.1f mV, run %d, common %d, mean %.2f V" % (r.sd_mv, r.run, r.common, r.mean_v))
saw = lambda f, amp=682: 2030 + amp * (2 * ((t * f / 500e3) % 1) - 1); tri = lambda f: 2030 + 682 * (2 * np.abs(2 * ((t * f / 500e3) % 1) - 1) - 1)
for what, y in [("sine %.1f kHz" % (h / 1e3), 2030 + 682 * np.sin(2 * np.pi * h / 500e3 * t)) for h in (2500, 97300, 211000)] + [("triangle 11 kHz", tri(11e3)), ("triangle 87 kHz", tri(87e3)), ("sawtooth 3 kHz", saw(3e3)), ("sawtooth 41.3 kHz", saw(41.3e3)), ("counter", t % 4096),
               ("two sines", 2030 + 480 * np.sin(.7 * t) + 480 * np.sin(1.9 * t)), ("sine for the last eighth", np.where(t > 57344, 2030 + 682 * np.sin(1.2 * t), x))]:
    r = a(np.clip(np.round(y), 0, 4095), off[0]); check("TRNG A refused: " + what, not r.ok, "sd %.0f mV, unexplained %.3f, at worst %.3f" % (r.sd_mv, r.fresh, r.fresh_lo))
r = a(x, x); check("TRNG A refused: as much noise with the high voltage off", not r.ok)

def bb(w): r = B(); w = np.asarray(w, np.uint32); L.health_b(ptr(w), len(w), C.byref(r)); return r
def pack(bits): q = (bits[0::2] | bits[1::2] << 3).astype(np.uint32).reshape(-1, 8); return (q << (4 * np.arange(8, dtype=np.uint32))).sum(1).astype(np.uint32)
import re
B_rec = [np.array([int(x, 16) for l in open(n).read().split("\n") if re.fullmatch(r"([0-9a-f]{8} ?)+", l) for x in l.split()], np.uint32) for n in sorted(glob.glob(DATA + "/*-b.txt"))]
for w in B_rec: r = bb(w); check("TRNG B recording accepted", r.ok, "%.4f bit, ones %.3f, run %d" % (r.entropy, r.ones, r.run))
nb = 262144; rnd = rng.integers(0, 2, nb)
st = bb(pack(rnd)); check("TRNG B refused: coin tosses (not this circuit)", not st.ok, "%.4f" % st.entropy)
for what, y in (("stuck at 0", np.zeros(nb, int)), ("stuck at 1", np.ones(nb, int)), ("alternating", np.arange(nb) % 2), ("one side dead", np.where(np.arange(nb) % 2, rnd, 0)), ("ones 60 %", (rng.random(nb) < .6).astype(int))):
    r = bb(pack(y)); check("TRNG B refused: " + what, not r.ok, "%.4f bit, ones %.3f, run %d" % (r.entropy, r.ones, r.run))
w = B_rec[0].copy(); w[1000:1006] = 0; r = bb(w); check("TRNG B refused: stuck for 48 bits", not r.ok, "%.4f bit, run %d" % (r.entropy, r.run))

def feed(segments, maxn=200000, chunk=1000, sampled=None):
    s = CS(); out = np.zeros(maxn, np.uint16); L.c_init(C.byref(s), ptr(out), maxn)
    for lev in segments:
        w = np.packbits(lev, bitorder="little").view(np.uint32).copy(); L.c_segment(C.byref(s))
        for i in range(0, len(w), chunk): p = w[i:i + chunk].copy(); L.c_feed(C.byref(s), ptr(p), len(p))
    r = HC(); L.health_c(C.byref(s), u(150000000), C.byref(r)); return r, out[:s.n].astype(int)
def levels(e, first, n): d = np.zeros(n, np.uint8); d[e] = 1; return ((np.cumsum(d) + first) % 2).astype(np.uint8)
segs, expect = [], []
for n in sorted(glob.glob(DATA + "/*-c.txt")) + sorted(glob.glob(DATA + "/*-d.txt")):
    clk, r, l = analyse.edges(n); e = np.sort(np.concatenate([r, l])).astype(int); lev = levels(e, 0 if e[0] == r[0] else 1, 72 * 1024 * 32)
    segs.append(lev); expect.append(np.diff(r[::32]).astype(int) % 65536)
r, out = feed(segs); check("TRNG C: 12 recordings, the groups of 32 periods the same as numpy's", np.array_equal(out, np.concatenate(expect)), "%d groups" % len(out))
check("TRNG C recordings accepted", r.ok, "%.2f kHz, %.2f ns a period" % (r.khz, r.jitter_ns))
def osc(jit, f0=41800, sec=1.0, period=None):
    return edges_to(np.cumsum(150e6 / f0 + rng.normal(0, jit * .15, int(f0 * sec))), sec)
def edges_to(t, sec):
    r = np.round(t).astype(int); l = np.round(t + 1500).astype(int); n = int(sec * 150e6) // 32 * 32
    d = np.zeros(n, np.int8); d[r[r < n]] = 1; d[l[l < n]] = -1; return np.cumsum(d).astype(np.uint8)
for j in (2.0, 1.2, 1.0, 0.8): r, _ = feed([osc(j, sec=4.0)]); check("TRNG C simulated with %.1f ns: accepted, not overstated" % j, r.ok and r.jitter_ns < 1.03 * j, "%.3f ns" % r.jitter_ns)
for what, s in (*[("no jitter, %.1f Hz" % h, [osc(0, h)]) for h in (41800, 41766.7, 41753.1, 41899.44, 40000)], *[("%.2f ns" % j, [osc(j, sec=4.0)]) for j in (.03, .1, .3, .5)], ("too slow", [osc(1, 30000)]), ("too fast", [osc(1, 70000)]), ("standing still", [np.zeros(4700000 // 32 * 32, np.uint8)])):
    r, _ = feed(s); check("TRNG C refused: " + what, not r.ok, "%.2f kHz, %.3f ns" % (r.khz, r.jitter_ns))
dead = np.zeros(8000000, np.uint8)
for what, s in (("alive in 1 of 8 segments", [osc(1.2, sec=.4)] + 7 * [dead]), ("one of 16 segments half dead", 15 * [osc(1.2, sec=.4)] + [np.r_[osc(1.2, sec=.2), np.ones(30000000, np.uint8)]]), ("alive for the first 0.1 s", [np.r_[osc(1.2, sec=.1), np.zeros(40000000, np.uint8)]])):
    r, o = feed(s); check("TRNG C refused: " + what, not r.ok, "%.2f kHz, %.2f ns, %d groups" % (r.khz, r.jitter_ns, len(o)))
def hum(ppm, h, sec=3.0): n = int(41800 * sec); q = 150e6 / 41800 * (1 + ppm * 1e-6 * np.sin(2 * np.pi * h * np.arange(n) / 41800)); return edges_to(np.cumsum(q), sec)
for ppm, h in ((3.1, 60), (3.3, 60), (5, 100), (10, 100), (10, 120)): r, _ = feed([hum(ppm, h)]); check("TRNG C refused: no jitter but %g ppm of %d Hz" % (ppm, h), not r.ok, "%.2f ns" % r.jitter_ns)
s = osc(1); s[30000 * 32 + 5] ^= 1; r, _ = feed([s]); check("TRNG C refused: one false edge", not r.ok, "groups %d to %d clocks" % (r.lo, r.hi))
print("%d things wrong" % bad); sys.exit(bad > 0)
