// The counting parts of the estimators of NIST SP 800-90B 6.3 that need speed; sp800_90b.py does the rest and explains.
// Written from the text of the standard. Indices here count from 0, there from 1.
#include <math.h>
#include <stdint.h>
#include <stdlib.h>
#include <string.h>
typedef uint8_t u8;

typedef struct { long correct, longest, run; } tally_t;
static void tally(tally_t *t, int hit) {
    if (!hit) { t->run = 0; return; }
    t->correct++;
    if (++t->run > t->longest) t->longest = t->run;
}

// 6.3.7: the most common value in the last w outputs, for four w; a tie goes to the one seen last
void mcw(const u8 *s, long n, const long w[4], long out[2]) {
    static long cnt[4][256], last[256];
    long score[4] = {0}; int win = 0;
    tally_t t = {0};
    memset(cnt, 0, sizeof cnt);
    for (int c = 0; c < 256; c++) last[c] = -1;
    for (long i = 0; i < n; i++) {
        int f[4];
        for (int j = 0; j < 4; j++) {
            f[j] = -1;
            if (i < w[j]) continue;
            int b = 0;
            for (int c = 1; c < 256; c++) if (cnt[j][c] > cnt[j][b] || (cnt[j][c] == cnt[j][b] && last[c] > last[b])) b = c;
            f[j] = b;
        }
        if (i >= w[0]) {
            tally(&t, f[win] == s[i]);
            for (int j = 0; j < 4; j++) if (f[j] == s[i] && ++score[j] >= score[win]) win = j;
        }
        last[s[i]] = i;
        for (int j = 0; j < 4; j++) { cnt[j][s[i]]++; if (i >= w[j]) cnt[j][s[i - w[j]]]--; }
    }
    out[0] = t.correct; out[1] = t.longest;
}

// 6.3.8: the value d outputs ago
void lag(const u8 *s, long n, int D, long out[2]) {
    long *score = calloc(D, sizeof *score); int win = 0;
    tally_t t = {0};
    for (long i = 1; i < n; i++) {
        tally(&t, win < i && s[i - 1 - win] == s[i]);
        for (int d = 0; d < D && d < i; d++) if (s[i - 1 - d] == s[i] && ++score[d] >= score[win]) win = d;
    }
    out[0] = t.correct; out[1] = t.longest;
    free(score);
}

// A dictionary from strings (given by their place in s and length) to counts of what followed
typedef struct { long at; int len, first, best_y; long best; } slot_t;
typedef struct { int next; u8 y; long count; } node_t;
typedef struct { const u8 *s; slot_t *slot; uint32_t mask; node_t *node; long n_node, cap; } dict_t;
static void d_init(dict_t *d, const u8 *s, int bits) {
    d->s = s; d->mask = (1u << bits) - 1; d->slot = calloc(d->mask + 1ul, sizeof(slot_t));
    d->n_node = 0; d->cap = 1 << 16; d->node = malloc(d->cap * sizeof(node_t));
}
static void d_free(dict_t *d) { free(d->slot); free(d->node); }
static slot_t *d_find(dict_t *d, long at, int len) {            // its place, or the free one where it would go (len 0)
    uint64_t h = 1469598103934665603ull + len;
    for (int k = 0; k < len; k++) h = (h ^ d->s[at + k]) * 1099511628211ull;
    h ^= h >> 32; h *= 0x9E3779B97F4A7C15ull; h ^= h >> 29;
    for (uint32_t i = h & d->mask;; i = (i + 1) & d->mask) {
        slot_t *p = &d->slot[i];
        if (!p->len || (p->len == len && !memcmp(d->s + p->at, d->s + at, len))) return p;
    }
}
static node_t *d_node(dict_t *d, slot_t *p, u8 y, int add) {
    for (int i = p->first; i >= 0; i = d->node[i].next) if (d->node[i].y == y) return &d->node[i];
    if (!add) return NULL;
    if (d->n_node == d->cap) d->node = realloc(d->node, (d->cap *= 2) * sizeof(node_t));
    d->node[d->n_node] = (node_t){p->first, y, 0};
    p->first = d->n_node;
    return &d->node[d->n_node++];
}
static void d_count(slot_t *p, node_t *q) {                     // the most frequent, of equals the highest value
    q->count++;
    if (q->count > p->best || (q->count == p->best && q->y > p->best_y)) { p->best = q->count; p->best_y = q->y; }
}

// 6.3.9: Markov models of order 1 to D, each with at most max transitions
void mmc(const u8 *s, long n, int D, long max, long out[2]) {
    dict_t *m = calloc(D, sizeof *m); long *score = calloc(D, sizeof *score); int win = 0;
    tally_t t = {0};
    for (int d = 0; d < D; d++) d_init(&m[d], s, 18);
    for (long i = 2; i < n; i++) {
        int f[64];
        for (int d = 1; d <= D; d++) {
            dict_t *M = &m[d - 1];
            if (d < i) {
                slot_t *p = d_find(M, i - d - 1, d);
                int room = M->n_node < max;
                if (!p->len && room) *p = (slot_t){i - d - 1, d, -1, 0, 0};
                if (p->len) { node_t *q = d_node(M, p, s[i - 1], room); if (q) d_count(p, q); }
            }
            f[d - 1] = -1;
            if (d <= i) { slot_t *p = d_find(M, i - d, d); if (p->len) f[d - 1] = p->best_y; }
        }
        tally(&t, f[win] == s[i]);
        for (int d = 0; d < D; d++) if (f[d] == s[i] && ++score[d] >= score[win]) win = d;
    }
    out[0] = t.correct; out[1] = t.longest;
    for (int d = 0; d < D; d++) d_free(&m[d]);
    free(m); free(score);
}

