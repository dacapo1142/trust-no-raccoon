#!/usr/bin/env python3
"""Read the captures of talk.py: TRNG C's frequency and jitter, TRNG B's bits (system Python with numpy).

    python3 analyse.py data/*.txt

TRNG C: the capture gives every edge to one system clock. Jitter is read from the second difference of the
rising edges N periods apart, S(N) = var(t[i+2N] - 2 t[i+N] + t[i]), which a constant frequency and a slow
drift do not enter: for independent jitter per period of standard deviation s, S(N) = 2 N s^2, plus what the
clock's rounding adds at every N alike (6 q^2 / 12 with q one clock, if the roundings are independent).
TRNG B: entropy per bit as the cross-entropy of a table of what followed the last k bits, learned on one half
of the capture and tested on the other; it can only come out too high, never too low, for that context length
apart from chance. An ideal loop of gain 1.82 gives log2(1.82) = 0.864.
"""
import re, sys
import numpy as np

def edges(name):
    t = open(name).read().split("\n"); clk = int(re.search(r"clk (\d+)", t[0]).group(1)); first = int(re.search(r"first (\d)", t[0]).group(1))
    d = [int(x) for l in t[1:] if re.fullmatch(r"[\d ]+", l) for x in l.split()]
    e = np.cumsum(d); lev = np.array([(first + 1 + i) % 2 for i in range(len(e))])
    assert len(e) == int(re.search(r"edges (\d+)", "\n".join(t)).group(1))
    return clk, e[lev == 1], e[lev == 0]

def trng_c(names, title):
    if not names: return
    f, duty, S = [], [], {n: [] for n in (1, 2, 4, 8, 16, 32, 64, 128)}
    for name in names:
        clk, r, l = edges(name)
        p = np.diff(r); f.append(clk / p.mean())
        a = l[l > r[0]][:len(r) - 1]; duty.append(((a - r[:len(a)]) / p[:len(a)]).mean())
        assert p.min() > 0.5 * np.median(p) and p.max() < 1.5 * np.median(p), (name, "false edges", p.min(), p.max())
        for n in S:
            x = r[2 * n:] - 2 * r[n:-n] + r[:-2 * n]; S[n].append((x.astype(float) ** 2).mean())
    ns = 1e9 / clk
    print("%s: %d captures, %.2f to %.2f kHz (mean %.2f), high %.1f %% of the time" % (title, len(names), min(f) / 1e3, max(f) / 1e3, np.mean(f) / 1e3, 100 * np.mean(duty)))
    N = np.array(list(S)); s = np.array([np.mean(S[n]) for n in S]); e = np.array([np.std(S[n]) / max(1, len(S[n]) - 1) ** .5 for n in S])
    for n, a, b in zip(N, s, e): print("   N %3d  S %8.2f +- %.2f clk^2   -> per period, rounding taken off: %6.2f ns" % (n, a, b, ns * max(0, (a - 0.5) / (2 * n)) ** .5))
    return dict(zip(N, zip(s, e)))

def trng_b(name):
    w = np.array([int(x, 16) for l in open(name).read().split("\n") if re.fullmatch(r"([0-9a-f]{8} ?)+", l) for x in l.split()], dtype=np.uint32)
    q = ((w[:, None] >> (4 * np.arange(8, dtype=np.uint32))) & 15).astype(np.uint8).ravel()
    bits = np.stack([q & 1, q >> 3 & 1], 1).ravel()
    other = np.stack([q >> 1 & 1, q >> 2 & 1], 1).ravel()
    ch = np.flatnonzero(np.diff(bits)); runs = np.diff(ch)
    print("%s: %d bits, ones %.4f (even %.4f, odd %.4f), longest run of equal bits %d" % (name.split("/")[-1], len(bits), bits.mean(), bits[::2].mean(), bits[1::2].mean(), runs.max()))
    b = bits.astype(float) - bits.mean(); v = (b * b).mean()
    print("   correlation at 1..8 bits:", " ".join("%+.3f" % ((b[:-k] * b[k:]).mean() / v) for k in range(1, 9)))
    out = []
    for k in (1, 2, 4, 6, 8, 10, 12):
        c = np.zeros(len(bits) - k, dtype=np.int64)
        for j in range(k): c = c * 2 + bits[j:len(bits) - k + j]
        y = bits[k:]; h = len(c) // 2; H = []
        for tr, te in ((slice(0, h), slice(h, None)), (slice(h, None), slice(0, h))):
            n1 = np.bincount(c[tr], y[tr], 1 << k); n = np.bincount(c[tr], minlength=1 << k); p = (n1 + .5) / (n + 1)
            H.append(-(np.where(y[te] == 1, np.log2(p[c[te]]), np.log2(1 - p[c[te]]))).mean())
        out.append((k, np.mean(H)))
    print("   entropy per bit knowing the last k bits:", "  ".join("k=%d %.4f" % x for x in out), " (ideal 0.864, accepted 0.838 to 0.890)")
    return bits, other

if __name__ == "__main__":
    F = sys.argv[1:]
    a = trng_c([f for f in F if f.endswith("-c.txt")], "TRNG C, B stopped")
    b = trng_c([f for f in F if f.endswith("-d.txt")], "TRNG C, B running")
    if a and b: print("B running / stopped, S(N):", " ".join("N%d %.2f" % (n, b[n][0] / a[n][0]) for n in a))
    B = [trng_b(f) for f in F if f.endswith("-b.txt")]
