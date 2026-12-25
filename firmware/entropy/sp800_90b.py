#!/usr/bin/env python3
"""The non-IID min-entropy estimators of NIST SP 800-90B (January 2018), section 6.3, and the restart test of 3.1.4.

    python3 sp800_90b.py            checks them against the standard's own worked examples and simulated sources

Written from the text of the standard; NIST's program was not used. est.c does the counting. All of them see only the
numbers: they give a ceiling for the entropy, and cannot tell noise from a rule they do not know."""
import ctypes as C, math, os, subprocess, tempfile
import numpy as np
HERE = os.path.dirname(os.path.abspath(__file__)); Z = 2.5758293035489008; _lib = None
def lib():
    global _lib
    if _lib is None:
        p = os.path.join(tempfile.mkdtemp(), "est.dylib"); subprocess.run(["clang", "-O2", "-shared", "-Wall", "-o", p, HERE + "/est.c"], check=True); _lib = C.CDLL(p); _lib.tuples.restype = C.c_long
    return _lib
def ptr(s): return s.ctypes.data_as(C.c_void_p)
def upper(p, n, z=Z): return min(1, p + z * math.sqrt(p * (1 - p) / (n - 1)))
def bisect(f, lo, hi):
    """x with f(x) = 0 for a falling or rising f, None if the ends have the same sign"""
    a = f(lo)
    if a * f(hi) > 0: return None
    for _ in range(80):
        m = (lo + hi) / 2
        if f(m) * a > 0: lo = m
        else: hi = m
    return (lo + hi) / 2

def mcv(s, z=Z): return -math.log2(upper(np.bincount(s).max() / len(s), len(s), z))                               # 6.3.1
def collision(s, z=Z):                                                                                            # 6.3.2
    s = s.tolist(); t = []; i = 0; n = len(s)
    while i + 1 < n:
        if s[i] == s[i + 1]: t.append(2); i += 2
        elif i + 2 < n: t.append(3); i += 3
        else: break
    t = np.array(t); x = t.mean() - z * t.std(ddof=1) / math.sqrt(len(t))
    def f(p):
        q = 1 - p; F = q + 2 * q * q + 2 * q ** 3; d = .5 * (1 / p - 1 / q)
        return p / q ** 2 * (1 + d) * F - p / q * d - x
    p = bisect(f, .5, 1 - 1e-9); return 1.0 if p is None else -math.log2(p)
def markov(s):                                                                                                    # 6.3.3
    p1 = s.mean(); n = np.bincount(s[:-1].astype(int) * 2 + s[1:], minlength=4).reshape(2, 2); T = n / np.maximum(1, n.sum(1, keepdims=True))
    with np.errstate(divide="ignore"): l = np.log2(T); l0, l1 = np.log2([1 - p1, p1])
    def t(k, v): return 0 if k == 0 else k * v
    best = max(l0 + 127 * l[0, 0], l0 + 64 * l[0, 1] + 63 * l[1, 0], l0 + l[0, 1] + 126 * l[1, 1], l1 + l[1, 0] + 126 * l[0, 0], l1 + 64 * l[1, 0] + 63 * l[0, 1], l1 + 127 * l[1, 1])
    return min(1.0, -best / 128)
def compression(s, d=1000, b=6, z=Z):                                                                             # 6.3.4
    n = len(s) // b; w = s[:n * b].reshape(n, b).astype(int) @ (1 << np.arange(b)[::-1]); v = n - d; last = {}; D = np.empty(v)
    for i, x in enumerate(w.tolist(), 1):
        if i > d: D[i - d - 1] = i - last.get(x, 0)
        last[x] = i
    l = np.log2(D); X = l.mean(); sd = .5907 * math.sqrt((l * l).sum() / (v - 1) - X * X); x = X - z * sd / math.sqrt(v)
    u = np.arange(1, n + 1); lu = np.log2(u)
    def G(z):
        a = lu * np.exp((u - 1) * math.log1p(-z)) if z < 1 else np.where(u == 1, lu, 0); before = np.concatenate([[0], np.cumsum(a)[:-1]])
        return (z * z * before[d:] + z * a[d:]).sum() / v
    k = 2 ** b; p = bisect(lambda p: G(p) + (k - 1) * G((1 - p) / (k - 1)) - x, 1 / k, 1 - 1e-12); return 1.0 if p is None else -math.log2(p) / b
