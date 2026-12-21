/* Writes the saved calibration registers back into one stick sensor. */
#include "i2c_kth.h"

#include "../include/odin3_mcu.h"

#define CAL(sensor) ((sensor) == SENSOR_LEFT ? original_left.bytes : original_right.bytes)

void restore_sensor_data(uint8_t sensor)
{
    uint16_t cal_ctrl = CAL_CTRL_AFTER_CENTER;

    iic_bus_select(sensor ? SENSOR_RIGHT : SENSOR_LEFT);
    KTH577XWriteRegIIC_SIGNAL(KTH577X_REG_CENTER_X, CAL(sensor) + CAL_REGS_CENTER, 4);
    KTH577XWriteRegIIC_SIGNAL(KTH577X_REG_CAL_CTRL, (uint8_t *)&cal_ctrl, 2);
    KTH577XWriteRegIIC_SIGNAL(KTH577X_REG_CIRCLE, CAL(sensor) + CAL_REGS_CIRCLE, 24);
    cal_ctrl = CAL_CTRL_AFTER_CIRCLE;
    KTH577XWriteRegIIC_SIGNAL(KTH577X_REG_CAL_CTRL, (uint8_t *)&cal_ctrl, 2);
    KTH577XWriteRegIIC_SIGNAL(KTH577X_REG_ANTI, CAL(sensor) + CAL_REGS_ANTI, 24);
    cal_ctrl = CAL_CTRL_AFTER_ANTI;
    KTH577XWriteRegIIC_SIGNAL(KTH577X_REG_CAL_CTRL, (uint8_t *)&cal_ctrl, 2);
    KTH577XWriteRegIIC_SIGNAL(KTH577X_REG_CAL_VALUES, CAL(sensor) + CAL_REGS_VALUES, 8);
    KTH577XWriteRegIIC_SIGNAL(KTH577X_REG_CAL_CTRL, CAL(sensor) + CAL_REGS_CTRL, 2);
    printf("restore original data success %d\r\n", sensor);
}
