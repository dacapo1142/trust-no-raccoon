// Second power-up test of the host PoC: the high voltage (TPS61040, designed for 16.3 V) and TRNG A.
// Like stage 1 it runs from RAM and never touches the flash; the display's 5 V stays off.
//
// What keeps the high voltage safe:
//   - hv_start() and hv_pulse() are the only places that raise GPIO13. The start goes in steps: 240 us on, 3 ms
//     off, and VHV is read after each. The converter needs 120 to 240 us to begin (measured with p) and then soft
//     starts: 256 cycles at a quarter of its 400 mA, 256 at half (datasheet 6.3.2). So a step puts in a few uJ;
//     it is doubled to 480 us, about 65 uJ at the most, only after one that raised VHV by less than 0.25 V. From
//     16 V that would add about 4 V to 1 uF even with an open feedback divider: 20 V, where the parts take 30.
//     Only a voltage that ten steps of 480 us do not raise, between 14 and 18 V, is let run on.
//   - while it runs, VHV is read between all captures; above the limit it goes off and stays off for the command.
//   - every command ends with it off, and a watchdog resets the chip (all pins low, 100 k pull-down) if the
//     program hangs with it on.
//
//   p  how long the converter takes to begin: single pulses of 30 to 960 us
//   t  trip test: the same start with the limit at 9 V. It has to cut off.
//   h  high voltage: steps of the start, 1 s of running, fall after switching off
//   A  TRNG A with the high voltage on: 65536 samples at 500 kS/s of each tap
//   O  the same with it off and VHV below 6 V
//   e  TRNG C, high voltage on     g  the same with it off
//   f  TRNG B, high voltage on
//   i c d b k u  as in stage 1
#define STAGE2
#include "main.c"
#include "hardware/watchdog.h"

#define LIMIT_V 18.0f
static uint16_t *const smp = (uint16_t *)buf;
static float step_v[400];
static uint16_t step_us[400];
static uint steps;
static bool tripped;

static float vhv(void) {                                       // one reading, 2 us; the channel has to be VHV's
    return adc_read() * (3.3f / 4096) * (253.0f / 33.0f);
}

static void vhv_select(void) {
    adc_run(false);
    adc_fifo_setup(false, false, 0, false, false);
    adc_fifo_drain();
    adc_select_input(1);
    sleep_us(20);
    adc_read();
}

static void hv_off(void) {
    gpio_put(HV_EN, 0);
    watchdog_disable();
}

static bool hv_watch(uint us, float limit, float *lo, float *hi) {   // let it run, reading VHV all the time
    absolute_time_t end = make_timeout_time_us(us);
    vhv_select();
    while (!time_reached(end)) {
        float v = vhv();
        watchdog_update();
        if (v < *lo) *lo = v;
        if (v > *hi) *hi = v;
        if (v > limit) { hv_off(); tripped = true; return false; }
    }
    return true;
}

static bool pin_high;                                          // GPIO13 read back in the middle of the last pulse

static float hv_pulse(uint us, float limit) {                  // returns the highest VHV read in it; ends early above limit
    uint32_t irq = save_and_disable_interrupts(), t0 = time_us_32();
    float top = 0;
    gpio_put(HV_EN, 1);
    while (time_us_32() - t0 < us) {
        float v = vhv();
        if (v > top) top = v;
        if (v > limit) break;
    }
    pin_high = gpio_get(HV_EN);
    gpio_put(HV_EN, 0);
    restore_interrupts(irq);
    return top;
}

// One pulse of each length from rest, doubling until VHV answers: how long the converter takes to begin. A pulse is
// at most twice as long as one that did nothing, so it switches for half its length at the most.
static void probe(void) {
    vhv_select();
    printf("start of each line: pulse in us, GPIO13 read back, highest VHV in the pulse, then VHV every 0.5 ms after it\n");
    for (uint us = 30; us <= 960; us *= 2) {
        static float after[12];
        float v0 = vhv();
        if (v0 > 6.0f) { printf("VHV %.2f V at rest: stopped\n", v0); return; }
        float top = hv_pulse(us, LIMIT_V), peak = 0;
        for (uint i = 0; i < count_of(after); i++) { sleep_us(500); after[i] = vhv(); if (after[i] > peak) peak = after[i]; }
        printf("%4u  %d  %.2f |", us, pin_high, top);
        for (uint i = 0; i < count_of(after); i++) printf(" %.2f", after[i]);
        printf("\n");
        if (peak > v0 + 0.5f || top > v0 + 0.5f) { printf("answered at %u us\n", us); return; }
    }
    printf("no answer up to 960 us\n");
}

