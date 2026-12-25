// First power-up test of the host PoC, stage 1. Runs from RAM (no_flash), loaded over the FW port, and talks
// over USB CDC. The flash is never touched. The high-voltage converter (GPIO13) and the display's 5 V
// (GPIO16) stay off: hold_off() drives both low before anything else and no code here drives them high.
//
// One letter is one command; every answer ends with a line "END".
//   i  chip, levels of the pins at rest, supply and analog mid-point voltages
//   c  TRNG C: edges of the oscillator, time stamps of one system clock (6.67 ns)
//   d  the same with TRNG B running
//   b  TRNG B: raw comparator bits, hex
//   k  buttons: 20 s, one line for every change
//   u  back to the USB boot loader
#include <math.h>
#include <stdio.h>
#include "hardware/adc.h"
#include "hardware/clocks.h"
#include "hardware/dma.h"
#include "hardware/pio.h"
#include "pico/bootrom.h"
#include "pico/platform.h"
#include "pico/stdlib.h"
#include "bringup.pio.h"

enum { SW1_EN = 6, SW2_EN = 7, CMP1 = 8, CMP2 = 9, OSC = 10, POGO = 12, HV_EN = 13, BTN_A = 14, BTN_B = 15,
       LCD5V_EN = 16, LCD_FIRST = 17, LCD_LAST = 21 };

#define WORDS (72 * 1024)                       // 288 KB: 15.7 ms of the oscillator at 150 MHz
static uint32_t buf[WORDS];

static void out_low(uint pin) {
    gpio_init(pin);                             // input, output latch 0
    gpio_put(pin, 0);
    gpio_set_dir(pin, GPIO_OUT);
}

static void hold_off(void) {
    out_low(HV_EN);
    out_low(LCD5V_EN);
    out_low(SW1_EN);
    out_low(SW2_EN);
    for (uint p = LCD_FIRST; p <= LCD_LAST; p++) out_low(p);   // no signal above the display's supply
}

static void as_input(uint pin, bool up) {
    gpio_init(pin);
    gpio_set_pulls(pin, up, false);
}

static uint8_t rest[2];                         // levels of HV_EN, LCD5V_EN as inputs, before hold_off()

static void adc_stat(uint ch, uint n, uint gap_us, double *mean, double *sd, uint *lo, uint *hi) {
    adc_select_input(ch);
    sleep_ms(2);
    adc_read();
    double s = 0, q = 0;
    *lo = 4095; *hi = 0;
    for (uint i = 0; i < n; i++) {
        if (gap_us) sleep_us(gap_us);
        uint v = adc_read();
        s += v; q += (double)v * v;
        if (v < *lo) *lo = v;
        if (v > *hi) *hi = v;
    }
    *mean = s / n;
    *sd = sqrt(fmax(0, q / n - *mean * *mean));
}

static void info(void) {
    printf("chip_version %u rom_version %u sys_clk %lu\n", rp2350_chip_version(), rp2350_rom_version(), (unsigned long)clock_get_hz(clk_sys));
    printf("rest HV_EN %u LCD5V_EN %u\n", rest[0], rest[1]);
    printf("now HV_EN %u LCD5V_EN %u CMP1 %u CMP2 %u OSC %u POGO %u BTN_A %u BTN_B %u\n", gpio_get(HV_EN), gpio_get(LCD5V_EN),
           gpio_get(CMP1), gpio_get(CMP2), gpio_get(OSC), gpio_get(POGO), gpio_get(BTN_A), gpio_get(BTN_B));
    static const struct { const char *name; uint ch, n, gap; double k; } A[] = {
        {"VSYS", 2, 256, 1000, 2.0}, {"VHV", 1, 256, 1000, (220.0 + 33.0) / 33.0},
        {"TRNGA_X120", 0, 8192, 0, 1.0}, {"TRNGA_X11", 3, 8192, 0, 1.0}, {"TEMP", 4, 256, 1000, 1.0}};
    adc_set_temp_sensor_enabled(true);
    for (uint i = 0; i < count_of(A); i++) {
        double m, s; uint lo, hi;
        adc_stat(A[i].ch, A[i].n, A[i].gap, &m, &s, &lo, &hi);
        double v = m * 3.3 / 4096;
        printf("adc %s pin %.4f V, sd %.2f mV, min %u max %u, scaled %.3f\n", A[i].name, v, s * 3300 / 4096, lo, hi,
               A[i].ch == 4 ? 27 - (v - 0.706) / 0.001721 : v * A[i].k);
    }
}

static int start_b(PIO pio, uint *off) {
    int sm = pio_claim_unused_sm(pio, true);
    *off = pio_add_program(pio, &trngb_program);
    pio_sm_config c = trngb_program_get_default_config(*off);
    sm_config_set_in_pin_base(&c, CMP1);
    sm_config_set_sideset_pin_base(&c, SW1_EN);
    sm_config_set_clkdiv(&c, clock_get_hz(clk_sys) / 2e6f);
    sm_config_set_fifo_join(&c, PIO_FIFO_JOIN_RX);
    pio_sm_set_pins_with_mask(pio, sm, 0, 3u << SW1_EN);       // both open before the pins change hands
    pio_sm_set_pindirs_with_mask(pio, sm, 3u << SW1_EN, 3u << SW1_EN);
    pio_gpio_init(pio, SW1_EN);
    pio_gpio_init(pio, SW2_EN);
    pio_sm_init(pio, sm, *off, &c);
    return sm;
}

static void stop_b(PIO pio, int sm, uint off) {
    pio_sm_set_enabled(pio, sm, false);
    out_low(SW1_EN);                                           // back to plain outputs, both open
    out_low(SW2_EN);
    pio_remove_program(pio, &trngb_program, off);
    pio_sm_unclaim(pio, sm);
}

