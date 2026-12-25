// The pages, drawn into a picture of 400 x 240 in RAM. No hardware here: test_ui.py draws the same pages on a computer.
#ifndef UI_H
#define UI_H
#include "core.h"
extern uint8_t fb[240][50];                     // 1 = white, the first bit is the left pixel, as the display wants it

enum { WAITING, BUSY, PASSED, FAILED };
typedef struct {
    uint8_t state[N_SRC];
    health_a_t a; health_b_t b; health_c_t c;
    uint m_bits, m_retries;
    float vhv, vsys;
} report_t;

void ui_warning(void);
void ui_start(bool rebooted);
void ui_broken(const char *what);
void ui_collect(const report_t *r);
void ui_progress(uint done, uint of);           // only the bar, rows BAR_Y to BAR_Y + BAR_H - 1
void ui_words(const uint16_t index[24]);
void ui_qr(const uint16_t index[24]);
void ui_proof(uint8_t k[N_SRC][32], const uint8_t seed[32]);
void ui_values(const report_t *r);
void ui_failed(const report_t *r);
enum { BAR_Y = 178, BAR_H = 14 };
#endif
