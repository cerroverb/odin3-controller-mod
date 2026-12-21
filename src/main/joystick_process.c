#include "../include/odin3_mcu.h"

#define REPORT_LENGTH 14            /* keys, triggers, axes */
#define REPORT_LENGTH_CAL 26        /* plus the raw sensor words */

sensor_flags data_cal_setup;

void joystick_process(void)
{
    int length;

    if (send_report_enable == 0)
        return;
    if (mcu_work_mode == WORK_MODE_UPGRADE_WAIT)
        return;
    read_key();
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
    sendCmdBuf(FRAME_CMD_STATUS, (const unsigned char *)&joystick_report, length);
    if (frame_rate >= 1)
        delay_ms(frame_rate);
}
