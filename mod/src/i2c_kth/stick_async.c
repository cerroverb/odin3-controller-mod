/* A step ends only where SCL is low after an acknowledge, so the sensor sees the same bus timing as the 4i read. */
#include <string.h>
#include "../include/mod_config.h"
#include "i2c_kth.h"
#include "stick_async.h"
#include "../diag/diag.h"

#if MOD_STICK_ASYNC

#define BUS (*kth57cc_iic_current)
#define BUS0 kth57cc_iic_00_left
#define BUS1 kth57cc_iic_01_right

#define SYSTICK_LOAD (*(volatile unsigned int *)0xE000E014u)
#define SYSTICK_VAL (*(volatile unsigned int *)0xE000E018u)
#define CORE_CYCLES_PER_US 72

/* Stop-to-start gap and 251-poll acknowledge limit of 4i at 1000000 baud, emulator at 2.86 CPI (test_stick_async). */
#define STICK_READ_GAP_US 185
#define STICK_ACK_TIMEOUT_US 845
#define READ_WAIT_US 20         /* KTH577XReadDataIIC_DUAL(KTH577X_MEASURE_BYTES, 20) */

enum stick_step {
    STICK_IDLE,
    STICK_ACK,                  /* acknowledge of ack_stage still missing on one bus */
    STICK_COMMAND,              /* 0xB0 */
    STICK_READ_ADDRESS,         /* repeated START, 0x51, delay_us(20), data byte 0 */
    STICK_BYTE_1,
    STICK_BYTE_2,
    STICK_BYTE_3                /* last data byte, NACK, STOP */
};

static uint8_t step = STICK_IDLE;
static uint8_t ack_stage;       /* DIAG_ACK_ADDRESS, DIAG_ACK_COMMAND or DIAG_ACK_READ_ADDRESS */
static uint8_t ack_left_done;
static uint8_t ack_polls;
static uint8_t ack_left_polls;
static uint32_t ack_start;
static uint32_t read_end;
static uint16_t stock_delay;
static uint8_t next_left[KTH577X_MEASURE_BYTES];
static uint8_t next_right[KTH577X_MEASURE_BYTES];

static uint32_t core_cycles(void)
{
    uint32_t ticks, value;

    do {
        ticks = mcu_ticks;
        value = SYSTICK_VAL;
    } while (ticks != mcu_ticks);
    return ticks * (SYSTICK_LOAD + 1) + SYSTICK_LOAD - value;
}

static uint32_t core_cycles_since(uint32_t start)
{
    uint32_t now = core_cycles();

    if (now >= start)
        return now - start;
    return now + MCU_TICKS_WRAP * (SYSTICK_LOAD + 1) - start;
}

static void read_end_with(uint8_t failed)
{
    kth57cc_iic_00_left.delay = stock_delay;
    kth57cc_iic_01_right.delay = stock_delay;
    if (!failed) {
        memcpy(axis_data_left, next_left, KTH577X_MEASURE_BYTES);
        memcpy(axis_data_right, next_right, KTH577X_MEASURE_BYTES);
    }
    /* as data_acquire after every KTH577XReadMeasureData, failed or not */
    get_left_stick(&joystick_report.record.left_axis[0], &joystick_report.record.left_axis[1]);
    get_right_stick(&joystick_report.record.right_axis[0], &joystick_report.record.right_axis[1]);
    DIAG_STICK_READ_END(failed);
    read_end = core_cycles();
    step = STICK_IDLE;
}

static void read_first_byte(void)
{
    delay_us(READ_WAIT_US);
    iic_read_byte_dual(&next_left[0], &next_right[0]);
    iic_ack_dual();
}

static void ack_received(void)
{
    switch (ack_stage) {
    case DIAG_ACK_ADDRESS:
        step = STICK_COMMAND;
        break;
    case DIAG_ACK_COMMAND:
        step = STICK_READ_ADDRESS;
        break;
    default:
        read_first_byte();
        step = STICK_BYTE_1;
        break;
    }
}

/* Past the time of the 251 polls of iic_wait_ack_dual the wait fails as it does there. */
static void ack_check(void)
{
    if (!ack_left_done) {
        if (BUS0.sda_read()) {
            if (core_cycles_since(ack_start) < STICK_ACK_TIMEOUT_US * CORE_CYCLES_PER_US) {
                ack_polls++;
                return;
            }
            DIAG_ACK(ack_stage, SENSOR_LEFT, ack_polls, 1);
            kth57cc_iic_current = &BUS0;
            iic_stop();
            iic_stop_dual();
            read_end_with(1);
            return;
        }
        DIAG_ACK(ack_stage, SENSOR_LEFT, ack_polls, 0);
        ack_left_polls = ack_polls;
        BUS0.scl_low();
        ack_left_done = 1;
    }
    if (BUS1.sda_read()) {
        if (core_cycles_since(ack_start) < STICK_ACK_TIMEOUT_US * CORE_CYCLES_PER_US) {
            ack_polls++;
            return;
        }
        DIAG_ACK(ack_stage, SENSOR_RIGHT, ack_polls - ack_left_polls, 1);
        kth57cc_iic_current = &BUS1;
        iic_stop();
        iic_stop_dual();
        read_end_with(1);
        return;
    }
    DIAG_ACK(ack_stage, SENSOR_RIGHT, ack_polls - ack_left_polls, 0);
    BUS1.scl_low();
    ack_received();
}

static void send_byte(uint8_t byte, uint8_t stage)
{
    iic_send_byte_dual(byte);
    DIAG_DUAL_STAGE(stage);
    BUS0.sda_in();
    BUS0.scl_high();
    BUS1.sda_in();
    BUS1.scl_high();
    delay_us(BUS.delay);
    ack_start = core_cycles();
    ack_stage = stage;
    ack_left_done = 0;
    ack_polls = 0;
    step = STICK_ACK;
    ack_check();
}

void stick_read_step(void)
{
    switch (step) {
    case STICK_IDLE:
        if (core_cycles_since(read_end) < STICK_READ_GAP_US * CORE_CYCLES_PER_US)
            return;
        DIAG_STICK_READ_BEGIN();
        stock_delay = kth57cc_iic_00_left.delay;
        kth57cc_iic_00_left.delay = MOD_I2C_DELAY;
        kth57cc_iic_01_right.delay = MOD_I2C_DELAY;
        iic_start_dual();
        send_byte(KTH577XAddress, DIAG_ACK_ADDRESS);
        break;
    case STICK_ACK:
        ack_check();
        break;
    case STICK_COMMAND:
        send_byte(KTH577X_CMD_MEASURE, DIAG_ACK_COMMAND);
        break;
    case STICK_READ_ADDRESS:
        iic_start_dual();
        send_byte(KTH577XAddress | I2C_READ, DIAG_ACK_READ_ADDRESS);
        break;
    case STICK_BYTE_1:
    case STICK_BYTE_2:
        iic_read_byte_dual(&next_left[step - STICK_BYTE_1 + 1], &next_right[step - STICK_BYTE_1 + 1]);
        iic_ack_dual();
        step++;
        break;
    default:
        iic_read_byte_dual(&next_left[3], &next_right[3]);
        iic_nack_dual();
        iic_stop_dual();
        read_end_with(0);
        break;
    }
}

void stick_read_finish(void)
{
    while (step != STICK_IDLE)
        stick_read_step();
}

void stick_read_blocking(void)
{
    stick_read_finish();
    while (step == STICK_IDLE)
        stick_read_step();
    stick_read_finish();
}

#endif
