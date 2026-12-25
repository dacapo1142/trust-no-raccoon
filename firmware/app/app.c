// The firmware of the seed-trng host: collects four sources of noise, tests them, and shows 24 BIP39 words.
//
//   - Runs from flash when the board gets its power from the PWR inlet. It contains no USB, no serial port and nothing
//     that writes the flash or the OTP. (test build, TEST_USB: from RAM over the FW port, with USB; see test_board.py.)
//   - Nothing secret outlives the pages it is shown on: button B held for two seconds, or a new start, clears it.
//   - If any source fails its health test there are no words at all.
//
// Sources, one after the other: M the chip's own TRNG, B the loop of op-amps (GPIO6-9), C the oscillator's jitter
// (GPIO10, 51 s, with B and the high voltage off), A avalanche noise (ADC3, needs 16 V, GPIO13).
#include <math.h>
#include <string.h>
#include "hardware/adc.h"
#include "hardware/clocks.h"
#include "hardware/dma.h"
#include "hardware/pio.h"
#include "hardware/spi.h"
#include "hardware/structs/trng.h"
#include "hardware/sync.h"
#include "hardware/watchdog.h"
#include "pico/stdlib.h"
#include "core.h"
#include "ui.h"
#include "bringup.pio.h"
#ifdef TEST_USB
#include <stdio.h>
#include "pico/bootrom.h"
#include "pico/stdio_usb.h"
static uint faults;                                             // a bit for each source that is to look broken; N_SRC: C stops 3 s early
#define FAULT(s) (faults >> (s) & 1)
#else
#define FAULT(s) 0
#endif

enum { SW1_EN = 6, SW2_EN = 7, CMP1 = 8, CMP2 = 9, OSC = 10, POGO = 12, HV_EN = 13, BTN_A = 14, BTN_B = 15,
       LCD5V_EN = 16, SCS = 17, SCLK = 18, SI = 19, EXTCOMIN = 20, DISP = 21 };
#define HV_LIMIT 18.0f

// You have found it. The released firmware starts with a page that tells people not to trust it. If you got here by
// reading the code, set this to 1 and build your own; if you only searched for the switch, the page was meant for you.
#ifndef I_READ_THE_SOURCE
#define I_READ_THE_SOURCE 0
#endif

#ifndef RAW_BYTES
#define RAW_BYTES (192 * 1024)                                  // the raw data of one source at a time
#endif
#define RING_WORDS 8192                                         // 1.7 ms of the oscillator
static union { uint32_t w[RAW_BYTES / 4]; uint16_t h[RAW_BYTES / 2]; } raw;
static uint32_t ring[RING_WORDS] __attribute__((aligned(RING_WORDS * 4)));
static uint8_t key[N_SRC][32], seed[32];
static uint16_t words[24];
static report_t rep;
static c_state_t cs;

// ---- pins, time ----
static void out_low(uint pin) {
    gpio_init(pin);
    gpio_put(pin, 0);
    gpio_set_dir(pin, GPIO_OUT);
}

static void as_input(uint pin, bool up) {
    gpio_init(pin);
    gpio_set_pulls(pin, up, false);
}

static void nap(uint ms) {                                      // sleep, and keep the watchdog quiet
    absolute_time_t end = make_timeout_time_ms(ms);
    do { watchdog_update(); sleep_us(500); } while (!time_reached(end));
}

// ---- display: Sharp LS027B7DH01, sequence of LCP-2110015A 6-2 to 6-6 ----
static repeating_timer_t com_timer;
static bool lit;

static bool com(repeating_timer_t *t) {                         // 2 Hz; without it DC builds up on the liquid crystal
    (void)t;
    gpio_put(EXTCOMIN, !gpio_get_out_level(EXTCOMIN));
    return true;
}

static void frame(bool start) {                                 // SCS is active high
    sleep_us(5);
    gpio_put(SCS, start);
    sleep_us(5);
}

