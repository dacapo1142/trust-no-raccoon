#!/usr/bin/env python3
"""TRNG A's own structure, used against it (python3 ramps.py; writes ramps.png).

After every breakdown of the Zener diode the node charges up again along the same curve until the next one, so while no
breakdown comes the next sample can be foretold; what is random is when it breaks down and how far. Two figures from
that, both with the knowledge of the samples before, for a coarse reading of the ADC (a coarser reading can only have
less entropy than the full one):
  mean     the chance of guessing the next sample right, averaged over everything that occurs, learned on one half of
           the record and tried on the other
  worst    the likeliest course of all, for ever: the cycle of states with the greatest chance per step (Karp), every
           chance taken at the upper end of its confidence interval (Clopper-Pearson, 99.5 % for all cells together)
State: the last sample's level, and how many steps in a row, up to five, have followed the curve. 'worst' is an estimate
and no proven floor: it takes the state to tell all that the past does, and leaves out states seen less than 20 times."""
import math, sys
import numpy as np
from scipy.stats import beta
D = "data/"; RUN = 5
def worst(P, to):
    """greatest mean of log2 P over the cycles of a graph: P[s, y], leading to state to[s, y]"""
    S = len(P); s, y = np.nonzero(P > 0); w = np.log2(P[s, y]); t = to[s, y]; d = np.full((S + 1, S), -np.inf); d[0] = 0; o = np.argsort(t, kind="stable"); s, t, w = s[o], t[o], w[o]; first = np.flatnonzero(np.r_[True, t[1:] != t[:-1]])
    for k in range(1, S + 1): d[k, t[first]] = np.maximum.reduceat(d[k - 1, s] + w, first)
    with np.errstate(invalid="ignore"): r = (d[S] - d[:S]) / (S - np.arange(S))[:, None]
    r = np.where(np.isfinite(d[S]) & ~np.isnan(r), r, np.inf).min(0); return r[np.isfinite(r)].max()
def main():
    a = np.concatenate([np.fromfile(D + n, "<u2").astype(int) for n in sys.argv[1:] or ["a-seq.bin", "a-seq-later.bin"]])
    x, y = a[:-1], a[1:]; f = np.full(4096, np.nan); lev = x // 16
    for l in range(256):                                       # the curve: the commonest step up from each level, to 8 steps of the ADC
        d = (y - x)[lev == l]
        if len(d) > 300: h = np.bincount((d[(d > 0) & (d < 200)] // 8), minlength=25); f[l * 16:l * 16 + 16] = (h.argmax() + .5) * 8
    on = np.abs(y - x - f[x]) < 14; run = np.zeros(len(on), int); k = 0
    for i, o in enumerate(on.tolist()): k = min(k + 1, RUN) if o else 0; run[i] = k
    print("%d samples; %.1f %% of the steps follow the curve" % (len(a), 100 * np.nanmean(on)))
    for l in (700, 900, 1100, 1300, 1500, 1700, 2100): m = lev[1:] == l // 16; print("   from %4d the curve goes %+4.0f; followed after 0 .. %d steps on it:  %s" % (l, f[l], RUN, "  ".join("%2.0f %%" % (100 * on[1:][m & (run[:-1] == j)].mean()) if (m & (run[:-1] == j)).sum() > 50 else "  - " for j in range(RUN + 1))))
    low = []
    for bits in (4, 5, 6, 7):
        L = 1 << bits; q = a >> (12 - bits); s = q[1:-1] * (RUN + 1) + run[:-1]; z = q[2:]; o = on[1:].astype(int); S = L * (RUN + 1); h = len(z) // 2
        c = [np.bincount(s[i] * L + z[i], minlength=S * L).reshape(S, L) for i in (slice(0, h), slice(h, None))]; g = sum(B[np.arange(S), A.argmax(1)].sum() for A, B in (c, c[::-1])); mean = -math.log2(g / len(z))
        c = np.bincount((s * L + z) * 2 + o, minlength=S * L * 2).reshape(S, L * 2); r = c.sum(1, keepdims=True); use = (c > 0) & (r >= 20); up = np.where(use, np.where(c < r, beta.ppf(1 - .005 / use.sum(), c + 1, np.maximum(r - c, 1)), 1), 0)
        st = np.arange(S) % (RUN + 1); to = np.stack([np.repeat(np.arange(L), 2)] * S) * (RUN + 1) + np.where(np.tile([0, 1], L), np.minimum(st + 1, RUN)[:, None], 0); w = -worst(up, to); low.append(w)
        print("%d bits read: bits of entropy a sample, mean %.2f, worst %.2f   (%d cells)" % (bits, mean, w, use.sum()))
    print("lowest worst figure: %.2f bits a sample" % min(low))
    import matplotlib; matplotlib.use("Agg"); import matplotlib.pyplot as plt
    fig, ax = plt.subplots(1, 2, figsize=(13, 4.5)); t = np.arange(120) * 2; i = 6000; ax[0].plot(t, a[i:i + 120] * 3300 / 4096, ".-", lw=.8); ax[0].set(xlabel="us", ylabel="mV at the ADC", title="TRNG A: random breakdowns, then the same way up")
    ax[1].hist2d(x[:400000], y[:400000], bins=256, cmap="magma_r", norm=matplotlib.colors.LogNorm()); ax[1].set(xlabel="a sample (ADC steps)", ylabel="the next one, 2 us later", title="the line above the diagonal is the charging curve"); plt.tight_layout(); plt.savefig("ramps.png", dpi=80)
if __name__ == "__main__": main()
