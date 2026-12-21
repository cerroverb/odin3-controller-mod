/* SPDX-License-Identifier: BSD-3-Clause */
/* Ported from src/keys.c and src/stickmath.c of AYNThorOS/thor-gamepad-mcu (see key_fast.h). */
#include "../include/mod_config.h"

#if MOD_KEY_FAST

#include "../drivers/gd32e23x.h"
#include "key_fast.h"

#define KEY_PINS_A 0xFF80u          /* PA7 to PA15 */
#define KEY_PINS_B 0x01BEu          /* PB1 to PB5, PB7, PB8 */
/* 5 ms at 5 kHz, the key_debounce_us default of ThorOS. */
#define KEY_LOCK_SAMPLES 25

volatile uint32_t key_pressed;
volatile uint8_t key_edge;

static uint32_t key_locked;
static uint8_t key_lock[32];

void key_fast_sample(void)
{
    uint32_t raw = (~GPIO_ISTAT(GPIOA) & KEY_PINS_A) | (~GPIO_ISTAT(GPIOB) & KEY_PINS_B) << 16;
    uint32_t todo = (raw ^ key_pressed) | key_locked;
    uint32_t changed = 0;
    uint32_t bit;
    unsigned int i;

    for (i = 0, bit = 1; todo; i++, bit <<= 1) {
        if (!(todo & bit))
            continue;
        todo &= ~bit;
        if (key_lock[i]) {
            if (--key_lock[i] == 0)
                key_locked &= ~bit;
            continue;
        }
        changed |= bit;
        key_lock[i] = KEY_LOCK_SAMPLES;
        key_locked |= bit;
    }
    if (changed) {
        key_pressed ^= changed;
        key_edge = 1;
    }
}

int key_fast_down(uint32_t gpio_periph, uint32_t pin)
{
    return (key_pressed >> (gpio_periph == GPIOB ? 16 : 0) & pin) != 0;
}

#endif
