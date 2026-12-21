/* SPDX-License-Identifier: BSD-3-Clause */
/*
 * Ported from AYNThorOS/thor-gamepad-mcu
 * (https://github.com/AYNThorOS/thor-gamepad-mcu, commit 8b3df3f, src/keys.c
 * tick_hook() and read_raw(), debounce_update() of src/stickmath.c,
 * docs/DESIGN.md keys row; Copyright (c) 2026, The ThorOS Project,
 * BSD-3-Clause, see ../recovery/LICENSE-ThorOS). Changes: the key state is
 * kept as pin bits of GPIOA (bits 0 to 15) and GPIOB (bits 16 to 31), and
 * only keys that changed or are locked go through the debounce loop.
 */
#ifndef KEY_FAST_H
#define KEY_FAST_H

#include <stdint.h>

#define KEY_SAMPLE_TICKS 2

/* GPIOA in bits 0 to 15, GPIOB in bits 16 to 31, 1 = pressed. */
extern volatile uint32_t key_pressed;
extern volatile uint8_t key_edge;

void key_fast_sample(void);
int key_fast_down(uint32_t gpio_periph, uint32_t pin);

#endif
