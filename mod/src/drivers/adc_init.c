/* Stick ADC bring-up, then a wait for time flag 8 */
#include "board.h"

void adc_init(void)
{
    rcu_config();
    gpio_mode_set(GPIOA, GPIO_MODE_ANALOG, GPIO_PUPD_NONE, GPIO_PIN_6);
    gpio_mode_set(GPIOB, GPIO_MODE_ANALOG, GPIO_PUPD_NONE, GPIO_PIN_0);
    dma_config();
    adc_config();
    timer_config();
    while (!Timer_GetFlag(8))
        ;
}