static void show_rows(uint y0, uint n) {
    static const uint8_t mode = 0x80, zero = 0;
    if (!lit) return;
    frame(true);
    spi_write_blocking(spi0, &mode, 1);
    for (uint y = y0; y < y0 + n; y++) {
        uint8_t line = 0;                                       // rows count from 1, lowest bit first
        for (uint k = 0; k < 8; k++) if ((y + 1) >> k & 1) line |= 0x80 >> k;
        spi_write_blocking(spi0, &line, 1);
        spi_write_blocking(spi0, fb[y], 50);
        spi_write_blocking(spi0, &zero, 1);
    }
    spi_write_blocking(spi0, &zero, 1);
    frame(false);
    watchdog_update();
}

static void show(void) { show_rows(0, 240); }

static void lcd_clear(void) {
    static const uint8_t c[2] = {0x20, 0};
    frame(true);
    spi_write_blocking(spi0, c, 2);
    frame(false);
}

static void display_on(void) {
    if (lit) return;
    gpio_put(LCD5V_EN, 1);                                      // the supply first, then the signals
    nap(10);
    spi_init(spi0, 1000000);
    gpio_set_function(SCLK, GPIO_FUNC_SPI);
    gpio_set_function(SI, GPIO_FUNC_SPI);
    lcd_clear();
    nap(60);
    gpio_set_drive_strength(DISP, GPIO_DRIVE_STRENGTH_12MA);    // 560 pF within 50 ns
    gpio_put(DISP, 1);
    sleep_us(100);
    add_repeating_timer_ms(-250, com, NULL, &com_timer);
    lit = true;
}

static void display_off(void) {
    if (lit) {
        lcd_clear();
        nap(60);
        cancel_repeating_timer(&com_timer);
        gpio_put(EXTCOMIN, 0);
        gpio_put(DISP, 0);
        nap(60);
    }
    for (uint p = SCS; p <= DISP; p++) out_low(p);              // the signals first, then the supply
    gpio_put(LCD5V_EN, 0);
    lit = false;
}

// ---- ADC and the high voltage. The start in steps is the one of ../bringup/stage2.c, tested there ----
static float volts(uint ch, float scale) {                      // settled and averaged; the dividers are high-ohmic
    adc_run(false);
    adc_fifo_setup(false, false, 0, false, false);
    adc_fifo_drain();
    adc_select_input(ch);
    sleep_us(200);
    float v = 0;
    adc_read();
    for (uint i = 0; i < 64; i++) { sleep_us(100); v += adc_read(); }
    return v / 64 * (3.3f / 4096) * scale;
}

static void vhv_select(void) {
    adc_run(false);
    adc_fifo_setup(false, false, 0, false, false);
    adc_fifo_drain();
    adc_select_input(1);
    sleep_us(20);
    adc_read();
}

static float vhv(void) { return adc_read() * (3.3f / 4096) * (253.0f / 33.0f); }

static void hv_off(void) { gpio_put(HV_EN, 0); }

static bool hv_watch(uint us) {                                 // let it run, reading it all the time
    absolute_time_t end = make_timeout_time_us(us);
    vhv_select();
    while (!time_reached(end)) {
        watchdog_update();
        if (vhv() > HV_LIMIT) { hv_off(); return false; }
    }
    return true;
}

static float hv_pulse(uint us) {
    uint32_t irq = save_and_disable_interrupts(), t0 = time_us_32();
    float top = 0;
    gpio_put(HV_EN, 1);
    while (time_us_32() - t0 < us) {
        float v = vhv();
        if (v > top) top = v;
        if (v > HV_LIMIT) break;
    }
    gpio_put(HV_EN, 0);
    restore_interrupts(irq);
    return top;
}

