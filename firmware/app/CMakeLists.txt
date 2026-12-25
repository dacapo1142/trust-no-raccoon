cmake_minimum_required(VERSION 3.13)
if(NOT DEFINED PICO_SDK_PATH)
  set(PICO_SDK_PATH ${CMAKE_CURRENT_LIST_DIR}/../third_party/pico-sdk-2.3.1)
endif()
set(PICO_BOARD_HEADER_DIRS ${CMAKE_CURRENT_LIST_DIR}/../bringup)
set(PICO_BOARD seed_trng_host)
include(${PICO_SDK_PATH}/pico_sdk_init.cmake)
project(seed_trng C CXX ASM)
set(CMAKE_C_STANDARD 11)
pico_sdk_init()
foreach(name seed_trng seed_trng_test)
add_executable(${name} app.c core.c qr.c ui.c)
pico_set_program_name(${name} ${name})
pico_set_program_version(${name} "0.4")
pico_generate_pio_header(${name} ${CMAKE_CURRENT_LIST_DIR}/../bringup/bringup.pio)
# -mlong-calls: calls between flash and RAM without the linker's jump stubs, which it puts in another order on Linux than
# on a Mac. With it both make the same file.
target_compile_options(${name} PRIVATE -Wall -Wextra -mlong-calls -ffile-prefix-map=${CMAKE_CURRENT_LIST_DIR}/..=.)
target_compile_definitions(${name} PRIVATE PICO_NO_BI_PROGRAM_BUILD_DATE=1 PICO_STACK_SIZE=0x1000)   # the same source gives the same file on any day
target_link_libraries(${name} pico_stdlib hardware_adc hardware_pio hardware_dma hardware_watchdog hardware_spi)
pico_enable_stdio_uart(${name} 0)
pico_add_extra_outputs(${name})
endforeach()
# seed_trng: from flash, no USB, no serial port
pico_enable_stdio_usb(seed_trng 0)
# seed_trng_test: the same code from RAM, with USB and test commands; never written to the flash
target_compile_definitions(seed_trng_test PRIVATE TEST_USB=1)
pico_set_binary_type(seed_trng_test no_flash)
pico_enable_stdio_usb(seed_trng_test 1)
