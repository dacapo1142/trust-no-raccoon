// Board header of the seed-trng host, PoC (RP2354A: 2 MB flash inside, 12 MHz crystal, no LED).
// pico_cmake_set PICO_PLATFORM = rp2350
#ifndef _BOARDS_SEED_TRNG_HOST_H
#define _BOARDS_SEED_TRNG_HOST_H

pico_board_cmake_set(PICO_PLATFORM, rp2350)

#define SEED_TRNG_HOST
#define PICO_RP2350A 1
#define PICO_DEFAULT_UART 0
#define PICO_DEFAULT_UART_TX_PIN 0
#define PICO_DEFAULT_UART_RX_PIN 1

pico_board_cmake_set_default(PICO_FLASH_SIZE_BYTES, (2 * 1024 * 1024))
#ifndef PICO_FLASH_SIZE_BYTES
#define PICO_FLASH_SIZE_BYTES (2 * 1024 * 1024)
#endif
pico_board_cmake_set_default(PICO_RP2350_A2_SUPPORTED, 1)
#ifndef PICO_RP2350_A2_SUPPORTED
#define PICO_RP2350_A2_SUPPORTED 1
#endif

#endif
