// The part of the firmware that touches no hardware: SHA-256, BIP39, and the health tests of the four sources.
// test_core.py builds the same file on a computer and checks it against Python's own hashlib and recorded data.
#ifndef CORE_H
#define CORE_H
#include <stdbool.h>
#include <stddef.h>
#include <stdint.h>

#ifndef HOT
#define HOT(name) name                          // app.c's build puts these functions into RAM
#endif

enum { SRC_M, SRC_B, SRC_C, SRC_A, N_SRC };     // in the order they are collected
enum { WANT_BITS = 512 };                       // estimated entropy of every source, twice the 256 of the result

typedef struct { uint32_t h[8]; uint8_t block[64]; uint64_t len; } sha256_t;
void sha256_start(sha256_t *s);
void sha256_add(sha256_t *s, const void *p, size_t n);
void sha256_end(sha256_t *s, uint8_t out[32]);  // clears *s

void wipe(void *p, size_t n);                   // not removed by the compiler
void source_key(uint src, const void *raw, size_t n, uint8_t out[32]);   // SHA-256("seed-trng/A" etc. followed by raw)
void combine(uint8_t k[N_SRC][32], uint8_t seed[32]);
void bip39(const uint8_t seed[32], uint16_t index[24]);
const char *bip39_word(uint index);
const char *self_test(void);                    // NULL, or what is wrong

// fresh: the share of the noise that the 16 samples before do not foretell, over all windows of 512 and in the worst
typedef struct { float mean_v, sd_mv, off_mv, clipped, fresh, fresh_lo; uint run, common; bool ok; } health_a_t;
typedef struct { float ones, entropy; uint run; bool ok; } health_b_t;
typedef struct { float khz, jitter_ns; uint lo, hi; bool ok; } health_c_t;

// 12-bit samples at 500 kS/s: with the high voltage on, and a shorter run with it off
void health_a(const uint16_t *on, uint n, const uint16_t *off, uint n_off, health_a_t *r);
// words of the trngb PIO program, four bits a cycle; bits 0 and 3 are the ones that count
void health_b(const uint32_t *w, uint words, health_b_t *r);

// TRNG C: the level of the oscillator at every system clock, 32 to a word. The raw data are the clocks that every
// C_GROUP periods took, modulo 65536 (what is cut off is known from the frequency).
#ifndef C_PERIODS
#define C_PERIODS 32                            // ../entropy records every single period
#endif
enum { C_GROUP = C_PERIODS };
typedef struct {
    uint16_t *out; uint n, max;
    uint64_t sum, sq; uint n_sum, n_sq;         // of the groups, and of the differences between neighbours
    uint64_t sampled; uint segments;            // clocks looked at
    uint32_t last_word, last_t, last_d, lo, hi, base;
    uint rises; bool have_t, have_d, first;
} c_state_t;
void c_init(c_state_t *c, uint16_t *out, uint max);
void c_segment(c_state_t *c);                   // before each uninterrupted stretch of samples
void c_feed(c_state_t *c, const uint32_t *w, uint n);
void health_c(const c_state_t *c, uint32_t clk_hz, health_c_t *r);
#endif