def tuples(s, cutoff=35, z=Z):                                                                                    # 6.3.5, 6.3.6
    n = len(s); m = 20000; Q = (C.c_long * m)(); S = (C.c_double * m)(); s = np.ascontiguousarray(s, "u1"); v = lib().tuples(ptr(s), C.c_long(n), C.c_long(m), Q, S)
    Q = np.array(Q[:min(v, m)]); S = np.array(S[:min(v, m)]); i = np.arange(1, len(Q) + 1); t = int((Q >= cutoff).sum())
    a = -math.log2(upper(((Q[:t] / (n - i[:t] + 1)) ** (1 / i[:t])).max(), n, z)) if t else None
    if v < t + 1 or t == len(Q): return a, None, v                    # no such length, or repeats beyond m: the t-tuple says it
    pairs = (n - i + 1.) * (n - i) / 2; b = -math.log2(upper(((S[t:] / pairs[t:]) ** (1 / i[t:])).max(), n, z)); return a, b, v
def p_local(r, N):
    """the chance p of a right guess for which a run of r right ones in N has probability 1 %"""
    def f(p):
        q = 1 - p; x = 1.0
        for _ in range(10):
            e = math.log(q) + r * math.log(p) + (r + 1) * math.log(x)
            if e > 50: return -1e9
            x = 1 + math.exp(e)
        a, b = 1 - p * x, (r + 1 - r * x) * q
        return -1e9 if a <= 0 or b <= 0 else math.log(a) - math.log(b) - (N + 1) * math.log(x) - math.log(.99)
    return bisect(f, 1e-12, 1 - 1e-12) or 0
def predictor(out, N, k, z=Z):
    c, longest = out[0], out[1]; g = c / N; g1 = 1 - .01 ** (1 / N) if c == 0 else upper(g, N, z); l = p_local(longest + 1, N); return -math.log2(max(g1, l, 1 / k)), g, l
def _run(name, s, *a): o = (C.c_long * 2)(); s = np.ascontiguousarray(s, "u1"); getattr(lib(), name)(ptr(s), C.c_long(len(s)), *a, o); return o
def mcw(s, k, w=(63, 255, 1023, 4095), z=Z): return predictor(_run("mcw", s, (C.c_long * 4)(*w)), len(s) - w[0], k, z)          # 6.3.7
def lag(s, k, D=128, z=Z): return predictor(_run("lag", s, C.c_int(D)), len(s) - 1, k, z)                                       # 6.3.8
def mmc(s, k, D=16, z=Z): return predictor(_run("mmc", s, C.c_int(D), C.c_long(100000)), len(s) - 2, k, z)                      # 6.3.9
def lz78y(s, k, B=16, z=Z): return predictor(_run("lz78y", s, C.c_int(B), C.c_long(65536)), len(s) - B - 1, k, z)               # 6.3.10

JOBS = {"MCV": lambda s, k: mcv(s), "collision": lambda s, k: collision(s), "Markov": lambda s, k: markov(s), "compression": lambda s, k: compression(s),
        "tuple+LRS": lambda s, k: tuples(s)[:2], "MultiMCW": lambda s, k: mcw(s, k)[0], "lag": lambda s, k: lag(s, k)[0], "MultiMMC": lambda s, k: mmc(s, k)[0], "LZ78Y": lambda s, k: lz78y(s, k)[0]}
def job(a): name, s, k = a; return JOBS[name](s, k)
def non_iid(sets, pool):
    """sets: name -> symbols 0..255. All estimators for all sets at once; returns name -> {estimator: bits per symbol}"""
    todo = [(n, j) for n, s in sets.items() for j in JOBS if not (j in ("collision", "Markov", "compression") and s.max() > 1)]
    res = pool.map(job, [(j, sets[n], len(np.unique(sets[n]))) for n, j in todo], chunksize=1); out = {n: {} for n in sets}
    for (n, j), r in zip(todo, res):
        if j == "tuple+LRS": out[n]["t-tuple"], out[n]["LRS"] = r
        else: out[n][j] = r
    return {n: {k: v for k, v in d.items() if v is not None} for n, d in out.items()}
