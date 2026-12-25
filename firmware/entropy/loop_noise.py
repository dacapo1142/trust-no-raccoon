#!/usr/bin/env python3
"""How much noise is in TRNG B's loop, from its bits alone.

    python3 loop_noise.py [data/b-seq.bin]      the recording, in two halves that have to agree
    python3 loop_noise.py --check               simulated loops with known gains and noise

The loop maps x to K x - (K - 1) b, b = 1 if x is above the threshold; K is about 1.83, a little different in the two
phases. Its bits look the same to every statistical test with and without noise, so those tests say nothing about it. But
the bits that follow fix the voltage x a step had: x = sum of (K - 1) b / K^i over what comes after. Without noise all
ones have an x above the threshold and all zeros one below, without exception; noise smears the two edges by about 0.65
of what a step adds. Far down an edge
the bits that follow are always the same ones, so a small error of K moves an edge but does not smear it: each edge is
measured on its own, and the gains are those with which the zeros' and the ones' edge meet in both phases.
Not every smear is noise. A threshold that moves with the earlier bits (hysteresis, a supply that has not settled), with
the time or with a ripple smears it too. So the smear is taken a second time with the threshold free to follow the last
ten bits and the time, and what is left is searched for a rhythm. Only what survives this is put down to noise.
The model is not perfect near the threshold (see README.md), so the figure is good to a factor of about 2."""
import ctypes as C, sys
import numpy as np
from scipy.optimize import minimize
from scipy.special import ndtr
import sp800_90b as sp
W = 48; V = 3.3                                              # steps looked ahead (1.83^-48 is 1e-13); the supply
def counted(path):
    """the bits that count, a row for every recording of 65536 words; the 16 words the firmware drops are dropped"""
    w = np.fromfile(path, "<u4").reshape(-1, 65536)[:, 16:]; q = ((w[:, :, None] >> (4 * np.arange(8, dtype="u4"))) & 15).reshape(len(w), -1).astype("u1")
    return np.stack([q & 1, q >> 3 & 1], 2).reshape(len(w), -1)
def back(bit, K, phase, shape):
    x = np.zeros(shape)
    for k in range(W - 1, -1, -1): g = K[(phase + k) % 2]; x = (x + (g - 1) * bit(k)) / g
    return x
def voltage(b, K, phase):
    """x of every step of this phase, in units of the supply, from the bits at and after it"""
    i = np.arange(phase, b.shape[1] - W, 2); return back(lambda k: b[:, i + k], K, phase, (len(b), len(i))), b[:, i], i
def near(b, K, p, span=.012):
    """the points near the threshold, what a change of either gain does to them, and a first guess of the two edges"""
    x, y, i = voltage(b, K, p); z, o = x[y == 0], x[y == 1]; a, c = np.quantile(z, .98), np.quantile(o, .02)      # beyond the few outliers
    n, h = np.histogram(z, 240, (a, a + .06)); e0 = h[np.flatnonzero(n > n[:20].mean() / 2)[-1] + 1]; n, h = np.histogram(o, 240, (c - .06, c)); e1 = h[np.flatnonzero(n > n[-20:].mean() / 2)[0]]
    m = abs(x - (e0 + e1) / 2) < span; m[:, :8] = False; r, c = np.nonzero(m); at = i[c]; J = []
    for j in (0, 1): k2 = list(K); k2[j] += 1e-4; J.append((back(lambda k: b[r, at + k], k2, p, len(r)) - x[m]) / 1e-4)
    return x[m], b[r, at], np.stack(J, 1), r, at, e0, e1, x, i
def edge(u, a=-.0012, b=.0045):
    """u grows from the empty side to the full one. Density there: a little everywhere (c) and a step at e, w wide"""
    u = u[(u > a) & (u < b)]; G = lambda z: z * ndtr(z) + np.exp(-z * z / 2) / np.sqrt(2 * np.pi)
    def f(q):
        e, w, c = q[0] * 1e-4, 10 ** np.clip(q[1], -3, 4) * 1e-5, np.exp(np.clip(q[2], -30, 3))
        if not a < e < b or w > .01: return 1e12
        return -np.log(np.maximum((c + ndtr((u - e) / w)) / (c * (b - a) + w * (G((b - e) / w) - G((a - e) / w))), 1e-300)).sum()
    r = min((minimize(f, [e, w, -4], method="Nelder-Mead", options=dict(maxiter=2000, xatol=1e-4, fatol=1e-3)) for e in (-2., 0., 3.) for w in (0., .5, 1.3)), key=lambda r: r.fun).x
    return r[0] * 1e-4, 10 ** np.clip(r[1], -3, 4) * 1e-5, np.exp(r[2])
