#include <stdint.h>
#include <string.h>
#include "../include/odin3_mcu.h"

/* stick calibration written to the KTH577X sensors when Android asked for it (request byte != done byte) */

/* request values (CAL_REQUEST_* bits): center only, or center and points */
#define CAL_CENTER CAL_REQUEST_CENTER
#define CAL_CIRCLE (CAL_REQUEST_CENTER | CAL_REQUEST_POINTS)

#define CAL_MODE_LOW_BITS 0x03     /* kept from the received mode byte */

typedef struct {
    uint8_t mode;
    uint8_t ctrl;
    uint16_t value[4];
} cal_regs;

/* Read through byte offsets from the block base as the firmware does */
#define CAL_BYTES(cal)      ((uint8_t *)&(cal))
#define CAL_CENTER_WORD(cal) (*(uint32_t *)&(cal))
#define CAL_CENTER_X(cal)   (CAL_BYTES(cal))
#define CAL_CENTER_Y(cal)   (CAL_BYTES(cal) + 0x02)
#define CAL_CIRCLE_DATA(cal) (CAL_BYTES(cal) + 0x04)
#define CAL_ANTI_DATA(cal)  (CAL_BYTES(cal) + 0x1c)
#define CAL_REGS(cal)       (CAL_BYTES(cal) + 0x34)
#define CAL_MODE(cal)       (CAL_BYTES(cal)[0x34])
#define CAL_CTRL(cal)       (CAL_BYTES(cal)[0x35])
#define CAL_VALUES(cal)     ((uint16_t *)(CAL_BYTES(cal) + 0x36))
#define CAL_DATA_LENGTH     24


stick_cal_saved original_left;
stick_cal_saved original_right;
uint8_t sensor_reg_value[2];   /* one register word for KTH577XWriteRegIIC_SIGNAL */


