// SeedQR (github.com/SeedSigner/seedsigner, docs/seed_qr): the numbers of the words, counted from 0, four digits each,
// one after the other: 96 digits, as a QR code in numeric mode (ISO/IEC 18004). They fit version 3 at error correction
// level M: 44 bytes of data and 26 of Reed-Solomon code in one block. Everything here is fixed to that one size.
#include <string.h>
#ifdef HOST_TEST
typedef unsigned int uint;
#else
#include "pico.h"
#endif
#include "qr.h"

enum { N = QR_N, DATA = 44, ECC = 26 };

static uint8_t times(uint8_t a, uint8_t b) {    // in GF(256) with x^8 + x^4 + x^3 + x^2 + 1
    uint r = 0;
    for (int i = 7; i >= 0; i--) r = (r << 1 ^ (r >> 7) * 0x11d) ^ (b >> i & 1) * a;
    return r;
}

static void codewords(const uint16_t index[24], uint8_t c[DATA + ECC]) {
    uint at = 0;
#define PUT(v, bits) for (int k = (bits) - 1; k >= 0; k--, at++) c[at / 8] |= ((v) >> k & 1) << (7 - at % 8)
    memset(c, 0, DATA + ECC);
    PUT(1, 4);                                  // numeric mode
    PUT(96, 10);                                // digits
    for (uint i = 0; i < 96; i += 3) {          // three digits make ten bits
        static const uint16_t ten[4] = {1000, 100, 10, 1};
        uint v = 0;
        for (uint j = i; j < i + 3; j++) v = 10 * v + index[j / 4] / ten[j % 4] % 10;
        PUT(v, 10);
    }
    c[DATA - 1] = 0xec;                         // 334 bits, 4 of end mark, 6 to fill the byte: 43 bytes, and one of padding
#undef PUT
    uint8_t g[ECC] = {[ECC - 1] = 1}, root = 1; // the product of (x - 2^i), highest power first, without its leading 1
    for (uint i = 0; i < ECC; i++, root = times(root, 2))
        for (uint j = 0; j < ECC; j++) g[j] = times(g[j], root) ^ (j + 1 < ECC ? g[j + 1] : 0);
    uint8_t *e = c + DATA;                      // the remainder of the data divided by it
    for (uint i = 0; i < DATA; i++) {
        uint8_t f = c[i] ^ e[0];
        for (uint j = 0; j < ECC; j++) e[j] = (j + 1 < ECC ? e[j + 1] : 0) ^ times(g[j], f);
    }
}

static bool fixed(uint x, uint y) {             // not data: corners with the format bits, the dotted lines, the small square
    return (x < 9 && y < 9) || (x < 9 && y >= N - 8) || (x >= N - 8 && y < 9) || x == 6 || y == 6 || (x - 20 < 5 && y - 20 < 5);
}

static uint ring(int x, int y, int cx, int cy) { // distance from a centre, in squares
    int dx = x < cx ? cx - x : x - cx, dy = y < cy ? cy - y : y - cy;
    return dx > dy ? dx : dy;
}

static bool pattern(uint x, uint y) {
    uint d = ring(x, y, 3, 3), e = ring(x, y, N - 4, 3), f = ring(x, y, 3, N - 4), s = ring(x, y, 22, 22);
    if (e < d) d = e;
    if (f < d) d = f;
    if (d <= 4) return d != 2 && d != 4;
    if (s <= 2) return s != 1;
    return (x == 6 || y == 6) && (x + y) % 2 == 0;
}

static bool mask(uint how, uint x, uint y) {
    switch (how) {
        case 0: return (x + y) % 2 == 0;
        case 1: return y % 2 == 0;
        case 2: return x % 3 == 0;
        case 3: return (x + y) % 3 == 0;
        case 4: return (x / 3 + y / 2) % 2 == 0;
        case 5: return x * y % 2 + x * y % 3 == 0;
        case 6: return (x * y % 2 + x * y % 3) % 2 == 0;
        default: return ((x + y) % 2 + x * y % 3) % 2 == 0;
    }
}

static void draw(const uint8_t c[DATA + ECC], uint how, uint32_t row[N]) {
    memset(row, 0, N * sizeof *row);
    for (uint y = 0; y < N; y++) for (uint x = 0; x < N; x++) if (fixed(x, y) && pattern(x, y)) row[y] |= 1u << x;
    uint at = 0;                                // the data: pairs of columns from the right, up and down by turns
    bool up = true;
    for (int right = N - 1; right > 0; right -= 2, up = !up) {
        if (right == 6) right--;
        for (uint i = 0; i < N; i++) for (uint k = 0; k < 2; k++) {
            uint x = right - k, y = up ? N - 1 - i : i;
            if (fixed(x, y)) continue;
            uint bit = at < 8 * (DATA + ECC) ? c[at / 8] >> (7 - at % 8) & 1 : 0;
            at++;
            if (bit ^ mask(how, x, y)) row[y] |= 1u << x;
        }
    }
    uint f = how, r = how;                      // level M is 00, then the mask; ten check bits; both twice, around the corners
    for (uint i = 0; i < 10; i++) r = r << 1 ^ (r >> 9) * 0x537;
    f = (f << 10 | r) ^ 0x5412;
    for (uint i = 0; i < 15; i++) {
        if (!(f >> i & 1)) continue;
        if (i < 8) row[i < 6 ? i : i + 1] |= 1u << 8; else row[8] |= 1u << (i == 8 ? 7 : 14 - i);
        if (i < 8) row[8] |= 1u << (N - 1 - i); else row[N - 15 + i] |= 1u << 8;
    }
    row[N - 8] |= 1u << 8;
}

static uint penalty(const uint32_t row[N]) {    // how hard to read, by the standard's four rules; any mask can be read
    uint p = 0, black = 0;
    for (uint turn = 0; turn < 2; turn++) for (uint a = 0; a < N; a++) {
        uint run = 0, last = 2, seen = 0;       // seen: the last eleven modules
        for (uint b = 0; b < N; b++) {
            uint m = turn ? row[b] >> a & 1 : row[a] >> b & 1;
            run = m == last ? run + 1 : 1;
            last = m;
            if (run == 5) p += 3; else if (run > 5) p++;
            seen = (seen << 1 | m) & 0x7ff;
            if (b >= 10 && (seen == 0x5d0 || seen == 0x05d)) p += 40;
            if (!turn) black += m;
        }
    }
    for (uint y = 0; y + 1 < N; y++) for (uint x = 0; x + 1 < N; x++) {
        uint q = (row[y] >> x & 3) + (row[y + 1] >> x & 3);
        if ((q == 0 || q == 6) && (row[y] >> x & 3) == (row[y + 1] >> x & 3)) p += 3;
    }
    int off = 20 * (int)black - 10 * N * N;      // 10 for every full 5 % away from half black
    return p + 10 * ((off < 0 ? -off : off) / (N * N));
}

void seed_qr(const uint16_t index[24], uint32_t row[QR_N]) {
    uint8_t c[DATA + ECC];
    uint best = 0, least = ~0u;
    codewords(index, c);
    for (uint how = 0; how < 8; how++) {
        draw(c, how, row);
        uint p = penalty(row);
        if (p < least) { least = p; best = how; }
    }
    draw(c, best, row);
    wipe(c, sizeof c);
}