def analyse(a):
    b, title = a; K = np.array([1.835, 1.835]); s = []
    for _ in range(6):
        A, gap, R = [], [], []
        for p in (0, 1):
            x, y, J, r, at, e0, e1, X, i = near(b, K, p); z, o = y == 0, y == 1; f0, f1 = edge(e0 - x[z]), edge(x[o] - e1); E0, E1 = e0 - f0[0], e1 + f1[0]
            A.append(np.median(J[o & (abs(x - E1) < .0008)], 0) - np.median(J[z & (abs(x - E0) < .0008)], 0)); gap.append(E1 - E0); R.append((E0, f0[1], f1[1]))
        d = np.linalg.solve(np.array(A), -np.array(gap))
        if abs(d).max() < 3e-6: break
        K = K + d
    s.append("%s: %d bits, gains %.5f and %.5f, log2 on average %.4f" % (title, b.size, *K, np.log2(K).mean()))
    for p in (0, 1): t, w0, w1 = R[p]; s.append("   phase %d: threshold at %.5f of the supply; edges smeared by %.0f uV (zeros), %.0f uV (ones)" % (p, t, w0 * 1e6 * V, w1 * 1e6 * V))
    left, line = explained(b, K, [r[0] for r in R], s); wrong = n = 0
    for p in (0, 1): x, y, _ = voltage(b, K, p); wrong += int(((x - R[p][0]) * np.where(y > 0, 1, -1) < -.002 / V).sum()); n += x.size
    s.append("   steps on the wrong side of the threshold by over 2 mV: 1 in %.0f" % (n / wrong) if wrong else "   no step on the wrong side of the threshold by over 2 mV")
    return "\n".join(s), K, [r[1:] for r in R], left, line