static bool hv_start(float limit) {                            // true: regulating, and on
    tripped = false;
    vhv_select();
    float v = vhv();
    if (v > 7.0f) { sleep_ms(1500); v = vhv(); }
    if (v < 3.0f || v > 7.0f) { printf("VHV %.2f V before the start: refused\n", v); return false; }
    watchdog_enable(500, true);
    uint len = 240, at_full = 0;
    float before = v;
    for (steps = 0; steps < count_of(step_v); steps++) {
        step_us[steps] = len;
        at_full = len == 480 ? at_full + 1 : 0;
        if (hv_pulse(len, limit) > limit) { hv_off(); tripped = true; steps++; return false; }
        sleep_ms(3);
        v = 0;
        for (uint i = 0; i < 16; i++) v += vhv() / 16;
        watchdog_update();
        step_v[steps] = v;
        if (v > limit) { hv_off(); tripped = true; steps++; return false; }
        if (v - before < 0.25f && len < 480) len *= 2;
        before = v;
        if (at_full > 10 && v > 14.0f && v - step_v[steps - 10] < 0.15f) {
            steps++;
            gpio_put(HV_EN, 1);
            return true;
        }
    }
    hv_off();
    printf("VHV did not settle between 14 and %.1f V: off\n", limit);
    return false;
}

static void print_steps(void) {
    printf("steps %u:", steps);
    for (uint i = 0; i < steps; i++) printf(" %.2f%s", step_v[i], step_us[i] == 240 ? "" : "'");
    printf("\n");
}

static void hv_run(float limit) {
    static float fall[60];
    float lo = 99, hi = 0, t6 = -1;
    bool ok = hv_start(limit);
    if (ok) ok = hv_watch(20000, limit, &lo, &hi);
    float lo2 = 99, hi2 = 0;
    if (ok) ok = hv_watch(1000000, limit, &lo2, &hi2);
    double m = 0, q = 0; uint n = 0;
    if (ok) {
        for (; n < 50000; n++) { float v = vhv(); m += v; q += v * v; if (!(n & 255)) watchdog_update(); }
    }
    hv_off();
    absolute_time_t t0 = get_absolute_time();
    vhv_select();
    for (uint i = 0; i < count_of(fall); i++) {
        fall[i] = vhv();
        while (absolute_time_diff_us(t0, get_absolute_time()) < (i + 1) * 50000) {
            if (t6 < 0 && vhv() < 6.0f) t6 = absolute_time_diff_us(t0, get_absolute_time()) / 1e6f;
        }
    }
    print_steps();
    printf("result %s, enable now %u\n", tripped ? "TRIPPED" : ok ? "regulating" : "not started", gpio_get(HV_EN));
    if (n) printf("first 20 ms %.2f to %.2f V; next 1 s %.2f to %.2f V; mean %.3f V, sd %.1f mV\n", lo, hi, lo2, hi2, m / n, 1000 * sqrt(fmax(0, q / n - m / n * (m / n))));
    printf("after switching off, every 50 ms:");
    for (uint i = 0; i < count_of(fall); i++) printf(" %.2f", fall[i]);
    printf("\nbelow 6 V after %.2f s\n", t6);
}

static void adc_capture(uint ch, uint16_t *to, uint n) {       // free running, 500 kS/s
    adc_run(false);
    adc_select_input(ch);
    adc_fifo_setup(true, true, 1, false, false);
    adc_fifo_drain();
    adc_set_clkdiv(0);
    int d = dma_claim_unused_channel(true);
    dma_channel_config c = dma_channel_get_default_config(d);
    channel_config_set_transfer_data_size(&c, DMA_SIZE_16);
    channel_config_set_read_increment(&c, false);
    channel_config_set_write_increment(&c, true);
    channel_config_set_dreq(&c, DREQ_ADC);
    dma_channel_configure(d, &c, to, &adc_hw->fifo, n, true);
    adc_run(true);
    dma_channel_wait_for_finish_blocking(d);
    adc_run(false);
    dma_channel_unclaim(d);
    adc_fifo_setup(false, false, 0, false, false);
    adc_fifo_drain();
}

