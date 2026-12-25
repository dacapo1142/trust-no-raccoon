#include <math.h>
#include <string.h>
#ifdef HOST_TEST
typedef unsigned int uint;
#else
#include "pico.h"
#define HOT(name) __not_in_flash_func(name)
#endif
#include "core.h"
#include "wordlist.h"

// ---- SHA-256 (FIPS 180-4) ----
static const uint32_t K[64] = {
    0x428a2f98, 0x71374491, 0xb5c0fbcf, 0xe9b5dba5, 0x3956c25b, 0x59f111f1, 0x923f82a4, 0xab1c5ed5, 0xd807aa98, 0x12835b01, 0x243185be,
    0x550c7dc3, 0x72be5d74, 0x80deb1fe, 0x9bdc06a7, 0xc19bf174, 0xe49b69c1, 0xefbe4786, 0x0fc19dc6, 0x240ca1cc, 0x2de92c6f, 0x4a7484aa,
    0x5cb0a9dc, 0x76f988da, 0x983e5152, 0xa831c66d, 0xb00327c8, 0xbf597fc7, 0xc6e00bf3, 0xd5a79147, 0x06ca6351, 0x14292967, 0x27b70a85,
    0x2e1b2138, 0x4d2c6dfc, 0x53380d13, 0x650a7354, 0x766a0abb, 0x81c2c92e, 0x92722c85, 0xa2bfe8a1, 0xa81a664b, 0xc24b8b70, 0xc76c51a3,
    0xd192e819, 0xd6990624, 0xf40e3585, 0x106aa070, 0x19a4c116, 0x1e376c08, 0x2748774c, 0x34b0bcb5, 0x391c0cb3, 0x4ed8aa4a, 0x5b9cca4f,
    0x682e6ff3, 0x748f82ee, 0x78a5636f, 0x84c87814, 0x8cc70208, 0x90befffa, 0xa4506ceb, 0xbef9a3f7, 0xc67178f2};

static uint32_t rot(uint32_t x, uint n) { return x >> n | x << (32 - n); }

void wipe(void *p, size_t n) {
    volatile uint8_t *v = p;
    while (n--) *v++ = 0;
}

static void compress(uint32_t h[8], const uint8_t *p) {
    uint32_t w[64], s[8];
    for (uint i = 0; i < 16; i++) w[i] = (uint32_t)p[4 * i] << 24 | p[4 * i + 1] << 16 | p[4 * i + 2] << 8 | p[4 * i + 3];
    for (uint i = 16; i < 64; i++)
        w[i] = w[i - 16] + (rot(w[i - 15], 7) ^ rot(w[i - 15], 18) ^ w[i - 15] >> 3) + w[i - 7] + (rot(w[i - 2], 17) ^ rot(w[i - 2], 19) ^ w[i - 2] >> 10);
    memcpy(s, h, sizeof s);
    for (uint i = 0; i < 64; i++) {
        uint32_t a = s[0], e = s[4];
        uint32_t t1 = s[7] + (rot(e, 6) ^ rot(e, 11) ^ rot(e, 25)) + ((e & s[5]) ^ (~e & s[6])) + K[i] + w[i];
        uint32_t t2 = (rot(a, 2) ^ rot(a, 13) ^ rot(a, 22)) + ((a & s[1]) ^ (a & s[2]) ^ (s[1] & s[2]));
        for (uint j = 7; j; j--) s[j] = s[j - 1];
        s[4] += t1;
        s[0] = t1 + t2;
    }
    for (uint i = 0; i < 8; i++) h[i] += s[i];
}

void sha256_start(sha256_t *s) {
    static const uint32_t H[8] = {0x6a09e667, 0xbb67ae85, 0x3c6ef372, 0xa54ff53a, 0x510e527f, 0x9b05688c, 0x1f83d9ab, 0x5be0cd19};
    memcpy(s->h, H, sizeof H);
    s->len = 0;
}

void sha256_add(sha256_t *s, const void *p, size_t n) {
    const uint8_t *b = p;
    while (n) {
        size_t at = s->len % 64, k = 64 - at < n ? 64 - at : n;
        memcpy(s->block + at, b, k);
        s->len += k; b += k; n -= k;
        if (at + k == 64) compress(s->h, s->block);
    }
}