static void (*while_filling)(void), (*after_filling)(void);   // stage2.c watches the high voltage in them

static bool fill(PIO pio, int sm, uint words, uint timeout_ms) {
    int ch = dma_claim_unused_channel(true);
    dma_channel_config d = dma_channel_get_default_config(ch);
    channel_config_set_read_increment(&d, false);
    channel_config_set_write_increment(&d, true);
    channel_config_set_dreq(&d, pio_get_dreq(pio, sm, false));
    dma_channel_configure(ch, &d, buf, &pio->rxf[sm], words, true);
    pio_sm_set_enabled(pio, sm, true);
    absolute_time_t end = make_timeout_time_ms(timeout_ms);
    bool lost = false, busy = true;                            // a stall counts only while words are still due:
    while (busy && !time_reached(end)) {                       // after the last one the full FIFO stops the state machine
        bool stall = pio->fdebug & (1u << (PIO_FDEBUG_RXSTALL_LSB + sm));
        busy = dma_channel_is_busy(ch);
        lost |= stall && busy;
        if (while_filling) while_filling();
    }
    bool ok = !busy && !lost;
    if (after_filling) after_filling();
    pio_sm_set_enabled(pio, sm, false);
    dma_channel_abort(ch);
    dma_channel_unclaim(ch);
    return ok;
}

static void trng_c(bool with_b) {
    uint boff = 0;
    int bsm = -1;
    if (with_b) {                                              // free running; its FIFO fills and would stall it
        bsm = start_b(pio1, &boff);
        pio1->sm[bsm].shiftctrl &= ~PIO_SM0_SHIFTCTRL_AUTOPUSH_BITS;
        pio_sm_set_enabled(pio1, bsm, true);
        sleep_ms(5);
    }
    int sm = pio_claim_unused_sm(pio0, true);
    uint off = pio_add_program(pio0, &sampler_program);
    pio_sm_config c = sampler_program_get_default_config(off);
    sm_config_set_in_pin_base(&c, OSC);
    sm_config_set_fifo_join(&c, PIO_FIFO_JOIN_RX);
    pio_sm_init(pio0, sm, off, &c);
    pio0->fdebug = 1u << (PIO_FDEBUG_RXSTALL_LSB + sm);
    bool ok = fill(pio0, sm, WORDS, 100);
    pio_remove_program(pio0, &sampler_program, off);
    pio_sm_unclaim(pio0, sm);
    if (with_b) stop_b(pio1, bsm, boff);
    printf("capture ok %d samples %u clk %lu first %lu\n", ok, WORDS * 32, (unsigned long)clock_get_hz(clk_sys), (unsigned long)(buf[0] & 1));
    uint32_t prev = buf[0] & 1 ? ~0u : 0;                      // edges as distances in samples, 12 to a line
    uint last = 0, n = 0;
    for (uint i = 0; i < WORDS; i++) {
        uint32_t w = buf[i], e = w ^ ((w << 1) | (prev >> 31));
        prev = w;
        while (e) {
            uint at = i * 32 + __builtin_ctz(e);
            e &= e - 1;
            printf("%u%c", at - last, ++n % 12 ? ' ' : '\n');
            last = at;
            if (n > 20000) { printf("\ntoo many edges\n"); return; }
        }
    }
    printf("\nedges %u\n", n);
}

static void trng_b(void) {
    uint off, words = 16 * 1024;                               // 64 KB: 131072 cycles, 262144 bits of output, 1.44 s
    int sm = start_b(pio1, &off);
    pio1->fdebug = 1u << (PIO_FDEBUG_RXSTALL_LSB + sm);
    bool ok = fill(pio1, sm, words, 4000);
    stop_b(pio1, sm, off);
    printf("capture ok %d words %u\n", ok, words);
    for (uint i = 0; i < words; i++) printf("%08lx%c", (unsigned long)buf[i], (i + 1) % 16 ? ' ' : '\n');
}

static void buttons(void) {
    uint a = 2, b = 2;
    absolute_time_t t0 = get_absolute_time(), end = make_timeout_time_ms(20000);
    while (!time_reached(end)) {
        uint x = gpio_get(BTN_A), y = gpio_get(BTN_B);
        if (x != a || y != b) printf("t %lld ms A %s B %s\n", absolute_time_diff_us(t0, get_absolute_time()) / 1000, x ? "up" : "DOWN", y ? "up" : "DOWN");
        a = x; b = y;
        sleep_ms(5);
    }
}

static void setup(void) {
    as_input(HV_EN, false);                                    // what the board's own 100 k pull-downs make of them
    as_input(LCD5V_EN, false);
    sleep_ms(2);
    rest[0] = gpio_get(HV_EN);
    rest[1] = gpio_get(LCD5V_EN);
    hold_off();
    as_input(CMP1, false);
    as_input(CMP2, false);
    as_input(OSC, false);
    as_input(POGO, false);
    as_input(BTN_A, true);
    as_input(BTN_B, true);
    stdio_init_all();
    adc_init();
    for (uint p = 26; p <= 29; p++) adc_gpio_init(p);
}

#ifndef STAGE2                                                 // stage2.c, stage3.c include this file for all but main()
int main(void) {
    setup();
    for (;;) {
        int c = getchar_timeout_us(100000);
        if (c < 0 || c == '\n' || c == '\r') continue;
        switch (c) {
            case 'i': info(); break;
            case 'c': trng_c(false); break;
            case 'd': trng_c(true); break;
            case 'b': trng_b(); break;
            case 'k': buttons(); break;
            case 'u': printf("END\n"); stdio_flush(); sleep_ms(100); reset_usb_boot(0, 0); break;
            default: printf("commands: i c d b k u\n");
        }
        printf("END\n");
        stdio_flush();
    }
}
#endif