// Pulses of 240 us, or 480 after one that did nothing: a few uJ each, so that a fault shows before the voltage gets far.
// It stays on only once pulses no longer raise it, between 14 V and the limit.
static bool hv_start(void) {
    static float step[400];
    uint len = 240, at_full = 0;
    vhv_select();
    float v = vhv(), before;
    for (uint i = 0; i < 30 && v > 6.0f; i++) { nap(100); v = vhv(); }
    if (v < 3.0f || v > 6.0f) return false;
    before = v;
    for (uint k = 0; k < count_of(step); k++) {
        watchdog_update();
        at_full = len == 480 ? at_full + 1 : 0;
        if (hv_pulse(len) > HV_LIMIT) return false;
        sleep_ms(3);
        v = 0;
        for (uint i = 0; i < 16; i++) v += vhv() / 16;
        step[k] = v;
        if (v > HV_LIMIT) return false;
        if (v - before < 0.25f && len < 480) len *= 2;
        before = v;
        if (at_full > 10 && v > 14.0f && v - step[k - 10] < 0.15f) { gpio_put(HV_EN, 1); return true; }
    }
    return false;
}

static bool adc_capture(uint ch, uint16_t *to, uint n) {        // free running, 500 kS/s
    adc_run(false);
    adc_select_input(ch);
    adc_fifo_setup(true, true, 1, false, false);
    adc_fifo_drain();
    adc_hw->fcs |= ADC_FCS_OVER_BITS;                           // write 1 to clear
    adc_set_clkdiv(0);
    int d = dma_claim_unused_channel(true);
    dma_channel_config c = dma_channel_get_default_config(d);
    channel_config_set_transfer_data_size(&c, DMA_SIZE_16);
    channel_config_set_read_increment(&c, false);
    channel_config_set_write_increment(&c, true);
    channel_config_set_dreq(&c, DREQ_ADC);
    dma_channel_configure(d, &c, to, &adc_hw->fifo, n, true);
    adc_run(true);
    absolute_time_t end = make_timeout_time_ms(n / 500 + 20);
    while (dma_channel_is_busy(d) && !time_reached(end)) tight_loop_contents();
    bool ok = !dma_channel_is_busy(d) && !(adc_hw->fcs & ADC_FCS_OVER_BITS);
    adc_run(false);
    dma_channel_abort(d);
    dma_channel_unclaim(d);
    adc_fifo_setup(false, false, 0, false, false);
    adc_fifo_drain();
    watchdog_update();
    return ok;
}

// ---- the four sources: each leaves its raw data in raw, its size in *n, and says whether it is healthy ----
static bool collect_m(size_t *n) {
    // Every test of the block stays on, and the sampling interval at its reset value, the longest it is meant for.
    // (The SDK's own get_rand_32() switches the tests off and samples as fast as it can.) Claimed: 1/4 bit a bit.
    enum { BLOCKS = 16 };
    _Static_assert(BLOCKS * 192 / 4 >= WANT_BITS, "M");
    uint got = 0, retries = 0;
    absolute_time_t end = make_timeout_time_ms(20000);
    bool fresh = true;
    while (got < BLOCKS) {
        if (fresh) {
            trng_hw->rnd_source_enable = 0;
            trng_hw->trng_sw_reset = 1;
            sleep_us(10);
            trng_hw->trng_config = 0;
            trng_hw->sample_cnt1 = 0xffff;
            trng_hw->trng_debug_control = 0;
            trng_hw->rng_icr = ~0u;
            trng_hw->rnd_source_enable = 1;
            fresh = false;
        }
        nap(1);
        uint32_t s = trng_hw->rng_isr;
        if (time_reached(end) || retries > 3) break;
        if (s & (TRNG_RNG_ISR_AUTOCORR_ERR_BITS | TRNG_RNG_ISR_CRNGT_ERR_BITS | TRNG_RNG_ISR_VN_ERR_BITS)) { retries++; fresh = true; continue; }
        if (!(s & TRNG_RNG_ISR_EHR_VALID_BITS)) continue;
        for (uint i = 0; i < 6; i++) raw.w[6 * got + i] = trng_hw->ehr_data[i];     // reading the last one starts the next
        trng_hw->rng_icr = TRNG_RNG_ISR_EHR_VALID_BITS;
        if (got && !memcmp(&raw.w[6 * got], &raw.w[6 * (got - 1)], 24)) { retries++; fresh = true; continue; }
        got++;
    }
    trng_hw->rnd_source_enable = 0;
    trng_hw->trng_sw_reset = 1;
    *n = got * 24;
    rep.m_bits = got * 192;
    rep.m_retries = retries;
    return got == BLOCKS;
}

