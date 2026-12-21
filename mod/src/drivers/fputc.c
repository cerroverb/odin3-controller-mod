/* printf output on the debug UART (USART0), as fputc() of the GD32E23x examples */
/* stdio.h of Arm Compiler holds pragmas, so FILE is declared here as stdio.h does */
typedef struct __FILE FILE;
#include "board.h"
#include "../include/mod_config.h"
#include "../diag/diag.h"

int fputc(int ch, FILE *f)
{
#if MOD_LINK_SPEED
    /* Waiting here inside an interrupt loses host bytes, USART1 keeps only the newest one */
    if (__builtin_arm_rsr("ipsr")) {
#if MOD_DIAG
        diag_debug_char(1);
#endif
        return ch;
    }
#endif
#if MOD_DIAG
    diag_debug_char(0);
#endif
    usart_data_transmit(USART0, (uint8_t)ch);
    while (RESET == usart_flag_get(USART0, USART_FLAG_TBE))
        ;
    return ch;
}
