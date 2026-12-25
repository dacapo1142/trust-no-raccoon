#!/usr/bin/env python3
"""The recordings of record.py through the estimators of SP 800-90B (sp800_90b.py), as the standard's sections 3.1.3 and
3.1.4 want it: a million samples in a row, and a matrix of 1000 restarts of 1000 samples each, by rows and by columns.

    python3 assess.py [M] [B] [A] [C]       writes result-X.json

What a sample is: M one bit of the ring oscillator, before the von Neumann corrector (the same bits put through one in
software are looked at too, since that is what the firmware gets). B one of the two bits of a cycle that count. A the
upper 8 of the ADC's 12 bits. C the clocks 32 periods took, modulo 256; its oscillator cannot be stopped, so the matrix is
made of 1000 stretches of 0.8 s and is no restart test.
All of this is a ceiling. What the firmware may claim also has to be below ramps.py (A) and thermal_floor.py (B, C)."""
import json, math, sys
from multiprocessing import get_context
import numpy as np
import sp800_90b as sp
from jitter import segments
from loop_noise import counted
D = "data/"; N = 1000000; CLAIM = {"M": .25, "B": .25, "A": .25, "C": 10 * 32 / 41.79e3}             # the firmware's, bits a sample
def bits(name): return np.unpackbits(np.fromfile(D + name, "u1"), bitorder="little")
def c_groups():
    """32 periods each, as the firmware puts them together; one array for every segment of 0.8 s"""
    return [s[:len(s) // 32 * 32].reshape(-1, 32).sum(1) for s in segments()]
def load(src):
    """bits per sample, sequences by name, the matrix of restarts"""
    if src == "M": b = bits("m-seq.bin")[:N]; p = b.reshape(-1, 2); return 1, {"sequence": b, "after von Neumann": p[p[:, 0] != p[:, 1], 0]}, bits("m-restart.bin").reshape(-1, 1152)[:, :1000]
    if src == "B":
        w = np.fromfile(D + "b-restart.bin", "<u4").reshape(-1, 128); q = ((w[:, :, None] >> (4 * np.arange(8, dtype="u4"))) & 15).reshape(len(w), -1).astype("u1"); r = np.stack([q & 1, q >> 3 & 1], 2).reshape(len(w), -1)
        return 1, {"sequence": counted(D + "b-seq.bin")[0][:N], "50 minutes later": counted(D + "b-seq-later.bin")[0][:N]}, r[:, 256:1256]      # the firmware drops 256
    if src == "A": f = lambda n: (np.fromfile(D + n, "<u2") >> 4).astype("u1"); return 8, {"sequence": f("a-seq.bin")[:N], "50 minutes later": f("a-seq-later.bin")[:N]}, f("a-restart.bin").reshape(-1, 1000)
    g = c_groups(); return 8, {"sequence": (np.concatenate(g)[:N] & 255).astype("u1")}, np.stack([(x[:1000] & 255).astype("u1") for x in g])
def main():
    for src in sys.argv[1:] or "MBAC":
        out = {}; n, seq = 0, {}
        try: n, seq, M = load(src)
        except FileNotFoundError as e: print(src, "not recorded yet:", e.filename); continue
        print("%s: %s samples, restarts %s" % (src, {k: len(v) for k, v in seq.items()}, M.shape), flush=True); full = M.shape == (1000, 1000); what = "stretches" if src == "C" else "restarts"
        if not full: print("   NO MATRIX of 1000 x 1000: 3.1.4 is left out")
        sets = dict(seq); sets.update({what + " by rows": M.ravel(), what + " by columns": M.T.ravel()} if full else {})
        if n > 1: sets.update({k + ", as bits": sp.bitstring(v, n) for k, v in list(sets.items())})
        with get_context("spawn").Pool(16) as pool: R = sp.non_iid({k: np.ascontiguousarray(v) for k, v in sets.items()}, pool)
        def H(k): a = min(R[k].values()); b = n * min(R[k + ", as bits"].values()) if n > 1 else a; return min(a, b)
        for k in R: print("   %-32s %s" % (k, "  ".join("%s %.3f" % (e, v) for e, v in R[k].items())))
        HI = min(H(k) for k in seq); print("   H_I = %.3f bits a sample" % HI); out = dict(bits=n, H_I=HI, estimates=R, seq={k: H(k) for k in seq})
        if full:
            hr, hc = H(what + " by rows"), H(what + " by columns"); c = sp.sanity(M, HI); ok = c[2] and min(hr, hc) >= HI / 2; out.update(H_r=hr, H_c=hc, sanity=c, passed=ok, H=min(HI, hr, hc) if ok else 0)
            print("   " + what + ": rows %.3f, columns %.3f; commonest value in one row or column %d times of 1000, chance %.2g: %s   -> H = %.3f bits a sample" % (hr, hc, c[0], c[1], "passed" if ok else "FAILED", out["H"]))
        h = out.get("H", 0); out["claim"] = CLAIM[src]; print("   the firmware claims %.4f bits a sample: %s" % (CLAIM[src], "covered" if CLAIM[src] <= h else "NOT COVERED"))
        json.dump(out, open("result-%s.json" % src, "w"), indent=1)
if __name__ == "__main__": main()