static void trng_a(bool on) {
    enum { N = 65536, CHUNK = 16384 };                         // VHV is read between the chunks of 33 ms
    float lo = 99, hi = 0, v = 0;
    bool ok = true;
    if (on) {
        ok = hv_start(LIMIT_V) && hv_watch(400000, LIMIT_V, &lo, &hi);
    } else {
        vhv_select();
        for (uint i = 0; i < 100 && (v = vhv()) > 6.0f; i++) sleep_ms(50);
        ok = v < 6.0f;
        lo = hi = v;
        sleep_ms(300);
    }
    uint32_t over = adc_hw->fcs & ADC_FCS_OVER_BITS;
    for (uint k = 0; ok && k < 2 * N / CHUNK; k++) {
        adc_capture(k < N / CHUNK ? 0 : 3, smp + k * CHUNK, CHUNK);
        if (on) ok = hv_watch(100, LIMIT_V, &lo, &hi);
    }
    if (on) hv_off();
    printf("trnga %s ok %d VHV %.2f to %.2f V rate 500000 chunk %u enable now %u over %lu\n", on ? "on" : "off", ok, lo, hi, CHUNK, gpio_get(HV_EN), (unsigned long)over);
    if (!ok) return;
    for (uint t = 0; t < 2; t++) {
        printf("tap %s\n", t ? "x11" : "x121");
        for (uint i = 0; i < N; i++) printf("%03x%s", smp[t * N + i] & 0xfff, (i + 1) % 32 ? "" : "\n");
    }
}

static float run_lo, run_hi;
static bool run_on;

static void watch_one(void) {                                  // while a capture of TRNG B or C runs
    float v = vhv();
    watchdog_update();
    if (v < run_lo) run_lo = v;
    if (v > run_hi) run_hi = v;
    if (run_on && v > LIMIT_V) { hv_off(); run_on = false; tripped = true; }
}

static void with_hv(bool on, void (*f)(void)) {                // on or off, the converter's enable is the only difference
    float lo = 99, hi = 0;
    run_lo = 99; run_hi = 0;
    if (on && !(hv_start(LIMIT_V) && hv_watch(400000, LIMIT_V, &lo, &hi))) { hv_off(); printf("high voltage not on\n"); return; }
    if (!on) for (uint i = 0; i < 60; i++) { vhv_select(); if (vhv() < 6.0f) break; sleep_ms(50); }
    vhv_select();
    run_on = on;
    while_filling = watch_one;
    after_filling = hv_off;
    f();
    while_filling = after_filling = NULL;
    hv_off();
    printf("during the capture: high voltage %s, VHV %.2f to %.2f V, tripped %d\n", on ? "on" : "off", run_lo, run_hi, tripped);
}

static void just_c(void) { trng_c(false); }

int main(void) {
    setup();
    printf("%s", watchdog_caused_reboot() ? "started by the watchdog\n" : "");
    for (;;) {
        int c = getchar_timeout_us(100000);
        if (c < 0 || c == '\n' || c == '\r') continue;
        switch (c) {
            case 'p': probe(); break;
            case 't': hv_run(9.0f); break;
            case 'h': hv_run(LIMIT_V); break;
            case 'A': trng_a(true); break;
            case 'O': trng_a(false); break;
            case 'e': with_hv(true, just_c); break;
            case 'g': with_hv(false, just_c); break;
            case 'f': with_hv(true, trng_b); break;
            case 'i': info(); break;
            case 'c': trng_c(false); break;
            case 'd': trng_c(true); break;
            case 'b': trng_b(); break;
            case 'k': buttons(); break;
            case 'u': printf("END\n"); stdio_flush(); sleep_ms(100); reset_usb_boot(0, 0); break;
            default: printf("commands: p t h A O e g f i c d b k u\n");
        }
        gpio_put(HV_EN, 0);
        printf("END\n");
        stdio_flush();
    }
}