def bitstring(s, bits, n=1000000):
    """the samples as bits, highest first, cut to n (3.1.3)"""
    m = min(len(s), -(-n // bits)); return ((s[:m, None] >> np.arange(bits)[::-1]) & 1).astype("u1").ravel()[:n]
def sanity(M, H):
    """3.1.4.3 for a matrix with a restart in every row: the highest count of one value in a row or column, its chance"""
    from scipy.stats import binom
    x = max(max(np.bincount(r).max() for r in M), max(np.bincount(c).max() for c in M.T)); p = binom.sf(x - 1, 1000, 2 ** -H); return int(x), float(p), bool(p >= 5e-6)

def main():
    from multiprocessing import get_context
    bad = 0; z = 2.576
    def check(what, got, want, tol=6e-4):
        nonlocal bad; ok = all(abs(a - b) <= tol for a, b in zip(got, want)); bad += not ok; print("%-4s %-46s %s   standard %s" % ("ok" if ok else "BAD", what, " ".join("%.4f" % x for x in got), " ".join("%.4f" % x for x in want)))
    A = lambda t: np.array([int(c) for c in t], "u1"); E = A("1000111001010101110011000111001010101110"); T = A("220102012120121001000")
    # The errata of 2025 give .5518 here; that divides by L where the formula in step 2 has L - 1.
    check("6.3.1 most common value", [mcv(A("01120122010110221021"), z)], [.5363]); check("6.3.2 collision", [collision(E, z)], [.4483]); check("6.3.3 Markov", [markov(E)], [.761])
    check("6.3.4 compression", [compression(A("100011100101010111001100011100101010111011100011"), 4, 6, z)], [.1345]); a, b, v = tuples(T, 3, z); check("6.3.5 t-tuple", [a], [.273]); check("6.3.6 LRS, longest repeat", [b, v], [.6146, 5])
    check("6.3.7 MultiMCW: entropy, global, local", mcw(A("121021122000"), 3, (3, 5, 7, 9), z), [.3908, .3333, .036]); check("6.3.8 lag", lag(A("2132131312"), 3, 3, z), [.735, .2222, .1167])
    check("6.3.9 MultiMMC", mmc(A("213213131"), 3, 3, z), [.0755, .4286, .1307]); check("6.3.10 LZ78Y", lz78y(A("2132131312132"), 3, 4, z), [.0191, .5, .1229])
    rng = np.random.default_rng(1); n = 1000000; st = np.empty(n, "u1"); u = rng.random(n); x = 0
    for i in range(n): x = x if u[i] < .8 else 1 - x; st[i] = x
    # name: samples, true min-entropy per symbol, {estimator: what it has to say, from theory}. Collision and compression
    # take every source for one without memory and with one frequent value, so they come out low on others: that is right.
    S = {"fair bits": (rng.integers(0, 2, n, "u1"), 1, {"MCV": 1, "Markov": 1, "MultiMMC": 1}), "bits, 70 % ones": ((rng.random(n) < .7).astype("u1"), -math.log2(.7), {"MCV": -math.log2(.7), "Markov": -math.log2(.7), "MultiMMC": -math.log2(.7), "collision": -math.log2(.7)}),
         "bits that stay with 80 %": (st, -math.log2(.8), {"Markov": -math.log2(.8), "lag": -math.log2(.8), "MultiMMC": -math.log2(.8), "LZ78Y": -math.log2(.8), "collision": -math.log2(.5 + .5 * math.sqrt(.6))}),
         "fair bytes": (rng.integers(0, 256, n, "u1"), 8, {}), "bell curve in 256 steps, sd 30": (np.clip(np.round(rng.normal(128, 30, n)), 0, 255).astype("u1"), math.log2(30 * math.sqrt(2 * math.pi)), {"MCV": math.log2(30 * math.sqrt(2 * math.pi)) - .05}),
         "a period of 1000 bytes": (np.tile(rng.integers(0, 256, 1000, "u1"), n // 1000), 0, {"t-tuple": 0, "MultiMMC": 0})}
    with get_context("spawn").Pool(16) as pool: R = non_iid({k: v[0] for k, v in S.items()}, pool)
    for k, (s, true, want) in S.items():
        lo = min(R[k], key=R[k].get); h = R[k][lo]; ok = h <= true + .01 and all(abs(R[k][e] - v) < .015 for e, v in want.items()); bad += not ok
        print("%-4s simulated: %-32s true %.3f   lowest %.3f (%s)   %s" % ("ok" if ok else "BAD", k, true, h, lo, " ".join("%s %.3f" % (a, b) for a, b in R[k].items())))
    M = rng.integers(0, 2, (1000, 1000), "u1"); r = sanity(M, .9); M[:, 5] = 1; q = sanity(M, .9); ok = r[2] and not q[2]; bad += not ok; print("%-4s restart check: random passes %s, a column that is always 1 fails %s" % ("ok" if ok else "BAD", r, q))
    print("%d things wrong" % bad); return bad
if __name__ == "__main__": raise SystemExit(main() > 0)