static bool collect_b(size_t *n) {
    // 1.44 s: 262144 bits that count. Claimed: 1/4 bit each; SP 800-90B's estimators give 0.39 (../entropy).
    enum { WORDS = 16 * 1024 };
    _Static_assert(WORDS * 16 / 4 >= WANT_BITS, "B");
    PIO pio = pio1;
    int sm = pio_claim_unused_sm(pio, true), ch = dma_claim_unused_channel(true);
    uint off = pio_add_program(pio, &trngb_program);
    pio_sm_config c = trngb_program_get_default_config(off);
    sm_config_set_in_pin_base(&c, FAULT(SRC_B) ? SW1_EN : CMP1);
    sm_config_set_sideset_pin_base(&c, SW1_EN);
    sm_config_set_clkdiv(&c, clock_get_hz(clk_sys) / 2e6f);
    sm_config_set_fifo_join(&c, PIO_FIFO_JOIN_RX);
    pio_sm_set_pins_with_mask(pio, sm, 0, 3u << SW1_EN);        // both switches open before the pins change hands
    pio_sm_set_pindirs_with_mask(pio, sm, 3u << SW1_EN, 3u << SW1_EN);
    pio_gpio_init(pio, SW1_EN);
    pio_gpio_init(pio, SW2_EN);
    pio_sm_init(pio, sm, off, &c);
    dma_channel_config d = dma_channel_get_default_config(ch);
    channel_config_set_read_increment(&d, false);
    channel_config_set_write_increment(&d, true);
    channel_config_set_dreq(&d, pio_get_dreq(pio, sm, false));
    dma_channel_configure(ch, &d, raw.w, &pio->rxf[sm], WORDS + 16, true);          // 16 words to settle, see below
    pio_sm_set_enabled(pio, sm, true);
    absolute_time_t end = make_timeout_time_ms(3000);
    while (dma_channel_is_busy(ch) && !time_reached(end)) watchdog_update();
    bool ok = !dma_channel_is_busy(ch);
    pio_sm_set_enabled(pio, sm, false);
    out_low(SW1_EN);
    out_low(SW2_EN);
    dma_channel_abort(ch);
    dma_channel_unclaim(ch);
    pio_remove_program(pio, &trngb_program, off);
    pio_sm_unclaim(pio, sm);
    memmove(raw.w, raw.w + 16, WORDS * 4);                      // the first 256 bits after the start do not count
    *n = WORDS * 4;
    if (!ok) return false;
    health_b(raw.w, WORDS, &rep.b);
    return rep.b.ok;
}

// The oscillator's level at every system clock runs through a ring; the processor picks out the edges as it goes by.
static bool __no_inline_not_in_flash_func(ring_segment)(PIO pio, uint sm, uint ch, uint total) {
    uint done = 0, t0 = time_us_32();
    while (done < total) {
        if (time_us_32() - t0 > 1200000) return false;         // 0.8 s of samples
        watchdog_update();
        uint there = total - (dma_hw->ch[ch].transfer_count & DMA_CH0_TRANS_COUNT_COUNT_BITS), n = there - done;
        if (n < 256 && there < total) continue;
        uint at = done % RING_WORDS;
        if (n > RING_WORDS - at) n = RING_WORDS - at;
        if (n > 1024) n = 1024;
        c_feed(&cs, ring + at, n);
        there = total - (dma_hw->ch[ch].transfer_count & DMA_CH0_TRANS_COUNT_COUNT_BITS);
        if (there - done > RING_WORDS - 16) return false;       // overtaken: what was read may be newer than it should be
        if (there < total && (pio->fdebug & 1u << (PIO_FDEBUG_RXSTALL_LSB + sm))) return false;             // lost samples
        done += n;
    }
    return true;
}