void sha256_end(sha256_t *s, uint8_t out[32]) {
    uint64_t bits = s->len * 8;
    uint8_t end[8], one = 0x80, zero = 0;
    for (uint i = 0; i < 8; i++) end[i] = (uint8_t)(bits >> (56 - 8 * i));
    sha256_add(s, &one, 1);
    while (s->len % 64 != 56) sha256_add(s, &zero, 1);
    sha256_add(s, end, 8);
    for (uint i = 0; i < 32; i++) out[i] = (uint8_t)(s->h[i / 4] >> (24 - 8 * (i % 4)));
    wipe(s, sizeof *s);
}

// ---- from the raw data to the words ----
void source_key(uint src, const void *raw, size_t n, uint8_t out[32]) {
    static const char *const label[N_SRC] = {[SRC_A] = "seed-trng/A", [SRC_B] = "seed-trng/B", [SRC_C] = "seed-trng/C", [SRC_M] = "seed-trng/M"};
    sha256_t s;
    sha256_start(&s);
    sha256_add(&s, label[src], strlen(label[src]));
    sha256_add(&s, raw, n);
    sha256_end(&s, out);
}

void combine(uint8_t k[N_SRC][32], uint8_t seed[32]) {
    for (uint i = 0; i < 32; i++) {
        seed[i] = 0;
        for (uint j = 0; j < N_SRC; j++) seed[i] ^= k[j][i];
    }
}

void bip39(const uint8_t seed[32], uint16_t index[24]) {
    uint8_t b[33], sum[32];                     // 256 bits and 8 bits of checksum, cut into 24 times 11
    sha256_t s;
    sha256_start(&s);
    sha256_add(&s, seed, 32);
    sha256_end(&s, sum);
    memcpy(b, seed, 32);
    b[32] = sum[0];
    for (uint i = 0; i < 24; i++) {
        uint v = 0;
        for (uint j = 11 * i; j < 11 * i + 11; j++) v = v << 1 | (b[j / 8] >> (7 - j % 8) & 1);
        index[i] = v;
    }
    wipe(b, sizeof b);
    wipe(sum, sizeof sum);
}

const char *bip39_word(uint index) { return wordlist[index & 2047]; }

static bool is_hex(const uint8_t *p, const char *hex) {
    for (uint i = 0; i < 64; i++) if ("0123456789abcdef"[p[i / 2] >> (i % 2 ? 0 : 4) & 15] != hex[i]) return false;
    return true;
}

const char *self_test(void) {
    uint8_t d[32], e[32];
    uint16_t w[24];
    sha256_t s;
    sha256_start(&s); sha256_add(&s, "abc", 3); sha256_end(&s, d);
    if (!is_hex(d, "ba7816bf8f01cfea414140de5dae2223b00361a396177a9cb410ff61f20015ad")) return "SHA-256";
    sha256_start(&s);
    for (uint i = 0; i < 2048; i++) { sha256_add(&s, wordlist[i], strlen(wordlist[i])); sha256_add(&s, "\n", 1); }
    sha256_end(&s, d);                          // of english.txt as published with BIP39
    if (!is_hex(d, "2f5eed53a4727b4bf8880d8f3f199efc90e58503646d9ff8eff3a2ed3b24dbda")) return "word list";
    static const struct { uint8_t fill; const char *first, *last; } V[] = {{0x00, "abandon", "art"}, {0x7f, "legal", "title"}, {0x80, "letter", "bless"}, {0xff, "zoo", "vote"}};
    for (uint i = 0; i < 4; i++) {
        memset(e, V[i].fill, 32);
        bip39(e, w);
        if (strcmp(bip39_word(w[0]), V[i].first) || strcmp(bip39_word(w[23]), V[i].last)) return "BIP39";
    }
    return NULL;
}

