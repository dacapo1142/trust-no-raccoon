// Records the raw noise of the four sources for the entropy assessment (README.md). Runs from RAM over the FW port and
// never writes the flash. The sampling is the firmware's own: this file includes ../app/app.c and calls its functions;
// where it has to differ (longer runs, many restarts), the lines are copied from the collect_ function named.
//
// A command is a line, a letter and up to three numbers. An answer ends with a line END. Raw data: "RAW name bytes".
//   I                      supply, high voltage, chip temperature, system clock
//   M blocks sel           chip TRNG, bare: von Neumann corrector and the block's own tests off, 192 bits a block
//   m restarts             the same, switched off and on again before every 1152 bits
//   B words                TRNG B in one piece; the first 16 words are those the firmware throws away
//   b restarts words rest  the same started anew each time, after both switches were open for rest ms
//   C segments             TRNG C: the clocks of every single period, a new segment every 0.8 s
//   A rounds               TRNG A, high voltage left on, 131072 samples a round
//   a restarts             TRNG A, 1000 samples after every start of the high voltage
//   O                      the ADC on TRNG A's output with the high voltage off
//   u                      back to the boot loader
#define main app_main
#include "../app/app.c"
#undef main

static void put(const char *name, const void *p, size_t n) { exporting = true; send_raw(name, p, n); exporting = false; }

static void info(void) {
    vhv_select();
    float hv = volts(1, 253.0f / 33.0f), sys = volts(2, 2.0f);
    adc_set_temp_sensor_enabled(true);
    sleep_ms(2);
    float t = 27 - (volts(4, 1) - 0.706f) / 0.001721f;
    adc_set_temp_sensor_enabled(false);
    printf("clk %u vsys %.3f vhv %.2f chip %.1f C\n", (unsigned)clock_get_hz(clk_sys), sys, hv, t);
}

// ---- M: collect_m with trng_debug_control set, so that nothing between the ring oscillator and here is left out ----
static void m_start(uint sel) {
    trng_hw->rnd_source_enable = 0;
    trng_hw->trng_sw_reset = 1;
    sleep_us(10);
    trng_hw->trng_config = sel;
    trng_hw->sample_cnt1 = 0xffff;
    trng_hw->trng_debug_control = TRNG_TRNG_DEBUG_CONTROL_BITS;
    trng_hw->rng_icr = ~0u;
    trng_hw->rnd_source_enable = 1;
}

static bool m_blocks(uint32_t *to, uint blocks) {
    for (uint k = 0; k < blocks; k++) {
        absolute_time_t end = make_timeout_time_ms(400);
        while (!(trng_hw->rng_isr & TRNG_RNG_ISR_EHR_VALID_BITS)) { watchdog_update(); if (time_reached(end)) return false; }
        for (uint i = 0; i < 6; i++) *to++ = trng_hw->ehr_data[i];
        trng_hw->rng_icr = TRNG_RNG_ISR_EHR_VALID_BITS;
    }
    return true;
}

static void m_stop(void) { trng_hw->rnd_source_enable = 0; trng_hw->trng_sw_reset = 1; }

// ---- B: collect_b with a length ----
static bool b_run(uint32_t *to, uint n) {
    PIO pio = pio1;
    int sm = pio_claim_unused_sm(pio, true), ch = dma_claim_unused_channel(true);
    uint off = pio_add_program(pio, &trngb_program);
    pio_sm_config c = trngb_program_get_default_config(off);
    sm_config_set_in_pin_base(&c, CMP1);
    sm_config_set_sideset_pin_base(&c, SW1_EN);
    sm_config_set_clkdiv(&c, clock_get_hz(clk_sys) / 2e6f);
    sm_config_set_fifo_join(&c, PIO_FIFO_JOIN_RX);
    pio_sm_set_pins_with_mask(pio, sm, 0, 3u << SW1_EN);
    pio_sm_set_pindirs_with_mask(pio, sm, 3u << SW1_EN, 3u << SW1_EN);
    pio_gpio_init(pio, SW1_EN);
    pio_gpio_init(pio, SW2_EN);
    pio_sm_init(pio, sm, off, &c);
    dma_channel_config d = dma_channel_get_default_config(ch);
    channel_config_set_read_increment(&d, false);
    channel_config_set_write_increment(&d, true);
    channel_config_set_dreq(&d, pio_get_dreq(pio, sm, false));
    dma_channel_configure(ch, &d, to, &pio->rxf[sm], n, true);
    pio->fdebug = 1u << (PIO_FDEBUG_RXSTALL_LSB + sm);
    pio_sm_set_enabled(pio, sm, true);
    absolute_time_t end = make_timeout_time_ms(n / 10 + 1000);          // a word takes 88 us
    while (dma_channel_is_busy(ch) && !time_reached(end)) watchdog_update();
    bool ok = !dma_channel_is_busy(ch) && !(pio->fdebug & 1u << (PIO_FDEBUG_RXSTALL_LSB + sm));
    pio_sm_set_enabled(pio, sm, false);
    out_low(SW1_EN);
    out_low(SW2_EN);
    dma_channel_abort(ch);
    dma_channel_unclaim(ch);
    pio_remove_program(pio, &trngb_program, off);
    pio_sm_unclaim(pio, sm);
    return ok;
}