static bool collect_c(size_t *n) {
    // Claimed: 10 bits a second; thermal noise alone gives 16 (../entropy/thermal_floor.py). 64 segments of 0.8 s make 512.
    enum { SEGMENTS = 64 };
    _Static_assert(SEGMENTS * 8 >= WANT_BITS, "C");
    PIO pio = pio0;
    uint clk = clock_get_hz(clk_sys), total = clk / 32 * 8 / 10;
    int sm = pio_claim_unused_sm(pio, true), ch = dma_claim_unused_channel(true);
    uint off = pio_add_program(pio, &sampler_program);
    pio_sm_config c = sampler_program_get_default_config(off);
    sm_config_set_in_pin_base(&c, FAULT(SRC_C) ? POGO : OSC);
    sm_config_set_fifo_join(&c, PIO_FIFO_JOIN_RX);
    dma_channel_config d = dma_channel_get_default_config(ch);
    channel_config_set_read_increment(&d, false);
    channel_config_set_write_increment(&d, true);
    channel_config_set_ring(&d, true, __builtin_ctz(sizeof ring));
    channel_config_set_dreq(&d, pio_get_dreq(pio, sm, false));
    channel_config_set_high_priority(&d, true);
    bool ok = true;
    c_init(&cs, raw.h, count_of(raw.h));
    for (uint k = 0; ok && k < SEGMENTS; k++) {
        if (FAULT(N_SRC) && k == SEGMENTS - 4) sm_config_set_in_pin_base(&c, POGO);
        pio_sm_init(pio, sm, off, &c);
        c_segment(&cs);
        pio->fdebug = 1u << (PIO_FDEBUG_RXSTALL_LSB + sm);
        dma_channel_configure(ch, &d, ring, &pio->rxf[sm], total, true);
        pio_sm_set_enabled(pio, sm, true);
        ok = ring_segment(pio, sm, ch, total);
        pio_sm_set_enabled(pio, sm, false);
        dma_channel_abort(ch);
        ui_progress(k + 1, SEGMENTS);
        show_rows(BAR_Y, BAR_H);                                // between the segments, not during one
    }
    dma_channel_unclaim(ch);
    pio_remove_program(pio, &sampler_program, off);
    pio_sm_unclaim(pio, sm);
    *n = cs.n * 2;
    health_c(&cs, clk, &rep.c);
    return ok && rep.c.ok && cs.n < cs.max;
}

static bool collect_a(size_t *n) {
    // 131 ms; the high voltage is read between the chunks. Claimed: 1/4 bit a sample; the likeliest course of all has 0.7 (../entropy/ramps.py).
    enum { N = 65536, CHUNK = 16384, REST = 8192 };
    _Static_assert(N / 4 + 0u >= WANT_BITS + 0u && (N + REST) * 2 <= RAW_BYTES, "A");
    uint16_t *rest = raw.h + N;
    *n = N * 2;
    rep.vhv = 0;
    vhv_select();
    for (uint i = 0; i < 40 && vhv() > 6.0f; i++) nap(50);
    nap(100);
    bool ok = adc_capture(3, rest, REST) && (FAULT(SRC_A) || hv_start()) && hv_watch(400000);
    if (ok) rep.vhv = volts(1, 253.0f / 33.0f);
    for (uint k = 0; ok && k < N / CHUNK; k++) ok = adc_capture(3, raw.h + k * CHUNK, CHUNK) && hv_watch(200);
    hv_off();
    if (!ok) return false;
    health_a(raw.h, N, rest, REST, &rep.a);
    return rep.a.ok && ((rep.vhv > 15 && rep.vhv < HV_LIMIT) || FAULT(SRC_A));
}