// ---- health tests ----
// The share of a window's variance that is left after the best linear prediction from the 16 samples before (Levinson
// and Durbin). Near 1 for noise as wide as the amplifier's band; near 0 for whatever a circuit makes when it oscillates.
static float unforetold(const uint16_t *x, uint n) {
    enum { P = 16 };
    float r[P + 1], w[P + 1] = {0}, v[P + 1];
    uint32_t sum = 0;
    for (uint i = 0; i < n; i++) sum += x[i];
    int32_t m = (sum + n / 2) / n;
    for (uint k = 0; k <= P; k++) {
        int64_t s = 0;
        for (uint i = k; i < n; i++) s += ((int32_t)x[i] - m) * ((int32_t)x[i - k] - m);
        r[k] = s;
    }
    if (r[0] <= 0) return 0;
    float e = r[0];
    for (uint k = 1; k <= P && e > 1e-4f * r[0]; k++) {
        float c = r[k];
        for (uint j = 1; j < k; j++) c -= w[j] * r[k - j];
        c /= e;
        for (uint j = 1; j < k; j++) v[j] = w[j] - c * w[k - j];
        for (uint j = 1; j < k; j++) w[j] = v[j];
        w[k] = c;
        e *= 1 - c * c;
    }
    return e > 0 ? e / r[0] : 0;
}

void health_a(const uint16_t *on, uint n, const uint16_t *off, uint n_off, health_a_t *r) {
    const float mv = 3300.0f / 4096;
    uint64_t s = 0, q = 0, so = 0, qo = 0;
    uint clip = 0, run = 1, longest = 1, common = 0, same = 0;
    for (uint i = 0; i < n; i++) {
        uint v = on[i];
        s += v; q += v * v;
        clip += v <= 8 || v >= 4087;
        run = i && v == on[i - 1] ? run + 1 : 1;                        // repetition count
        if (run > longest) longest = run;
        same = i % 512 ? same + (v == on[i - i % 512]) : 1;             // adaptive proportion: how often a window's
        if (same > common) common = same;                               // first value comes back within its 512
    }
    for (uint i = 0; i < n_off; i++) { so += off[i]; qo += (uint)off[i] * off[i]; }
    double m = (double)s / n, mo = (double)so / n_off;
    r->mean_v = m * mv / 1000;
    r->sd_mv = sqrt(fmax(0, (double)q / n - m * m)) * mv;
    r->off_mv = sqrt(fmax(0, (double)qo / n_off - mo * mo)) * mv;
    r->clipped = (float)clip / n;
    r->run = longest;
    r->common = common;
    r->fresh = 0;
    r->fresh_lo = 1;
    for (uint i = 0; i + 512 <= n; i += 512) {
        float f = unforetold(on + i, 512);
        r->fresh += f * 512 / n;
        if (f < r->fresh_lo) r->fresh_lo = f;
    }
    // The cut-offs 21 and 311 are those of SP 800-90B for one bit a sample and a false alarm in a million; measured on
    // the first board: 391 mV on, 0.6 mV off, 1.64 V; fresh 0.95, at worst 0.84. Those two only look for repeated values;
    // fresh refuses regular waves. A signal that looks like noise to all of them but is not cannot be told from here.
    r->ok = r->sd_mv > 130 && r->sd_mv < 800 && r->sd_mv > 10 * r->off_mv && r->mean_v > 1.45f && r->mean_v < 1.85f &&
            r->clipped < 0.01f && longest < 21 && common < 311 && r->fresh > 0.8f && r->fresh_lo > 0.5f;
}