// 6.3.10: all strings up to B long, at most max of them
void lz78y(const u8 *s, long n, int B, long max, long out[2]) {
    dict_t d; long size = 0;
    tally_t t = {0};
    d_init(&d, s, 18);
    for (long i = B + 1; i < n; i++) {
        for (int j = B; j >= 1; j--) {
            slot_t *p = d_find(&d, i - j - 1, j);
            if (!p->len && size < max) { *p = (slot_t){i - j - 1, j, -1, 0, 0}; size++; }
            if (p->len) d_count(p, d_node(&d, p, s[i - 1], 1));
        }
        int guess = -1; long most = 0;
        for (int j = B; j >= 1; j--) { slot_t *p = d_find(&d, i - j, j); if (p->len && p->best > most) { most = p->best; guess = p->best_y; } }
        tally(&t, guess == s[i]);
    }
    out[0] = t.correct; out[1] = t.longest;
    d_free(&d);
}

// 6.3.5 and 6.3.6: Q[i] = how often the most common string of length i+1 occurs, S[i] = pairs of equal strings of that
// length; from a suffix array (prefix doubling). Returns the length of the longest string that occurs twice.
long tuples(const u8 *s, long n, long max, long *Q, double *S) {
    int *sa = malloc(n * 4), *rk = malloc(n * 4), *tmp = malloc(n * 4), *lcp = calloc(n, 4);
    long m = 256, top = 0, *c = malloc((n > 256 ? n : 256) * sizeof(long) + 8);
    for (long i = 0; i < n; i++) rk[i] = s[i];
    memset(c, 0, m * sizeof *c);
    for (long i = 0; i < n; i++) c[rk[i]]++;
    for (long i = 1; i < m; i++) c[i] += c[i - 1];
    for (long i = n - 1; i >= 0; i--) sa[--c[rk[i]]] = i;
    for (long k = 1;; k *= 2) {
        long p = 0;
        for (long i = n - k > 0 ? n - k : 0; i < n; i++) tmp[p++] = i;                  // sorted by the second half
        for (long i = 0; i < n; i++) if (sa[i] >= k) tmp[p++] = sa[i] - k;
        memset(c, 0, m * sizeof *c);
        for (long i = 0; i < n; i++) c[rk[i]]++;
        for (long i = 1; i < m; i++) c[i] += c[i - 1];
        for (long i = n - 1; i >= 0; i--) sa[--c[rk[tmp[i]]]] = tmp[i];
        tmp[sa[0]] = 0;
        long r = 0;
        for (long i = 1; i < n; i++) {
            long a = sa[i - 1], b = sa[i];
            int ra = a + k < n ? rk[a + k] : -1, rb = b + k < n ? rk[b + k] : -1;
            if (rk[a] != rk[b] || ra != rb) r++;
            tmp[b] = r;
        }
        memcpy(rk, tmp, n * 4);
        m = r + 1;
        if (m == n) break;
    }
    long h = 0;
    for (long i = 0; i < n; i++) {                                                      // Kasai: lcp[j] of sa[j-1], sa[j]
        if (!rk[i]) { h = 0; continue; }
        long j = sa[rk[i] - 1];
        while (i + h < n && j + h < n && s[i + h] == s[j + h]) h++;
        lcp[rk[i]] = h;
        if (h > top) top = h;
        if (h) h--;
    }
    for (long l = 1; l <= top && l <= max; l++) {
        long run = 1, most = 1; double pairs = 0;
        for (long i = 1; i <= n; i++) {
            if (i < n && lcp[i] >= l) { run++; continue; }
            if (run > most) most = run;
            pairs += run * (run - 1.0) / 2;
            run = 1;
        }
        Q[l - 1] = most; S[l - 1] = pairs;
    }
    free(sa); free(rk); free(tmp); free(lcp); free(c);
    return top;
}

// The bits a loop like TRNG B gives, from its map: x -> K x - (K - 1) [x > threshold], both gains, noise added after
// every step (standard normal numbers from the caller). And what is no noise but can look like it, in units of the supply:
// bad[0] hysteresis of the comparators; bad[1] a ripple on the threshold, bad[2] its cycles a step; bad[3] a threshold
// pulled by the earlier bits, which bad[4] lets fade from step to step; bad[5] a drift of the threshold over the record
void loop_bits(double x, const double K[2], const double thr[2], double sigma, const double bad[6], const double *noise, long n, u8 *out) {
    double pull = 0; int old[2] = {0, 0};
    for (long i = 0; i < n; i++) {
        int p = i & 1;
        double t = thr[p] + bad[0] * (.5 - old[p]) + bad[1] * sin(6.283185307179586 * bad[2] * i) + bad[3] * pull + bad[5] * i / n;
        int b = x > t;
        out[i] = old[p] = b;
        pull = pull * bad[4] + (b - .5);
        x = K[p] * x - (K[p] - 1) * b + (sigma ? sigma * noise[i] : 0);
        if (x < 0) x = 0;
        if (x > 1) x = 1;
    }
}

// The clocks every period of an oscillator like TRNG C takes: P clocks a period, jitter s clocks in each half (noise: 2 n
// numbers), and a ripple tied to the clock on the thresholds that moves an edge by up to a clocks (a < 1/2pi)
void rc_clocks(double P, double a, double s, const double *noise, long n, int *out) {
    double t = .37, w = 6.283185307179586;
    for (long i = 0; i <= n; i++) {
        for (int h = 0; h < 2; h++) {
            double T = t + P / 2 + s * noise[2 * i + h];
            t = T;
            if (a) for (int k = 0; k < 40; k++) t = T + a * sin(w * t);
        }
        double f = floor(t); t -= f;
        if (i) out[i - 1] = (int)f;
    }
}