// ---- the whole run ----
static void __attribute__((noinline)) wipe_stack(void) {        // everything below this function's own frame
    extern uint32_t __StackBottom;
    volatile uint32_t *p = &__StackBottom, *here = __builtin_frame_address(0);
    while (p < here - 16) *p++ = 0;
}

static void forget(void) {
    wipe(&raw, sizeof raw);
    wipe(ring, sizeof ring);
    wipe(key, sizeof key);
    wipe(seed, sizeof seed);
    wipe(words, sizeof words);
    wipe(&rep, sizeof rep);
    wipe(&cs, sizeof cs);
    wipe(fb, sizeof fb);
    wipe_stack();
}

#ifdef TEST_USB
static bool exporting;
static void send_raw(const char *what, const void *p, size_t n) {
    if (!exporting) return;
    printf("RAW %s %u\n", what, (unsigned)n);
    stdio_flush();
    stdio_set_translate_crlf(&stdio_usb, false);
    for (size_t i = 0; i < n; i += 256) { fwrite((const uint8_t *)p + i, 1, n - i < 256 ? n - i : 256, stdout); fflush(stdout); watchdog_update(); }
    stdio_set_translate_crlf(&stdio_usb, true);
    printf("\n");
}
#else
#define send_raw(what, p, n) ((void)0)
#endif

static bool generate(void) {
    static bool (*const collect[N_SRC])(size_t *) = {[SRC_M] = collect_m, [SRC_B] = collect_b, [SRC_C] = collect_c, [SRC_A] = collect_a};
#ifdef TEST_USB
    static const char *const name[N_SRC] = {[SRC_M] = "M", [SRC_B] = "B", [SRC_C] = "C", [SRC_A] = "A"};
#endif
    bool all = true;
    forget();
    rep.vsys = volts(2, 2.0f);
    for (uint s = 0; s < N_SRC; s++) {
        size_t n = 0;
        rep.state[s] = BUSY;
        ui_collect(&rep);
        if (s > SRC_C) ui_progress(1, 1);
        show();
        bool ok = collect[s](&n);
        rep.state[s] = ok ? PASSED : FAILED;
        all &= ok;
        send_raw(name[s], &raw, n);
        source_key(s, &raw, n, key[s]);
        wipe(&raw, sizeof raw);
        watchdog_update();
    }
    if (all) {
        combine(key, seed);
        bip39(seed, words);
    } else {
        wipe(key, sizeof key);
    }
    wipe(ring, sizeof ring);
    wipe_stack();
    return all;
}

// ---- buttons ----
typedef struct { uint pin, low; bool down, held; } button_t;
static button_t a = {.pin = BTN_A, .down = true}, b = {.pin = BTN_B, .held = true};      // held since before the start: let go first

// Called every 5 ms. True once per press: after 20 ms, or after hold ms if hold is not 0.
static bool pressed(button_t *k, uint hold) {
    if (gpio_get(k->pin)) { k->low = 0; k->down = k->held = false; return false; }
    k->low += 5;
    if (hold ? k->low >= hold && !k->held : k->low >= 20 && !k->down) { if (hold) k->held = true; else k->down = true; return true; }
    return false;
}

enum { START, WORDS, PROOF, VALUES, FAILURE, DARK, QR, WARNING } page;       // the tests know them by number
static bool rebooted;                                           // by the watchdog; said once

static void go(uint to) {
    page = to;
    if (to == START || to == DARK) forget();
    if (to == DARK) { display_off(); return; }
    display_on();
    switch (to) {
        case WARNING: ui_warning(); break;
        case START: ui_start(rebooted); rebooted = false; break;
        case WORDS: ui_words(words); break;
        case QR: ui_qr(words); break;
        case PROOF: ui_proof(key, seed); break;
        case VALUES: ui_values(&rep); break;
        default: ui_failed(&rep);
    }
    show();
    wipe_stack();
}

