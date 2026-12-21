#include <stdint.h>
#include "../include/odin3_mcu.h"
#if MOD_KEY_FAST
#include "key_fast.h"
#endif

#define TICKS_PER_MS 10             /* SysTick runs at 10 kHz (systick_init) */

volatile uint32_t mcu_ticks;
volatile uint8_t mcu_time_subticks;     /* SysTick ticks within one time base step */
volatile uint32_t mcu_time_ms;
uint16_t tick_ms_pending;

void SysTick_Handler(void)
{
    mcu_ticks++;
    if (mcu_ticks >= MCU_TICKS_WRAP)
        mcu_ticks = 0;
    mcu_time_subticks++;
    if (mcu_time_subticks >= TICKS_PER_MS) {
        mcu_time_subticks = 0;
        mcu_time_ms++;
        tick_ms_pending++;
        if (mcu_time_ms == 0xFFFFFFFFu)
            mcu_time_ms = 0;
    }
#if MOD_KEY_FAST
    if (mcu_time_subticks % KEY_SAMPLE_TICKS == 0)
        key_fast_sample();
#endif
}