void processWriteCalibration(void)
{
    iic_bus_select(SENSOR_LEFT);
    if (left_cal_request != left_cal_written) {
        if (left_cal_request == CAL_CENTER) {
            KTH577XWriteRegIIC_SIGNAL(KTH577X_REG_CENTER_X, CAL_CENTER_X(left_cal), 2);
            KTH577XWriteRegIIC_SIGNAL(KTH577X_REG_CENTER_Y, CAL_CENTER_Y(left_cal), 2);
            sensor_reg_value[1] = 0;
            sensor_reg_value[0] = CAL_CTRL_AFTER_CENTER;
            KTH577XWriteRegIIC_SIGNAL(KTH577X_REG_CAL_CTRL, sensor_reg_value, 2);
            original_left.center = CAL_CENTER_WORD(left_cal);
            printf("send left center data\r\n");
        } else if (left_cal_request == CAL_CIRCLE) {
            KTH577XWriteRegIIC_SIGNAL(KTH577X_REG_CIRCLE, CAL_CIRCLE_DATA(left_cal), CAL_DATA_LENGTH);
            sensor_reg_value[1] = 0;
            sensor_reg_value[0] = CAL_CTRL_AFTER_CIRCLE;
            KTH577XWriteRegIIC_SIGNAL(KTH577X_REG_CAL_CTRL, sensor_reg_value, 2);
            memcpy(original_left.circle, CAL_CIRCLE_DATA(left_cal), CAL_DATA_LENGTH);
            KTH577XWriteRegIIC_SIGNAL(KTH577X_REG_ANTI, CAL_ANTI_DATA(left_cal), CAL_DATA_LENGTH);
            sensor_reg_value[1] = 0;
            sensor_reg_value[0] = CAL_CTRL_AFTER_ANTI;
            KTH577XWriteRegIIC_SIGNAL(KTH577X_REG_CAL_CTRL, sensor_reg_value, 2);
            printf("send left circle data\r\n");
            memcpy(original_left.anti, CAL_ANTI_DATA(left_cal), CAL_DATA_LENGTH);
            CAL_MODE(left_cal) = (CAL_MODE(left_cal) & CAL_MODE_LOW_BITS) + CAL_CTRL_AFTER_ANTI;
            sensor_reg_value[1] = 0;
            sensor_reg_value[0] = CAL_CTRL_AFTER_ANTI;
            KTH577XWriteRegIIC_SIGNAL(KTH577X_REG_CAL_CTRL, CAL_REGS(left_cal), sizeof(cal_regs));
            sensor_reg_value[1] = CAL_CTRL(left_cal);
            sensor_reg_value[0] = CAL_MODE(left_cal) | CAL_CTRL_FINAL | CAL_CTRL_AFTER_ANTI;
            KTH577XWriteRegIIC_SIGNAL(KTH577X_REG_CAL_CTRL, sensor_reg_value, 2);
            original_left.ctrl = 0;
            memcpy(original_left.value, CAL_VALUES(left_cal), sizeof(original_left.value));
            original_left.mode |= CAL_MODE(left_cal) | CAL_MODE_LOW_BITS;
            printf("send left anti data\r\n");
            KTH577XReadRegIIC_SINGAL(KTH577X_REG_SETUP, sensor_reg_value, 2);
            sensor_reg_value[0] |= SETUP_LEFT_BITS;
            sensor_reg_value[1] |= SETUP_LOW_BITS;
            KTH577XWriteRegIIC_SIGNAL(KTH577X_REG_SETUP, sensor_reg_value, 2);
            KTH577XWriteToEEPROM();
            left_cal_request = 0;
            data_cal_active &= ~CAL_LEFT;
            data_cal_setup.all &= ~CAL_LEFT;
        }
        left_cal_written = left_cal_request;
    }

    iic_bus_select(SENSOR_RIGHT);
    if (right_cal_request != right_cal_written) {
        if (right_cal_request == CAL_CENTER) {
            KTH577XWriteRegIIC_SIGNAL(KTH577X_REG_CENTER_X, CAL_CENTER_X(right_cal), 2);
            KTH577XWriteRegIIC_SIGNAL(KTH577X_REG_CENTER_Y, CAL_CENTER_Y(right_cal), 2);
            sensor_reg_value[1] = 0;
            sensor_reg_value[0] = CAL_CTRL_AFTER_CENTER;
            KTH577XWriteRegIIC_SIGNAL(KTH577X_REG_CAL_CTRL, sensor_reg_value, 2);
            original_right.center = CAL_CENTER_WORD(right_cal);
            printf("send right center data\r\n");
        } else if (right_cal_request == CAL_CIRCLE) {
            KTH577XWriteRegIIC_SIGNAL(KTH577X_REG_CIRCLE, CAL_CIRCLE_DATA(right_cal), CAL_DATA_LENGTH);
            sensor_reg_value[1] = 0;
            sensor_reg_value[0] = CAL_CTRL_AFTER_CIRCLE;
            KTH577XWriteRegIIC_SIGNAL(KTH577X_REG_CAL_CTRL, sensor_reg_value, 2);
            memcpy(original_right.circle, CAL_CIRCLE_DATA(right_cal), CAL_DATA_LENGTH);
            KTH577XWriteRegIIC_SIGNAL(KTH577X_REG_ANTI, CAL_ANTI_DATA(right_cal), CAL_DATA_LENGTH);
            sensor_reg_value[1] = 0;
            sensor_reg_value[0] = CAL_CTRL_AFTER_ANTI;
            KTH577XWriteRegIIC_SIGNAL(KTH577X_REG_CAL_CTRL, sensor_reg_value, 2);
            printf("send right circle data\r\n");
            memcpy(original_right.anti, CAL_ANTI_DATA(right_cal), CAL_DATA_LENGTH);
            CAL_MODE(right_cal) = (CAL_MODE(right_cal) & CAL_MODE_LOW_BITS) + CAL_CTRL_AFTER_ANTI;
            sensor_reg_value[1] = 0;
            sensor_reg_value[0] = CAL_CTRL_AFTER_ANTI;
            KTH577XWriteRegIIC_SIGNAL(KTH577X_REG_CAL_CTRL, CAL_REGS(right_cal), sizeof(cal_regs));
            sensor_reg_value[1] = CAL_CTRL(right_cal);
            sensor_reg_value[0] = CAL_MODE(right_cal) | CAL_CTRL_FINAL | CAL_CTRL_AFTER_ANTI;
            KTH577XWriteRegIIC_SIGNAL(KTH577X_REG_CAL_CTRL, sensor_reg_value, 2);
            original_right.ctrl = 0;
            memcpy(original_right.value, CAL_VALUES(right_cal), sizeof(original_right.value));
            original_right.mode |= CAL_MODE(right_cal) | CAL_MODE_LOW_BITS;
            printf("send right anti data\r\n");
            KTH577XReadRegIIC_SINGAL(KTH577X_REG_SETUP, sensor_reg_value, 2);
            sensor_reg_value[0] &= ~SETUP_LEFT_BITS;
            sensor_reg_value[1] |= SETUP_LOW_BITS;
            KTH577XWriteRegIIC_SIGNAL(KTH577X_REG_SETUP, sensor_reg_value, 2);
            KTH577XWriteToEEPROM();
            right_cal_request = 0;
            data_cal_active &= ~CAL_RIGHT;
            data_cal_setup.all &= ~CAL_RIGHT;
        }
        right_cal_written = right_cal_request;
    }
}
