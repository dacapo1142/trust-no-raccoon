#include <stdio.h>
#include <string.h>
#ifdef HOST_TEST
typedef unsigned int uint;
#else
#include "pico.h"
#endif
#include "ui.h"
#include "qr.h"
#include "assets.h"

uint8_t fb[240][50];

static void black(uint x, uint y) { if (x < 400 && y < 240) fb[y][x / 8] &= ~(0x80 >> x % 8); }

static void clear(void) { memset(fb, 0xff, sizeof fb); }

static void box(uint x, uint y, uint w, uint h) {
    for (uint j = y; j < y + h; j++) for (uint i = x; i < x + w; i++) black(i, j);
}

static void bitmap(uint x, uint y, uint w, uint h, uint stride, const uint8_t *b) {
    for (uint j = 0; j < h; j++) for (uint i = 0; i < w; i++) if (b[j * stride + i / 8] & 0x80 >> i % 8) black(x + i, y + j);
}

static void strip(uint x, uint y, const strip_t *s) { bitmap(x, y, s->w, s->h, s->stride, s->bits); }
static void centred(uint y, const strip_t *s) { strip((400 - s->w) / 2, y, s); }

static void text(uint x, uint y, const font_t *f, const char *t) {
    for (; *t; t++, x += f->w) if (*t >= 32 && *t < 127) bitmap(x, y, f->w, f->h, f->stride, f->bits + (*t - 32) * f->h * f->stride);
}

static const strip_t *const name[N_SRC] = {[SRC_M] = &t_src_m, [SRC_B] = &t_src_b, [SRC_C] = &t_src_c, [SRC_A] = &t_src_a};
static const char letter[N_SRC] = {[SRC_M] = 'M', [SRC_B] = 'B', [SRC_C] = 'C', [SRC_A] = 'A'};

static void head(const strip_t *left, const strip_t *right) {
    strip(6, 2, left);
    if (right) strip(394 - right->w, 2, right);
    box(0, 22, 400, 1);
}

void ui_warning(void) {
    clear();
    box(0, 0, 400, 10);
    box(0, 230, 400, 10);
    centred(26, &t_warn);
    centred(72, &t_warn_1);
    centred(108, &t_warn_2);
    centred(130, &t_warn_3);
    static const char url[] = "github.com/dacapo1142/trust-no-raccoon";
    text((400 - (sizeof url - 1) * font_hex.w) / 2, 160, &font_hex, url);
    centred(196, &t_warn_ok);
}

void ui_start(bool rebooted) {
    clear();
    centred(18, &t_logo);
    centred(142, &t_start);
    centred(182, &t_start_b);
    centred(212, rebooted ? &t_rebooted : &t_start_v);
}

void ui_broken(const char *what) {
    clear();
    centred(90, &t_broken);
    text(6, 130, &font_word, what);
}

static void sources(const report_t *r, uint y, uint step) {
    static const strip_t *const st[] = {&t_wait, &t_busy, &t_pass, &t_fail};
    for (uint i = 0; i < N_SRC; i++, y += step) {
        char l[2] = {letter[i], 0};
        text(60, y + 1, &font_word, l);
        strip(90, y, name[i]);
        strip(260, y, st[r->state[i]]);
    }
}

void ui_collect(const report_t *r) {
    clear();
    centred(12, &t_collect);
    sources(r, 48, 30);
    box(48, BAR_Y, 304, 1); box(48, BAR_Y + BAR_H - 1, 304, 1);
    box(48, BAR_Y, 1, BAR_H); box(351, BAR_Y, 1, BAR_H);
    centred(206, &t_hands);
}

void ui_progress(uint done, uint of) { box(50, BAR_Y + 2, 300 * done / of, BAR_H - 4); }

void ui_words(const uint16_t index[24]) {
    char t[16];
    clear();
    head(&t_words, &t_words_keys);
    for (uint i = 0; i < 24; i++) {             // down the columns, eight to each
        snprintf(t, sizeof t, "%2u %s", i + 1, bip39_word(index[i]));
        text(6 + 133 * (i / 8), 28 + 26 * (i % 8), &font_word, t);
    }
    wipe(t, sizeof t);
}

void ui_qr(const uint16_t index[24]) {          // 6 pixels, 0.88 mm, to a module, with more than the four white ones it needs
    uint32_t row[QR_N];
    clear();
    seed_qr(index, row);
    for (uint y = 0; y < QR_N; y++) for (uint x = 0; x < QR_N; x++) if (row[y] >> x & 1) box(33 + 6 * x, 33 + 6 * y, 6, 6);
    wipe(row, sizeof row);
    static const strip_t *const side[] = {&t_qr, &t_qr_1, &t_qr_2, &t_qr_3, &t_qr_4, &t_next, &t_clear};
    static const uint8_t at[] = {28, 66, 86, 114, 134, 172, 192};
    for (uint i = 0; i < sizeof at; i++) strip(238, at[i], side[i]);
}

static void hex_lines(uint y, char mark, const uint8_t *p) {
    char l[2] = {mark, 0}, t[37];
    text(6, y, &font_hex, l);
    for (uint half = 0; half < 2; half++) {
        uint n = 0;
        for (uint i = 0; i < 16; i++) {
            uint8_t b = p[16 * half + i];
            t[n++] = "0123456789abcdef"[b >> 4];
            t[n++] = "0123456789abcdef"[b & 15];
            if (i % 4 == 3 && i < 15) t[n++] = ' ';
        }
        t[n] = 0;
        text(30, y + 19 * half, &font_hex, t);
    }
    wipe(t, sizeof t);
}

void ui_proof(uint8_t k[N_SRC][32], const uint8_t seed[32]) {
    clear();
    head(&t_proof, &t_words_keys);
    static const uint8_t order[N_SRC] = {SRC_A, SRC_B, SRC_C, SRC_M};
    for (uint i = 0; i < N_SRC; i++) hex_lines(25 + 42 * i, letter[order[i]], k[order[i]]);
    box(0, 25 + 42 * 4 - 1, 400, 1);
    hex_lines(25 + 42 * 4 + 2, '=', seed);
}

static void values(const report_t *r, uint y, uint step) {
    char t[24];
    const strip_t *const s[5] = {&t_v_a, &t_v_b, &t_v_c, &t_v_m, &t_v_hv};
    for (uint i = 0; i < 5; i++, y += step) {
        switch (i) {
            case 0: snprintf(t, sizeof t, "%.0f, %.1f mV", r->a.sd_mv, r->a.off_mv); break;
            case 1: snprintf(t, sizeof t, "%.3f", r->b.entropy); break;
            case 2: snprintf(t, sizeof t, "%.2f kHz, %.2f ns", r->c.khz, r->c.jitter_ns); break;
            case 3: snprintf(t, sizeof t, "%u, %u", r->m_bits, r->m_retries); break;
            default: snprintf(t, sizeof t, "%.1f, %.1f V", r->vhv, r->vsys);
        }
        strip(6, y, s[i]);
        text(218, y, &font_hex, t);
    }
}

void ui_values(const report_t *r) {
    clear();
    head(&t_values, &t_words_keys);
    values(r, 44, 36);
}

void ui_failed(const report_t *r) {
    clear();
    centred(4, &t_failed);
    sources(r, 28, 24);
    values(r, 128, 17);
    centred(219, &t_retry);
}
