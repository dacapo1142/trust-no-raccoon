#!/usr/bin/env python3
"""TRNG C: how the timing noise grows with the time looked at, and whether the oscillator is locked to the clock.

    python3 jitter.py

S(N) = mean of (t[i+2N] - 2 t[i+N] + t[i])^2 over the rising edges. Jitter that adds up from period to period gives
2 s^2 N; slow changes of the frequency grow with N^2 and faster; rounding to whole clocks adds about the same at every N.
The part that grows with N is an upper limit for the noise: interference can grow like that too.

The floor of thermal_floor.py needs jitter that adds up. A ripple of the 150 MHz clock on the oscillator's threshold
could pull every edge to the same place in the clock's cycle, and the jitter before it would be forgotten; from 58 uV on
it can do so completely. It would show long before in the periods' variance, which without lock depends in a known way on
the fraction of a clock in the period. So the variance and the covariance of neighbours, segment by segment, are compared
with a simulated oscillator (rc_clocks in est.c) without ripple and with small ones."""
import ctypes as C
import numpy as np
import sp800_90b as sp
D = "data/"; NS = 1000 / 150; UV = 367.3                       # ns a clock; how far the ramp moves in a clock
def segments(name="c-seq"):
    """the clocks of every single period, an array for each segment of 0.8 s"""
    x = np.fromfile(D + name + ".bin", "<u2").astype(np.int64); return np.split(x, np.cumsum(np.loadtxt(D + name + ".len", dtype=int) // 2)[:-1])
def growth(seg):
    Ns = np.array([1, 2, 4, 8, 16, 32, 64, 128, 256, 512, 1024, 2048, 4096]); S = np.zeros((len(seg), len(Ns)))
    for j, d in enumerate(seg):
        t = np.concatenate([[0], np.cumsum(d)])
        for k, N in enumerate(Ns): S[j, k] = ((t[2 * N:] - 2 * t[N:-N] + t[:-2 * N]).astype(float) ** 2).mean()
    f = np.array([150e3 / d.mean() for d in seg]); print("%d segments, %.3f to %.3f kHz" % (len(seg), f.min(), f.max())); m, e = S.mean(0), S.std(0) / np.sqrt(len(seg))
    for N, a, b in zip(Ns, m, e): print("   N %4d  S %10.2f +- %.2f clocks^2   as jitter a period %.2f ns" % (N, a, b, NS * np.sqrt(max(0, a - .5) / 2 / N)))
    u = (Ns >= 4) & (Ns <= 128); A = np.stack([np.ones(u.sum()), 2 * Ns[u], Ns[u] ** 2.], 1) / m[u, None]; c = np.linalg.lstsq(A, np.ones(u.sum()), rcond=None)[0]
    print("N = 4 to 128: rounding %.2f, the part that grows with N %.2f ns a period (the thermal floor is 0.090 ns), slow part %.2g N^2" % (c[0], NS * np.sqrt(max(0, c[1])), c[2])); return np.sqrt(max(0, c[1]))
def cov(d): e = d - d.mean(); return np.array([(e * e).mean(), (e[1:] * e[:-1]).mean(), (e[2:] * e[:-2]).mean()])
def lock(seg, s):
    use = seg[::max(1, len(seg) // 100)][:100]; real = np.array([cov(d.astype(float)) for d in use]); rng = np.random.default_rng(4)
    noise = [rng.standard_normal(2 * len(d) + 2) for d in use]; print("variance and covariance of neighbouring periods against a simulated oscillator, %d segments, rms difference in clocks^2:" % len(use)); out = []
    for uv in (0, 5, 20, 60):
        best = None
        for k in ((.8, .9, 1, 1.1, 1.2) if uv == 0 else (keep,)):
            sim = np.empty_like(real)
            for i, d in enumerate(use): o = np.empty(len(d), "i4"); sp.lib().rc_clocks(C.c_double(d.mean()), C.c_double(uv / UV), C.c_double(k * s / np.sqrt(2)), sp.ptr(noise[i]), C.c_long(len(d)), sp.ptr(o)); sim[i] = cov(o.astype(float))
            r = np.sqrt(((sim - real) ** 2).mean(0))
            if best is None or r.sum() < best[0].sum(): best = r, k
        if uv == 0: keep = best[1]
        out.append(best[0]); print("   ripple of %2d uV: %s%s" % (uv, " ".join("%.4f" % v for v in best[0]), "   (jitter %.2f ns)" % (keep * s * NS) if uv == 0 else ""))
    print("   " + ("no sign of a lock: a ripple of 5 uV would already fit worse" if out[0][0] < .5 * out[1][0] else "NOT DECIDED: a ripple fits as well")); return out
if __name__ == "__main__": g = segments(); lock(g, growth(g))
