/* TIMER2 time base, as timer_config() of the GD32E23x examples */
#include "board.h"

#if MOD_ADC_TRIGGER_SCAN
/* Change 5 (mod/README.md): an update every 55 us, at or above the time of one ADC scan (about 53 us) */
#define TIMER2_PERIOD 54
#else
#define TIMER2_PERIOD 10
#endif

void timer_config(void)
{
    timer_parameter_struct timer_initpara;

    nvic_irq_enable(TIMER2_IRQn, 0);
    rcu_periph_clock_enable(RCU_TIMER2);
    timer_deinit(TIMER2);
    timer_struct_para_init(&timer_initpara);
    timer_initpara.prescaler         = 71;
    timer_initpara.alignedmode       = TIMER_COUNTER_EDGE;
    timer_initpara.counterdirection  = TIMER_COUNTER_UP;
    timer_initpara.period            = TIMER2_PERIOD;
    timer_initpara.clockdivision     = TIMER_CKDIV_DIV1;
    timer_initpara.repetitioncounter = 0;
    timer_init(TIMER2, &timer_initpara);
    timer_interrupt_enable(TIMER2, TIMER_INT_UP);
    timer_enable(TIMER2);
    mcu_time_ms = 0;
}
