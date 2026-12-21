/* Stick sensor sampling and the two 128-sample ADC averages. */
#include "i2c_kth.h"
#include "../include/odin3_mcu.h"
#include "../diag/diag.h"
#if MOD_STICK_ASYNC
#include "stick_async.h"
#endif

#define ADC_SAMPLES 128
/* Second averaging stage has length 0 here, the clamp form reproduces the firmware code */
#define ADC_AVERAGES 0

/* per channel: next sample index, current output, next slot of window_means, the samples, the window means */
int data_filter_adc0_index;
int data_filter_adc0_result;
int data_filter_adc0_slot;
int data_filter_adc0_window[ADC_SAMPLES];
int data_filter_adc0_window_means[1];
int data_filter_adc1_index;
int data_filter_adc1_result;
int data_filter_adc1_slot;
int data_filter_adc1_window[ADC_SAMPLES];
int data_filter_adc1_window_means[1];


void data_acquire(void)
{
#if MOD_STICK_ASYNC
    /* change 7: the stepped read run to its end, which also updates the report axes */
    stick_read_blocking();
#else
#if MOD_DIAG
    diag_stick_read();
#else
    KTH577XReadMeasureData();
#endif
    get_left_stick(&joystick_report.record.left_axis[0], &joystick_report.record.left_axis[1]);
    get_right_stick(&joystick_report.record.right_axis[0], &joystick_report.record.right_axis[1]);
#endif
}

int data_filter_adc0(int sample)
{
    int i;
    int sum;
    int slot;

    data_filter_adc0_window[data_filter_adc0_index] = sample;
    if (data_filter_adc0_index >= ADC_SAMPLES - 1)
        data_filter_adc0_index = 0;
    else
        data_filter_adc0_index++;
    if (data_filter_adc0_index == 0) {
        sum = 0;
        for (i = 0; i < ADC_SAMPLES; i++)
            sum += data_filter_adc0_window[i];
        data_filter_adc0_window_means[data_filter_adc0_slot] = sum / ADC_SAMPLES;
        slot = data_filter_adc0_slot;
        data_filter_adc0_slot = (slot < ADC_AVERAGES - 1 ? slot : ADC_AVERAGES - 1) + 1;
        if (slot >= ADC_AVERAGES - 1)
            data_filter_adc0_result = data_filter_adc0_window_means[0];
    }
    return data_filter_adc0_result;
}

int data_filter_adc1(int sample)
{
    int i;
    int sum;
    int slot;

    data_filter_adc1_window[data_filter_adc1_index] = sample;
    if (data_filter_adc1_index >= ADC_SAMPLES - 1)
        data_filter_adc1_index = 0;
    else
        data_filter_adc1_index++;
    if (data_filter_adc1_index == 0) {
        sum = 0;
        for (i = 0; i < ADC_SAMPLES; i++)
            sum += data_filter_adc1_window[i];
        data_filter_adc1_window_means[data_filter_adc1_slot] = sum / ADC_SAMPLES;
        slot = data_filter_adc1_slot;
        data_filter_adc1_slot = (slot < ADC_AVERAGES - 1 ? slot : ADC_AVERAGES - 1) + 1;
        if (slot >= ADC_AVERAGES - 1)
            data_filter_adc1_result = data_filter_adc1_window_means[0];
    }
    return data_filter_adc1_result;
}

uint8_t data_set_mode(void)
{
    uint8_t setup[2] = {0};

    KTH577XReadRegIIC_SINGAL(KTH577X_REG_SETUP, setup, 2);
    setup[0] |= SETUP_LEFT_BITS;
    KTH577XWriteRegIIC_SIGNAL(KTH577X_REG_SETUP, setup, 2);
    return 0;
}
