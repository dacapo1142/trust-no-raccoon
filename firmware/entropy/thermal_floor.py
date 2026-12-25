#!/usr/bin/env python3
"""What thermal noise alone gives, for the two sources whose physics allow a number.

    python3 thermal_floor.py

TRNG C. The capacitor of the RC oscillator is charged through a resistor. From one crossing of a threshold to the next
its voltage collects thermal noise with the variance kT/C (1 - exp(-2 t / RC)); divided by the slope at the next
crossing that is a jitter that is there in every half period, new and independent. Everything else (noise of the Schmitt
trigger, the supply, drift) is given away: the attacker is taken to know it exactly. The raw data are the clocks that
every 32 periods take. With the true time of an edge handed over every m groups, the best guess has at most the chance
of a normal variable with m groups' jitter to lie in one clock, that clock in its best place; the product of these
chances holds for the whole record, whatever m.
It needs the jitter to add up from edge to edge: true unless the oscillator is locked to the counting clock, which
jitter.py looks for. And it is thin: with 70 % of this jitter the firmware's 51 s would be worth 421 bits, not 850.

TRNG B. Every step adds noise and then stretches the voltage by K, so whatever an attacker knows of it before, the peak
density of what he does not know falls by K a step, and adding noise can never raise it. n bits pin the voltage down to
an interval of 1 / K^(n-1) of the supply; so no sequence of n bits can have a chance above peak density / K^(n-1), and
the size of the noise only enters a constant. Taken here: kT/C of the sampling switch alone, 4.3 uV. It needs slope K
everywhere, noise in every step, and no clipping at the rails; loop_noise.py looks at the first two."""
import math
import numpy as np
k, T = 1.380649e-23, 293.15
def trng_c(f=41.78e3, R=100e3, Cap=220e-12, Vdd=3.3, clk=150e6, N=32, sec=51.2, segments=64):
    RC = R * Cap; r = math.exp(1 / f / RC / 2)                                # equal halves: (V - V-)/(V - V+) = V+/V- = r
    up = Vdd * r / (1 + r); slope = (Vdd - up) / RC; sv = math.sqrt(k * T / Cap * (1 - r ** -2)); half = sv / slope; s = math.sqrt(2) * half * math.sqrt(N) * clk
    print("TRNG C: thresholds %.2f and %.2f V if both halves are equal; thermal noise %.2f uV, jitter %.0f ps a period, %.3f clocks in %d periods" % (up, Vdd - up, sv * 1e6, math.sqrt(2) * half * 1e12, s, N))
    best = max((-math.log2(math.erf(.5 / (s * math.sqrt(m)) / math.sqrt(2))) * f / N / m, m) for m in range(1, 200))
    print("   at least %.1f bits a second (an edge known every %d groups); claimed 10. In %.1f s: %.0f bits; wanted 512" % (*best, sec, best[0] * sec))
def trng_b(K=(1.83275, 1.83097), Cap=220e-12, n=262144, Vdd=3.3):
    l = np.log2(K).mean(); s = math.sqrt(k * T / Cap); c = -math.log2(s / Vdd * math.sqrt(2 * math.pi)) + l
    print("TRNG B: noise of %.1f uV a step: at least %.4f n - %.0f bits; for the firmware's %d bits %.0f; claimed 1/4 each, wanted 512" % (s * 1e6, l, c, n, l * n - c))
if __name__ == "__main__": trng_c(); trng_b()
