#ifndef DIAG_H
#define DIAG_H

#include <stdint.h>
#include "../include/mod_config.h"

/* Single bus covers every iic_wait_ack outside the per-report read. */
enum diag_ack_stage {
    DIAG_ACK_ADDRESS,
    DIAG_ACK_COMMAND,
    DIAG_ACK_READ_ADDRESS,
    DIAG_ACK_SINGLE,
    DIAG_ACK_STAGES
};

#if MOD_STICK_ASYNC
#define DIAG_STATUS_BYTES 172
#else
#define DIAG_STATUS_BYTES 164
#endif

#if MOD_DIAG

extern uint8_t diag_dual_stage;
extern volatile uint32_t diag_printf_calls;

void diag_ack(uint8_t stage, uint8_t sensor, uint8_t polls, uint8_t failed);
void diag_debug_char(uint8_t dropped);
#if MOD_STICK_ASYNC
void diag_stick_read_begin(void);
void diag_stick_read_end(uint8_t failed);
#define DIAG_STICK_READ_BEGIN() diag_stick_read_begin()
#define DIAG_STICK_READ_END(failed) diag_stick_read_end(failed)
#else
uint8_t diag_stick_read(void);
#endif
void diag_tx_wait(unsigned int bytes_left);
void diag_status_write(uint8_t *out);

#define DIAG_DUAL_STAGE(stage) (diag_dual_stage = (stage))
#define DIAG_ACK(stage, sensor, polls, failed) diag_ack((stage), (sensor), (polls), (failed))

#else

#define DIAG_STICK_READ_BEGIN() ((void)0)
#define DIAG_STICK_READ_END(failed) ((void)0)
#define DIAG_DUAL_STAGE(stage) ((void)0)
#define DIAG_ACK(stage, sensor, polls, failed) ((void)0)

#endif

#endif
