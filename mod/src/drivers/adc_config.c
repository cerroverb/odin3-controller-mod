/* ADC for the stick channels PA6 (channel 6) and PB0 (channel 8), as adc_config() of the GD32E23x examples */
#include "board.h"

#if MOD_ADC_IRQ_LOW
/* the ADC priority of AYNThorOS/thor-gamepad-mcu (docs/DESIGN.md, commit 8b3df3f), below its link interrupts */
#define ADC_IRQ_PRIORITY_LOW 2U
#endif

void adc_config(void)
{
    adc_special_function_config(ADC_SCAN_MODE, ENABLE);
    adc_external_trigger_source_config(ADC_REGULAR_CHANNEL, ADC_EXTTRIG_REGULAR_NONE);
    adc_data_alignment_config(ADC_DATAALIGN_RIGHT);
    adc_channel_length_config(ADC_REGULAR_CHANNEL, 2U);
    adc_regular_channel_config(0U, ADC_CHANNEL_6, ADC_SAMPLETIME_7POINT5);
    adc_regular_channel_config(1U, ADC_CHANNEL_8, ADC_SAMPLETIME_7POINT5);
    adc_external_trigger_config(ADC_REGULAR_CHANNEL, ENABLE);
    adc_oversample_mode_config(ADC_OVERSAMPLING_ALL_CONVERT, ADC_OVERSAMPLING_SHIFT_4B, ADC_OVERSAMPLING_RATIO_MUL16);
    adc_oversample_mode_enable();
    adc_enable();
    delay_ms(20U);
    adc_calibration_enable();
    adc_dma_mode_enable();
    adc_interrupt_enable(ADC_INT_EOC);
#if MOD_ADC_IRQ_LOW
    /* change 10: every 128th call sums both windows for about 30 us, which lost bytes at 1000000 baud */
    nvic_irq_enable(ADC_CMP_IRQn, ADC_IRQ_PRIORITY_LOW);
#else
    nvic_irq_enable(ADC_CMP_IRQn, 0U);
#endif
    adc_software_trigger_enable(ADC_REGULAR_CHANNEL);
}
