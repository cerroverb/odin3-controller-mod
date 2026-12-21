#include "../drivers/gd32e23x.h"
#include "../include/odin3_mcu.h"
#if MOD_KEY_FAST
#include "key_fast.h"
#define KEY_DOWN(gpio, pin) key_fast_down(gpio, pin)
#else
#define KEY_DOWN(gpio, pin) (gpio_input_bit_get(gpio, pin) == RESET)
#endif

/* first two bytes of the report to Android: one bit per button, 1 = pressed (pins are active low) */

void read_key(void)
{
#if MOD_KEY_FAST
    key_edge = 0;
#endif
    joystick_report.record.keys_low.dpad_up = KEY_DOWN(GPIOA, BIT(9));
    joystick_report.record.keys_low.dpad_down = KEY_DOWN(GPIOA, BIT(10));
    joystick_report.record.keys_low.dpad_left = KEY_DOWN(GPIOB, BIT(2));
    joystick_report.record.keys_low.dpad_right = KEY_DOWN(GPIOA, BIT(8));
    joystick_report.record.keys_low.east = KEY_DOWN(GPIOA, BIT(11));
    joystick_report.record.keys_low.south = KEY_DOWN(GPIOA, BIT(12));
    joystick_report.record.keys_low.north = KEY_DOWN(GPIOA, BIT(15));
    joystick_report.record.keys_low.west = KEY_DOWN(GPIOB, BIT(3));
    joystick_report.record.keys_high.tl = KEY_DOWN(GPIOA, BIT(7));
    joystick_report.record.keys_high.tr = KEY_DOWN(GPIOB, BIT(1));
    joystick_report.record.keys_high.select = KEY_DOWN(GPIOB, BIT(5));
    joystick_report.record.keys_high.start = KEY_DOWN(GPIOB, BIT(8));
    joystick_report.record.keys_high.thumbl = KEY_DOWN(GPIOA, BIT(13));
    joystick_report.record.keys_high.thumbr = KEY_DOWN(GPIOA, BIT(14));
    joystick_report.record.keys_high.mode = KEY_DOWN(GPIOB, BIT(4));
    joystick_report.record.keys_high.back = KEY_DOWN(GPIOB, BIT(7));
}
