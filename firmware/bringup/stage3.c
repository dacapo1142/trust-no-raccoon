// Third power-up test of the host PoC: the display LS027B7DH01 on J5 and its 5 V (TPS60150). RAM only; the high
// voltage stays off. Sequence and format: Sharp LCP-2110015A, 6-2 to 6-6.
//
//   button A  off: 5 V on, display on, first picture. on: next picture       button B  display and 5 V off
//   n  next picture (and on)    x  off     s  state
//   p  5 V alone for 20 ms, with VSYS before and during (a short would pull it down)     i u  as in stage 1
//
// Off by itself after ten minutes. While the 5 V is off all five signals are held low, and a watchdog resets the
// chip if the program hangs with it on: a picture without EXTCOMIN toggling would leave DC on the liquid crystal.
#define STAGE2
#include "main.c"
#include "hardware/spi.h"
#include "hardware/watchdog.h"
#include "images.h"

enum { SCS = 17, SCLK = 18, SI = 19, EXTCOMIN = 20, DISP = 21, ON_MS = 600000 };
static absolute_time_t off_at;
static repeating_timer_t com_timer;
static bool on;
static int shown = -1;
static uint n_a, n_b, n_auto, n_com;

static void rail(bool x) {                                     // the only place that raises GPIO16
    if (x) watchdog_enable(2000, true);
    gpio_put(LCD5V_EN, x);
    if (!x) watchdog_disable();
}

static bool com(repeating_timer_t *t) {                        // 2 Hz: the panel inverts at every rising edge, COM 1 Hz
    gpio_put(EXTCOMIN, !gpio_get_out_level(EXTCOMIN));
    n_com++;
    return true;
}

static void send(const uint8_t *p, uint n) { spi_write_blocking(spi0, p, n); }

static void frame(bool start) {                                // SCS is active high; setup 3 us, hold 1 us, low 1 us at least
    if (start) { sleep_us(5); gpio_put(SCS, 1); sleep_us(5); }
    else { sleep_us(5); gpio_put(SCS, 0); sleep_us(5); }
}

static void clear(void) {                                      // M2: every pixel white
    static const uint8_t c[2] = { 0x20, 0 };                   // M0 M1 M2 go out first; the SPI sends the top bit first
    frame(true); send(c, 2); frame(false);
}

static void show(uint pic) {
    static const uint8_t mode = 0x80, zero = 0;                // M0: write
    frame(true);
    send(&mode, 1);
    for (uint y = 0; y < 240; y++) {
        uint8_t line = 0;                                      // address 1 to 240, its lowest bit first
        for (uint k = 0; k < 8; k++) if ((y + 1) >> k & 1) line |= 0x80 >> k;
        send(&line, 1); send(image[pic][y], 50); send(&zero, 1);
    }
    send(&zero, 1);
    frame(false);
    shown = pic;
}

static void display_on(void) {
    rail(true);
    sleep_ms(10);
    spi_init(spi0, 1000000);                                   // 1 MHz is the typical figure, 2 MHz the limit
    gpio_set_function(SCLK, GPIO_FUNC_SPI);
    gpio_set_function(SI, GPIO_FUNC_SPI);
    clear(); sleep_ms(60);                                     // T2: one frame, 50 ms
    gpio_put(DISP, 1); sleep_us(100);                          // T3
    add_repeating_timer_ms(-250, com, NULL, &com_timer); sleep_us(100);
    on = true;
    off_at = make_timeout_time_ms(ON_MS);
}

static void display_off(void) {
    if (on) {
        clear(); sleep_ms(60);                                 // T5
        cancel_repeating_timer(&com_timer);
        gpio_put(EXTCOMIN, 0);
        gpio_put(DISP, 0); sleep_ms(60);                       // T6
    }
    for (uint p = LCD_FIRST; p <= LCD_LAST; p++) out_low(p);   // before the supply goes
    rail(false);
    on = false; shown = -1;
}

static void next(void) {
    if (!on) display_on();
    show((shown + 1) % N_IMAGES);
    off_at = make_timeout_time_ms(ON_MS);
}

static void rails(const char *when) {
    double m, s, a; uint lo, hi, l2, h2;
    adc_stat(2, 200, 20, &m, &s, &lo, &hi);
    adc_stat(3, 200, 20, &a, &s, &l2, &h2);
    printf("%-7s VSYS %.3f V (lowest %.3f), half of 3V3A %.4f of the ADC's 3.3 V, enable %u\n", when, m * 3.3 / 4096 * 2, lo * 3.3 / 4096 * 2, a / 4096, gpio_get(LCD5V_EN));
}

static void state(void) {
    printf("display %s, picture %d %s, A pressed %u, B pressed %u, off by itself %u, EXTCOMIN edges %u, HV_EN %u\n", on ? "ON" : "off", shown, shown < 0 ? "-" : image_name[shown], n_a, n_b, n_auto, n_com, gpio_get(HV_EN));
    rails(on ? "on" : "off");
}

int main(void) {
    setup();
    bool a0 = true, b0 = true;
    for (;;) {
        bool a = gpio_get(BTN_A), b = gpio_get(BTN_B);
        if (!a && a0 && b) { n_a++; next(); }
        if (!b && b0) { n_b++; display_off(); }
        if (on && time_reached(off_at)) { display_off(); n_auto++; }
        a0 = a; b0 = b;
        if (on) watchdog_update();
        int c = getchar_timeout_us(20000);
        if (c < 0 || c == '\n' || c == '\r') continue;
        switch (c) {
            case 'p': display_off(); rails("before"); rail(true); sleep_ms(5); rails("during"); rail(false); sleep_ms(50); rails("after"); break;
            case 'n': next(); state(); break;
            case 'x': display_off(); state(); break;
            case 's': state(); break;
            case 'i': display_off(); info(); break;
            case 'u': display_off(); printf("END\n"); stdio_flush(); sleep_ms(100); reset_usb_boot(0, 0); break;
            default: printf("commands: n x s p i u, buttons A (on, next) and B (off)\n");
        }
        printf("END\n");
        stdio_flush();
    }
}
