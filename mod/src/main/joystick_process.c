#include "../include/odin3_mcu.h"
#include "../diag/diag.h"
#if MOD_LOOP_IDLE || MOD_LINK_QUIET || MOD_FRAME_CRC
#include "../link/link_speed.h"
#endif
#if MOD_STICK_ASYNC
#include "../i2c_kth/stick_async.h"
#endif
#if MOD_KEY_FAST
#include "key_fast.h"
#endif

#if MOD_DIAG
#define report_tx_wait diag_tx_wait
#else
#define report_tx_wait uart1_tx_wait
#endif

#define REPORT_LENGTH 14            /* keys, triggers, axes */
#define REPORT_LENGTH_CAL 26        /* plus the raw sensor words */

sensor_flags data_cal_setup;

#if MOD_STICK_ASYNC
/* Change 7, one stick read step per loop pass, reports at most once per REPORT_PERIOD_MIN_MS */
static uint32_t last_report_ms;

/* back to back frames lose bytes at the host and pass spliced frames as reports (mod/README.md, change 7) */
#define REPORT_PERIOD_MIN_MS 1

static int report_due(void)
{
#if !MOD_STEP7_REBUILD
    uint32_t period = frame_rate < REPORT_PERIOD_MIN_MS ? REPORT_PERIOD_MIN_MS : frame_rate;

#endif
#if MOD_FRAME_CRC && !MOD_CRC_CAP
    /* the host drops spliced reports by their CRC */
    if (link_report_crc && frame_rate < 1)
        period = 0;
#endif
    if (uart1_tx_bytes_left())
        return 0;
#if MOD_KEY_FAST
    /* change 9: a key edge goes out without waiting for the period, only while the host checks the CRC */
    if (key_edge && link_report_crc)
        return 1;
#endif
#if MOD_STEP7_REBUILD
    return frame_rate < 1 || mcu_time_ms - last_report_ms >= (uint32_t)frame_rate;
#else
    return mcu_time_ms - last_report_ms >= period;
#endif
}

static void report_send(void)
{
    if (debounce) {
        joystick_report.record.trigger[0] = get_adc_value(ADC_CHANNEL_TRIGGER_LEFT);
        joystick_report.record.trigger[1] = get_adc_value(ADC_CHANNEL_TRIGGER_RIGHT);
    }
    report_tx_wait(0);
    read_key();
    sendCmdBuf(FRAME_CMD_STATUS, (const unsigned char *)&joystick_report, REPORT_LENGTH);
    last_report_ms = mcu_time_ms;
}

static int report_with_async_sticks(void)
{
    if (data_cal_active != 0 || (data_cal_setup.all & CAL_BOTH) != 0) {
        stick_read_finish();
        return 0;
    }
#if MOD_KEY_FAST
    /* a key edge does not wait for the next stick step */
    if (key_edge && report_due())
        report_send();
#endif
    if (debounce) {
        stick_read_step();
        /* main calls joystick_process only every 10 ms in this mode: a whole read per report, as before */
        if (frame_rate == FRAME_RATE_TIMED)
            stick_read_finish();
    }
    if (report_due())
        report_send();
    return 1;
}
#endif

void joystick_process(void)
{
    int length;

    if (send_report_enable == 0)
        return;
    if (mcu_work_mode == WORK_MODE_UPGRADE_WAIT)
        return;
#if MOD_LINK_QUIET
    /* a quiet line after the switch reply lets the host UART hand the reply over at once */
    if (link_speed_switching())
        return;
#endif
#if MOD_STICK_ASYNC
    if (report_with_async_sticks())
        return;
#endif
#if MOD_TX_DMA
    /* Keys last so that they are the newest values in the report */
#if MOD_LOOP_IDLE
    report_tx_wait(link_tx_lead_bytes);
#else
    report_tx_wait(MOD_TX_LEAD_BYTES);
#endif
#else
    read_key();
#endif
    if ((data_cal_active & CAL_BOTH) == 0) {
        if (data_cal_setup.all & CAL_BOTH) {
            if (data_cal_setup.bit.left) {
                restore_sensor_data(SENSOR_LEFT);
                data_cal_setup.bit.left = 0;
            }
            if (data_cal_setup.bit.right) {
                restore_sensor_data(SENSOR_RIGHT);
                data_cal_setup.bit.right = 0;
            }
        }
        if (data_cal_active == 0) {
            length = REPORT_LENGTH;
            if (debounce) {
                joystick_report.record.trigger[0] = get_adc_value(ADC_CHANNEL_TRIGGER_LEFT);
                joystick_report.record.trigger[1] = get_adc_value(ADC_CHANNEL_TRIGGER_RIGHT);
                data_acquire();
            }
            goto send;
        }
    }
    length = REPORT_LENGTH_CAL;
    if (debounce) {
        joystick_report.record.trigger[0] = get_adc_value(ADC_CHANNEL_TRIGGER_LEFT);
        joystick_report.record.trigger[1] = get_adc_value(ADC_CHANNEL_TRIGGER_RIGHT);
        if ((data_cal_active & CAL_LEFT) && !(data_cal_setup.bit.left)) {
            iic_bus_select(SENSOR_LEFT);
            data_reset_all();
            data_set_mode();
            data_cal_setup.bit.left = 1;
        }
        if ((data_cal_active & CAL_RIGHT) && !(data_cal_setup.bit.right)) {
            iic_bus_select(SENSOR_RIGHT);
            data_reset_all();
            data_cal_setup.bit.right = 1;
        }
        processWriteCalibration();
        if (data_cal_active & CAL_LEFT) {
            KTH577XReadRaweDataIIC(SENSOR_LEFT);
            transform_stick_data(&joystick_report.record, SENSOR_LEFT);
            KTH577XReadMeasureDataIIC_SINGLE(SENSOR_RIGHT);
            get_right_stick(&joystick_report.record.right_axis[0], &joystick_report.record.right_axis[1]);
        }
        if (data_cal_active & CAL_RIGHT) {
            KTH577XReadRaweDataIIC(SENSOR_RIGHT);
            transform_stick_data(&joystick_report.record, SENSOR_RIGHT);
            KTH577XReadMeasureDataIIC_SINGLE(SENSOR_LEFT);
            get_left_stick(&joystick_report.record.left_axis[0], &joystick_report.record.left_axis[1]);
        }
    }
send:
#if MOD_TX_DMA
    report_tx_wait(0);
    read_key();
#endif
    sendCmdBuf(FRAME_CMD_STATUS, (const unsigned char *)&joystick_report, length);
    if (frame_rate >= 1)
        delay_ms(frame_rate);
}
