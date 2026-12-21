#include "../include/odin3_mcu.h"

#define STICK_RAW_CENTER 1024
#define STICK_SETTLE_READS 20

#define APP_VERSION_WORD 0x08002404u   /* info page between bootloader and app, word +4 */

/* last reported values: a new reading replaces them only when it moved more than debounce */
uint32_t hold_adc_ch6;
uint32_t hold_adc_ch8;
int16_t hold_left_x;
int16_t hold_left_y;
int16_t hold_left_y_updates;    /* y updates since boot, stops at STICK_SETTLE_READS; below it every read is reported */
int16_t hold_right_x;
int16_t hold_right_y;
int16_t hold_right_y_updates;

uint32_t get_adc_value(uint8_t channel)
{
    uint32_t mean;
    uint32_t *last;

    switch (channel) {
    case ADC_CHANNEL_TRIGGER_LEFT:
        mean = data_adc6_mean;
        last = &hold_adc_ch6;
        break;
    case ADC_CHANNEL_TRIGGER_RIGHT:
        mean = data_adc8_mean;
        last = &hold_adc_ch8;
        break;
    default:
#line 203
        printf("E:%s(%d) unknown channel=[%x]", __func__, __LINE__, channel);
        printf("\r\n");
        mean = 0;
        break;
    }
    if ((int)(*last - mean) > debounce || (int)(*last - mean) < -debounce) {
        *last = mean;
        return mean;
    }
    return *last;
}

uint32_t get_app_version(void)
{
    return *(volatile uint32_t *)APP_VERSION_WORD;
}

void get_left_stick(int16_t *x, int16_t *y)
{
    int16_t raw_x = ((axis_data_left[0] << 8) + axis_data_left[1]) - STICK_RAW_CENTER;
    int16_t raw_y = ((axis_data_left[2] << 8) + axis_data_left[3]) - STICK_RAW_CENTER;
    int16_t diff;

    diff = hold_left_x - raw_x;
    if (diff > debounce || diff < -debounce || hold_left_y_updates < STICK_SETTLE_READS) {
        hold_left_x = raw_x;
        *x = raw_x;
    }
    diff = hold_left_y - raw_y;
    if (diff > debounce || diff < -debounce || hold_left_y_updates < STICK_SETTLE_READS) {
        int16_t reads = hold_left_y_updates;

        hold_left_y = raw_y;
        *y = raw_y;
        if (reads < STICK_SETTLE_READS)
            hold_left_y_updates = reads + 1;
    }
}

void get_right_stick(int16_t *x, int16_t *y)
{
    int16_t raw_x = ((axis_data_right[0] << 8) + axis_data_right[1]) - STICK_RAW_CENTER;
    int16_t raw_y = ((axis_data_right[2] << 8) + axis_data_right[3]) - STICK_RAW_CENTER;
    int16_t diff;

    diff = hold_right_x - raw_x;
    if (diff > debounce || diff < -debounce || hold_right_y_updates < STICK_SETTLE_READS) {
        hold_right_x = raw_x;
        *x = raw_x;
    }
    diff = hold_right_y - raw_y;
    if (diff > debounce || diff < -debounce || hold_right_y_updates < STICK_SETTLE_READS) {
        int16_t reads = hold_right_y_updates;

        hold_right_y = raw_y;
        *y = raw_y;
        if (reads < STICK_SETTLE_READS)
            hold_right_y_updates = reads + 1;
    }
}