// ---- C: collect_c, one segment at a time; C_PERIODS = 1 makes c_feed write down every period ----
static bool c_run(uint segments) {
    PIO pio = pio0;
    uint clk = clock_get_hz(clk_sys), total = clk / 32 * 8 / 10;
    int sm = pio_claim_unused_sm(pio, true), ch = dma_claim_unused_channel(true);
    uint off = pio_add_program(pio, &sampler_program);
    pio_sm_config c = sampler_program_get_default_config(off);
    sm_config_set_in_pin_base(&c, OSC);
    sm_config_set_fifo_join(&c, PIO_FIFO_JOIN_RX);
    dma_channel_config d = dma_channel_get_default_config(ch);
    channel_config_set_read_increment(&d, false);
    channel_config_set_write_increment(&d, true);
    channel_config_set_ring(&d, true, __builtin_ctz(sizeof ring));
    channel_config_set_dreq(&d, pio_get_dreq(pio, sm, false));
    channel_config_set_high_priority(&d, true);
    bool ok = true;
    for (uint k = 0; ok && k < segments; k++) {
        c_init(&cs, raw.h, count_of(raw.h));
        pio_sm_init(pio, sm, off, &c);
        c_segment(&cs);
        pio->fdebug = 1u << (PIO_FDEBUG_RXSTALL_LSB + sm);
        dma_channel_configure(ch, &d, ring, &pio->rxf[sm], total, true);
        pio_sm_set_enabled(pio, sm, true);
        ok = ring_segment(pio, sm, ch, total);
        pio_sm_set_enabled(pio, sm, false);
        dma_channel_abort(ch);
        if (ok) put("C", raw.h, cs.n * 2);
    }
    dma_channel_unclaim(ch);
    pio_remove_program(pio, &sampler_program, off);
    pio_sm_unclaim(pio, sm);
    return ok;
}

// ---- A: collect_a ----
static bool a_on(void) {
    static uint16_t rest[8192];
    vhv_select();
    for (uint i = 0; i < 40 && vhv() > 6.0f; i++) nap(50);
    nap(100);
    bool ok = adc_capture(3, rest, count_of(rest)) && hv_start() && hv_watch(400000);
    if (ok) rep.vhv = volts(1, 253.0f / 33.0f);
    return ok;
}

static bool put_hot(const char *name, const uint16_t *p, size_t n) {    // send with the high voltage on, reading it all the time
    bool ok = true;
    printf("RAW %s %u\n", name, (unsigned)n);
    stdio_flush();
    vhv_select();
    stdio_set_translate_crlf(&stdio_usb, false);
    for (size_t i = 0; i < n; i += 256) {
        fwrite((const uint8_t *)p + i, 1, 256, stdout);
        fflush(stdout);
        watchdog_update();
        if (vhv() > HV_LIMIT) { hv_off(); ok = false; }
    }
    stdio_set_translate_crlf(&stdio_usb, true);
    printf("\n");
    return ok;
}

int main(void) {
    out_low(HV_EN);
    out_low(LCD5V_EN);
    out_low(SW1_EN);
    out_low(SW2_EN);
    for (uint p = SCS; p <= DISP; p++) out_low(p);
    watchdog_enable(500, true);
    as_input(CMP1, false);
    as_input(CMP2, false);
    as_input(OSC, false);
    as_input(POGO, false);
    as_input(BTN_A, true);
    as_input(BTN_B, true);
    adc_init();
    for (uint p = 26; p <= 29; p++) adc_gpio_init(p);
    stdio_init_all();
    display_on();                                               // as when the firmware collects
    ui_start(false);
    show();
    static char line[64];
    uint at = 0;
    while (true) {
        watchdog_update();
        int ch = getchar_timeout_us(1000);
        if (ch < 0) continue;
        if (ch != '\n') { if (at < sizeof line - 1) line[at++] = ch; continue; }
        line[at] = 0;
        at = 0;
        uint x = 0, y = 0, z = 0;
        char what = 0;
        sscanf(line, "%c %u %u %u", &what, &x, &y, &z);
        bool ok = true;
        switch (what) {
            case 'I': info(); break;
            case 'M':
                m_start(y);
                for (uint left = x; ok && left;) {
                    uint n = left < 32 ? left : 32;
                    ok = m_blocks(raw.w, n);
                    if (ok) put("M", raw.w, n * 24);
                    left -= n;
                }
                m_stop();
                break;
            case 'm':
                for (uint i = 0; ok && i < x; i++) {
                    m_start(0);
                    ok = m_blocks(raw.w, 6);
                    m_stop();
                    if (ok) put("m", raw.w, 144);
                }
                break;
            case 'B':
                ok = x <= count_of(raw.w) && b_run(raw.w, x);
                if (ok) put("B", raw.w, x * 4);
                break;
            case 'b':
                ok = x * y <= count_of(raw.w);
                for (uint i = 0; ok && i < x; i++) { nap(z); ok = b_run(raw.w + i * y, y); }
                if (ok) put("b", raw.w, x * y * 4);
                break;
            case 'C': ok = c_run(x); break;
            case 'A':
                ok = a_on();
                for (uint i = 0; ok && i < x; i++) {
                    for (uint k = 0; ok && k < 8; k++) ok = adc_capture(3, raw.h + k * 16384, 16384) && hv_watch(200);
                    ok = ok && put_hot("A", raw.h, 262144);
                }
                if (ok) rep.vhv = volts(1, 253.0f / 33.0f);
                hv_off();
                printf("vhv %.2f\n", rep.vhv);
                break;
            case 'a':
                for (uint i = 0; ok && i < x; i++) { ok = a_on() && adc_capture(3, raw.h + i * 1000, 1000); hv_off(); }
                if (ok) put("a", raw.h, x * 2000);
                break;
            case 'O': ok = adc_capture(3, raw.h, 65536); if (ok) put("O", raw.h, 131072); break;
            case 'u': display_off(); printf("END\n"); stdio_flush(); sleep_ms(100); reset_usb_boot(0, 0); break;
            default: ok = false;
        }
        wipe(&raw, sizeof raw);
        printf("%s HV_EN %d\nEND\n", ok ? "ok" : "FAILED", gpio_get(HV_EN));
        stdio_flush();
    }
}