def explained(b, K, T, s, span=.0012, past=10, times=8):
    """the smear once more, as the width of P(1 | x), with the threshold fixed and with it free to follow bits and time"""
    left = []; score = np.zeros(b.shape); info = 0
    for p in (0, 1):
        x, y, i = voltage(b, K, p); m = abs(x - T[p]) < span; m[:, :past] = False; r, c = np.nonzero(m); at = i[c]; u, v = x[m] - T[p], y[m] * 2. - 1
        F = np.stack([b[r, at - k] - .5 for k in range(1, past + 1)] + [(r * times + at * times // b.shape[1] == j) * 1. for j in range(1, len(b) * times)], 1)
        def f(q, F):
            w, e = np.exp(q[1]) * 1e-4, .5 / (1 + np.exp(-q[2])); z = v * (u - q[0] * 1e-4 - (F @ q[3:] * 1e-4 if F is not None else 0)) / w; P = ndtr(z); pr = e + (1 - 2 * e) * P
            d = (1 - 2 * e) * np.exp(-z * z / 2) / 2.5066283 / np.maximum(pr, 1e-300); g = [(d * v).sum() * 1e-4 / w, (d * z).sum(), -((1 - 2 * P) / np.maximum(pr, 1e-300) * e * (1 - 2 * e)).sum()]
            if F is not None: g = np.concatenate([g, F.T @ (d * v) * 1e-4 / w])
            return -np.log(np.maximum(pr, 1e-300)).sum(), np.array(g), d * v / w
        fit = lambda F, q: minimize(lambda q: f(q, F)[:2], q, jac=True, method="L-BFGS-B", bounds=[(-6, 6), (-7, 4), (-12, 0)] + [(-9, 9)] * (len(q) - 3), options=dict(maxiter=3000, ftol=1e-13, gtol=1e-6)).x
        q0 = min((fit(None, np.array([0., w, -5])) for w in (-3., -1., 0., 1.)), key=lambda q: f(q, None)[0]); q1 = fit(F, np.concatenate([q0, np.zeros(F.shape[1])])); w0, w1 = np.exp(q0[1]) * 1e-4, np.exp(q1[1]) * 1e-4; left.append(w1)
        d = f(q1, F)[2]; score[r, at] = d; info += (d * d).sum()                                       # how much each point wants the threshold moved
        s.append("      as a step of P(1): %.0f uV; with the threshold following the last %d bits and the time: %.0f uV (the last bit moves it by %.0f, the one before by %.0f uV)" % (w0 * 1e6 * V, past, w1 * 1e6 * V, -q1[3] * 1e2 * V, -q1[4] * 1e2 * V))
    if max(left) * V < 20e-6: s.append("   nothing is left that needs an explanation"); return left, (0, 0, 1)
    Z = (np.abs(np.fft.rfft(score, axis=1)) ** 2).sum(0); a = 2 * np.sqrt(np.maximum(0, Z - info)) / info; j = 20 + a[20:].argmax()     # every run at its own phase; the slowest are the time's
    chance = 2 * np.sqrt(max(0, info * (len(b) + 4.5 * np.sqrt(len(b)) + 9) / len(b) - info)) / info; line = a[j] * 1e6 * V, j / b.shape[1] / 5.5e-6, chance * 1e6 * V
    s.append("   strongest rhythm left in the threshold: %.0f uV at %.0f Hz (chance gives about %.0f uV; a ripple shows with less than half its size)" % line); return left, line
def loop(K, thr, sigma, n, runs, seed, bad=(0,) * 6):
    rng = np.random.default_rng(seed); out = np.empty((runs, n), "u1")
    for r in range(runs): z = rng.standard_normal(n); sp.lib().loop_bits(C.c_double(rng.random()), (C.c_double * 2)(*K), (C.c_double * 2)(*thr), C.c_double(sigma), (C.c_double * 6)(*bad), sp.ptr(z), C.c_long(n), sp.ptr(out[r]))
    return out
def main():
    from multiprocessing import get_context
    check = "--check" in sys.argv; true = (1.832, 1.838); u = 1e-6 / V
    # name: noise a step, bad (see est.c), the ripple's frequency
    S = {"no noise": (0, (0,) * 6, 0), "noise of 99 uV a step": (99, (0,) * 6, 0), "noise of 330 uV": (330, (0,) * 6, 0), "no noise, hysteresis 1200 uV": (0, (1200 * u, 0, 0, 0, 0, 0), 0), "no noise, threshold pulled by earlier bits": (0, (0, 0, 0, 300 * u, .78, 0), 0),
         "no noise, drift of 600 uV a run": (0, (0, 0, 0, 0, 0, 600 * u), 0), "no noise, ripple of 250 uV at 60 Hz": (0, (0, 250 * u, 60 * 5.5e-6, 0, 0, 0), 60), "noise of 180 uV and that ripple": (180, (0, 250 * u, 60 * 5.5e-6, 0, 0, 0), 60)}
    if check: jobs = [(loop(true, (.501, .4985), n * u, 1048320, 5, 3, bad), "simulated, gains 1.832 and 1.838, " + k) for k, (n, bad, _) in S.items()]
    else: b = counted((sys.argv[1:] or ["data/b-seq.bin"])[0]); h = len(b) // 2; jobs = [(b[:h], "first half"), (b[h:], "second half")]
    with get_context("spawn").Pool(len(jobs)) as pool: res = pool.map(analyse, jobs)
    bad = 0
    for r, want in zip(res, S.values() if check else [None] * len(res)):
        ok = True
        if check:                                             # a step's noise shows as 0.3 to 0.9 of its size; without noise nothing may be left; a ripple has to stand out
            left, (amp, freq, chance) = [x * 1e6 * V for x in r[3]], r[4]; n, _, rip = want; ok = abs(r[1] - true).max() < 3e-4; bad += not ok
            if rip: good = abs(freq - rip) < 1 and amp > 2 * chance
            else: good = amp < 1.5 * chance and (all(.3 * n < x < .9 * n for x in left) if n else max(left) < 20)
            bad += ok and not good; ok &= good
        print(("" if not check else "ok   " if ok else "BAD  ") + r[0])
    if check: print("%d things wrong" % bad)
    return bad
if __name__ == "__main__": raise SystemExit(main() > 0)
