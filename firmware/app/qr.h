// The 24 words as a QR code in the open SeedQR format, for signing devices with a camera. test_qr.py reads it back.
#ifndef QR_H
#define QR_H
#include "core.h"
enum { QR_N = 29 };                             // modules on a side: version 3
void seed_qr(const uint16_t index[24], uint32_t row[QR_N]);     // 1 = black; bit x of row[y], x from the left
#endif