static void press_a(void) {
    switch (page) {
        case START: case FAILURE: go(generate() ? WORDS : FAILURE); break;
        case WORDS: go(QR); break;
        case QR: go(PROOF); break;
        case PROOF: go(VALUES); break;
        case VALUES: go(WORDS); break;
        default: go(START);
    }
}

static void hold_b(void) { go(page == START ? DARK : START); }

#ifdef TEST_USB
static void test_commands(void) {                               // the answers end with a line END
    int c = getchar_timeout_us(0);
    if (c < 0) return;
    switch (c) {
        case 'a': press_a(); break;
        case 'g': exporting = true; press_a(); exporting = false; break;
        case 'b': hold_b(); break;
        case 's': break;
        case 'h': printf("high voltage %s\n", hv_start() ? "on" : "did not start"); break;                 // left on: then w
        case '1': faults = 1u << SRC_A | 1u << N_SRC; break;
        case '2': faults = 1u << SRC_B | 1u << SRC_C; break;
        case '0': faults = 0; break;
        case 'f': exporting = true; send_raw("fb", fb, sizeof fb); exporting = false; break;
        case 'r': exporting = true; send_raw("ram", (void *)SRAM_BASE, SRAM_END - SRAM_BASE); exporting = false; break;
        case 'w': while (true) tight_loop_contents();           // the watchdog has to end this
        case 'u': go(DARK); printf("END\n"); stdio_flush(); sleep_ms(100); reset_usb_boot(0, 0); break;
        default: printf("commands: a g b s f r h w 0 1 2 u\n");
    }
    printf("page %d lit %d HV_EN %d LCD5V_EN %d self test %s\n", page, lit, gpio_get(HV_EN), gpio_get(LCD5V_EN), self_test() ? self_test() : "passed");
    printf("states %d %d %d %d\nvhv %.2f vsys %.2f\n", rep.state[0], rep.state[1], rep.state[2], rep.state[3], rep.vhv, rep.vsys);
    printf("a mean %.3f sd %.1f off %.2f clipped %.5f run %u common %u fresh %.3f %.3f\n", rep.a.mean_v, rep.a.sd_mv, rep.a.off_mv, rep.a.clipped, rep.a.run, rep.a.common, rep.a.fresh, rep.a.fresh_lo);
    printf("b entropy %.4f ones %.4f run %u\nc khz %.3f jitter %.3f lo %u hi %u n %u\nm bits %u retries %u\n", rep.b.entropy, rep.b.ones, rep.b.run,
           rep.c.khz, rep.c.jitter_ns, rep.c.lo, rep.c.hi, cs.n, rep.m_bits, rep.m_retries);
    printf("END\n");
    stdio_flush();
}
#endif

int main(void) {
    out_low(HV_EN);                                             // before anything else: high voltage and display off
    out_low(LCD5V_EN);
    out_low(SW1_EN);
    out_low(SW2_EN);
    for (uint p = SCS; p <= DISP; p++) out_low(p);
    rebooted = watchdog_caused_reboot();
    watchdog_enable(500, true);                                 // a hang with the high voltage on ends within half a second
    as_input(CMP1, false);
    as_input(CMP2, false);
    as_input(OSC, false);
    as_input(POGO, false);
    as_input(BTN_A, true);
    as_input(BTN_B, true);
    adc_init();
    for (uint p = 26; p <= 29; p++) adc_gpio_init(p);
#ifdef TEST_USB
    stdio_init_all();
#endif
    const char *wrong = self_test();
    if (wrong) {
        display_on();
        ui_broken(wrong);
        show();
        while (true) nap(100);
    }
    go(I_READ_THE_SOURCE ? START : WARNING);
    while (true) {
        nap(5);
        if (pressed(&a, 0) && gpio_get(BTN_B)) press_a();
        else if (pressed(&b, 2000)) hold_b();
#ifdef TEST_USB
        test_commands();
#endif
    }
}