// This recognises the loop at work with the gain it was designed for: a stuck, slow or disturbed loop falls outside.
// The thermal noise in it cannot be seen from the bits: a noise-free loop would give the same figure.
void health_b(const uint32_t *w, uint words, health_b_t *r) {
    static uint32_t seen[256][2];               // what followed the last eight bits
    memset(seen, 0, sizeof seen);
    uint ctx = 0, n = 0, ones = 0, run = 0, longest = 0;
    for (uint i = 0; i < words; i++)
        for (uint k = 0; k < 32; k += 4)
            for (uint j = 0; j < 2; j++) {
                uint b = w[i] >> (k + 3 * j) & 1;
                run = n && b == (ctx & 1) ? run + 1 : 1;
                if (run > longest) longest = run;
                if (n >= 8) seen[ctx][b]++;
                ctx = (ctx << 1 | b) & 255;
                ones += b;
                n++;
            }
    double h = 0;
    for (uint c = 0; c < 256; c++)
        for (uint b = 0; b < 2; b++)
            if (seen[c][b]) h -= seen[c][b] * (double)log2f((float)seen[c][b] / (seen[c][0] + seen[c][1]));
    r->ones = (float)ones / n;
    r->entropy = h / (n - 8);
    r->run = longest;
    r->ok = r->entropy > 0.838f && r->entropy < 0.890f && longest < 20 && r->ones > 0.45f && r->ones < 0.55f;
    wipe(seen, sizeof seen);
}

void c_init(c_state_t *c, uint16_t *out, uint max) {
    memset(c, 0, sizeof *c);
    c->out = out;
    c->max = max;
    c->lo = ~0u;
}

void c_segment(c_state_t *c) {
    c->base = 0;
    c->rises = 0;
    c->have_t = c->have_d = false;
    c->segments++;
    c->first = true;
}

void HOT(c_feed)(c_state_t *c, const uint32_t *w, uint n) {
    uint32_t prev = c->last_word, base = c->base;
    for (uint i = 0; i < n; i++, base += 32) {
        uint32_t x = w[i];
        if (c->first) { prev = x & 1 ? ~0u : 0; c->first = false; }
        uint32_t e = x & ~(x << 1 | prev >> 31);                        // rising edges
        prev = x;
        while (e) {
            uint32_t t = base + __builtin_ctz(e);                       // wraps after 28 s; segments are shorter
            e &= e - 1;
            if (c->rises++ % C_GROUP) continue;
            if (c->have_t) {
                uint32_t d = t - c->last_t;
                c->sum += d; c->n_sum++;
                if (d < c->lo) c->lo = d;
                if (d > c->hi) c->hi = d;
                if (c->have_d) { int32_t q = (int32_t)(d - c->last_d); c->sq += (int64_t)q * q; c->n_sq++; }
                c->last_d = d;
                c->have_d = true;
                if (c->n < c->max) c->out[c->n++] = (uint16_t)d;
            }
            c->last_t = t;
            c->have_t = true;
        }
    }
    c->last_word = prev;
    c->base = base;
    c->sampled += 32ull * n;
}

void health_c(const c_state_t *c, uint32_t clk_hz, health_c_t *r) {
    memset(r, 0, sizeof *r);
    if (!c->n_sum || !c->n_sq) return;
    // s = 2 N jitter^2 + rounding, N = 32. Rounding to whole clocks adds 1/2 clock^2 if it is random, and never more
    // than 1 for an oscillator without any jitter (its differences are then -1, 0 or 1). So 1 is taken off, and the
    // figure comes out low: 0.8 for 1 ns, nothing below 0.6. N is short because slow changes of the frequency, such as
    // the mains hum of a few ppm on the first board, are no jitter and grow with N; over 128 periods they passed for it.
    double mean = (double)c->sum / c->n_sum, s = (double)c->sq / c->n_sq;
    r->khz = C_GROUP * (clk_hz / 1000.0) / mean;
    r->jitter_ns = sqrt(fmax(0, (s - 1) / (2 * C_GROUP))) * 1e9 / clk_hz;
    r->lo = c->lo; r->hi = c->hi;
    // Between the segments' ends the groups have to add up to the time sampled: a segment loses less than one period in
    // front and one group behind. An oscillator that stood still for a while leaves a gap.
    bool all_along = c->sampled - c->sum < 1.1 * mean * c->segments;
    // Measured on the first board: 41.8 kHz, 0.87 ns by this figure. The entropy claimed (10 bits a second) needs only the
    // 0.09 ns of thermal noise. No group may be off by a whole period: that would be a false or a missing edge.
    r->ok = all_along && r->khz > 37 && r->khz < 56 && r->jitter_ns > 0.3f && r->jitter_ns < 5 && c->hi - c->lo < mean / C_GROUP / 2;
}
