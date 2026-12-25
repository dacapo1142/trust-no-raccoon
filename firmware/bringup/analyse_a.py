#!/usr/bin/env python3
"""TRNG A from the captures of stage2 (commands A and O): python3 analyse_a.py data/*-A.txt data/*-O.txt"""
import re, sys
import numpy as np

def read(name):
    L = open(name).read().split("\n"); m = re.match(r"trnga (\w+) ok (\d) VHV ([\d.]+) to ([\d.]+) V rate (\d+) chunk (\d+)", L[0])
    out, tap = {}, None
    for l in L[1:]:
        if l.startswith("tap "): tap = l[4:]; out[tap] = []
        elif tap and re.fullmatch(r"[0-9a-f]{96}", l): out[tap] += [int(l[i:i + 3], 16) for i in range(0, 96, 3)]
    for t in out: assert len(out[t]) == 65536, (name, t, len(out[t]))
    return m.group(1), int(m.group(5)), int(m.group(6)), {t: np.array(v, float) for t, v in out.items()}

LSB = 3300 / 4096
var = {}
for name in sys.argv[1:]:
    on, fs, chunk, d = read(name)
    print("%s: high voltage %s" % (name.split("/")[-1], on))
    for t, x in d.items():
        y = x - x.mean(); s = y.std(); var.setdefault((t, on), []).append(s * s)
        z = y / s
        print("  %-4s mean %.3f V, sd %7.2f mV, range %4.0f to %4.0f codes, at the ends %.4f %%, skew %+.2f, excess kurtosis %+.2f"
              % (t, x.mean() * LSB / 1000, s * LSB, x.min(), x.max(), 100 * np.mean((x <= 8) | (x >= 4087)), (z ** 3).mean(), (z ** 4).mean() - 3))
        c = y.reshape(-1, chunk); c = c - c.mean(1, keepdims=True)
        ac = [(c[:, :-k] * c[:, k:]).mean() / (c * c).mean() for k in (1, 2, 3, 4, 6, 8, 12, 16, 32, 64)]
        print("       correlation at 2,4,6,8,12,16,24,32,64,128 us:", " ".join("%+.2f" % v for v in ac), "(chance: 0.004)")
        n = 4096; w = np.hanning(n); seg = c[:, :chunk // n * n].reshape(-1, n); P = (np.abs(np.fft.rfft(seg * w, axis=1)) ** 2).mean(0); f = np.fft.rfftfreq(n, 1 / fs)
        P[0] = 0; tot = P.sum()
        bands = [(0, 1e3), (1e3, 5e3), (5e3, 20e3), (20e3, 50e3), (50e3, 100e3), (100e3, 150e3), (150e3, 200e3), (200e3, 251e3)]
        print("       share of the power by kHz:", "  ".join("%g-%g: %.1f %%" % (a / 1e3, b / 1e3, 100 * P[(f >= a) & (f < b)].sum() / tot) for a, b in bands))
        med = np.array([np.median(P[max(1, i - 25):i + 26]) for i in range(len(P))]); lines = [(P[i] / med[i], f[i] / 1e3) for i in range(3, len(P) - 1) if P[i] > 8 * med[i] and P[i] >= P[i - 1] and P[i] >= P[i + 1]]
        print("       narrow lines more than 8 times their surroundings:", ", ".join("%.1f kHz (x%.0f)" % (b, a) for a, b in sorted(lines, reverse=True)[:6]) or "none")
for t in ("x121", "x11"):
    if (t, "on") in var and (t, "off") in var: print("%s: variance on / off = %.0f (design: at least 100)" % (t, np.mean(var[t, "on"]) / np.mean(var[t, "off"])))
