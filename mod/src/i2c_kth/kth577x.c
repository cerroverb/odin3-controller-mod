/* One file so that the strings stay in one sorted .rodata.str1.1 section as in the image */
#include <string.h>
#include "i2c_kth.h"
#include "../include/odin3_mcu.h"
#include "../diag/diag.h"

uint8_t KTH577XAddress = 0x50;
uint8_t axis_data_left[5];
uint8_t axis_data_right[5];
uint8_t axis_raw_left[7];
uint8_t axis_raw_right[7];
/* 62 bytes each. The request and written bytes follow directly, as separate variables. */
struct calibration left_cal __attribute__((aligned(4)));
unsigned char left_cal_request;
unsigned char left_cal_written;
struct calibration right_cal __attribute__((aligned(4)));
unsigned char right_cal_request;
unsigned char right_cal_written;

#define CIRCLE_FIRST_DEFAULT 0x80   /* KTH577XRegDefault[CAL_REGS_CIRCLE] */

/* expected calibration register contents of both sensors */
const uint8_t KTH577XRegDefault[70] = {
    0x40, 0x05, 0x04, 0x00, 0x04, 0x00, 0x00, 0x01, 0xba, 0xf0,
    0x09, 0x6e, 0x0c, 0x25, 0x18, 0x82, 0x3c, 0x4f, 0x80, 0x37,
    0x80, 0x42, 0x80, 0xf0, 0x82, 0x6e, 0x8f, 0xf5, 0x7d, 0x9c,
    0x80, 0xed, 0x90, 0x51, 0x80, 0x03, 0x7d, 0x89, 0x8f, 0x0a,
    0x82, 0x97, 0x80, 0xdc, 0x8d, 0xb1, 0x82, 0xe2, 0x81, 0x8a,
    0x8e, 0xb9, 0x7e, 0x3a, 0x81, 0xcd, 0x90, 0x8e, 0x7e, 0x8f,
    0x7e, 0x17, 0x90, 0xb5, 0x82, 0x38, 0x7e, 0xd7, 0x8e, 0xd7
};

uint8_t KTH577XInit(void)
{
    uint8_t left[2] = {0};
    uint8_t right[2] = {0};

    KTH577XReadReg(KTH577X_REG_SETUP, left, right, 2);
    left[0] |= SETUP_LEFT_BITS;
    left[1] |= SETUP_LOW_BITS;
    right[0] &= ~SETUP_LEFT_BITS;
    right[1] |= SETUP_LOW_BITS;
    KTH577XWriteReg(KTH577X_REG_SETUP, left, right, 2);
    return 0;
}

uint8_t KTH577XReadDataIIC_DUAL(uint8_t length, uint16_t wait)
{
    uint8_t i;

    iic_start_dual();
    iic_send_byte_dual(KTH577XAddress | I2C_READ);
    DIAG_DUAL_STAGE(DIAG_ACK_READ_ADDRESS);
    if (iic_wait_ack_dual()) {
        iic_stop_dual();
        return 1;
    }
    delay_us(wait);
    if (length == KTH577X_MEASURE_BYTES) {
        for (i = 0; i < 3; i++) {
            iic_read_byte_dual(&axis_data_left[i], &axis_data_right[i]);
            iic_ack_dual();
        }
        iic_read_byte_dual(&axis_data_left[3], &axis_data_right[3]);
        iic_nack_dual();
    } else if (length == KTH577X_RAW_BYTES) {
        for (i = 0; i < 3; i++) {
            iic_read_byte_dual(axis_data_left, axis_data_right);
            iic_ack_dual();
        }
        for (i = 0; i < 6; i++) {
            iic_read_byte_dual(&axis_raw_left[i], &axis_raw_right[i]);
            iic_ack_dual();
        }
        for (i = 0; i < 4; i++) {
            iic_read_byte_dual(&axis_data_left[i], &axis_data_right[i]);
            iic_ack_dual();
        }
    } else {
        return 0;
    }
    iic_stop_dual();
    return 0;
}

uint8_t KTH577XReadMeasureDataIIC_SINGLE(uint8_t sensor)
{
    uint8_t i;
    uint8_t *measure;
    int byte;

    iic_bus_select(sensor ? SENSOR_RIGHT : SENSOR_LEFT);
    iic_start();
    iic_send_byte(KTH577XAddress);
    if (sensor == SENSOR_LEFT)
        measure = axis_data_left;
    else
        measure = axis_data_right;
    if (iic_wait_ack() == 1) {
#line 111
        IIC_FAIL_PRINTF("iic error %s %d\r\n", __func__, __LINE__);
        return 1;
    }
    iic_send_byte(KTH577X_CMD_MEASURE);
    if (iic_wait_ack() == 1) {
#line 118
        IIC_FAIL_PRINTF("iic error %s %d %x\r\n", __func__, __LINE__, KTH577X_CMD_MEASURE);
        return 1;
    }
    iic_start();
    iic_send_byte(KTH577XAddress | I2C_READ);
    if (iic_wait_ack() == 1) {
#line 126
        IIC_FAIL_PRINTF("iic error %s %d\r\n", __func__, __LINE__);
        return 1;
    }
    delay_us(20);
    for (i = 0; i < KTH577X_MEASURE_BYTES; i++) {
        byte = iic_read_byte();
        if (i == 3) {
            if (sensor == SENSOR_LEFT)
                axis_data_left[i] = byte;
            else
                axis_data_right[i] = byte;
            iic_nack();
        } else {
            measure[i] = byte;
            iic_ack();
        }
    }
    iic_stop();
    return 0;
}

uint8_t KTH577XReadRaweDataIIC(uint8_t sensor)
{
    uint8_t i;
    uint8_t *measure;
    int byte;
    uint8_t *raw;

    iic_bus_select(sensor ? SENSOR_RIGHT : SENSOR_LEFT);
    iic_start();
    iic_send_byte(KTH577XAddress);
    if (sensor == SENSOR_LEFT)
        raw = axis_raw_left;
    else
        raw = axis_raw_right;
    if (sensor == SENSOR_LEFT)
        measure = axis_data_left;
    else
        measure = axis_data_right;
    if (iic_wait_ack() == 1) {
#line 680
        IIC_FAIL_PRINTF("iic error %s %d\r\n", __func__, __LINE__);
        return 1;
    }
    iic_send_byte(KTH577X_CMD_READ_RAW);
    if (iic_wait_ack() == 1) {
#line 687
        IIC_FAIL_PRINTF("iic error %s %d %x\r\n", __func__, __LINE__, KTH577X_CMD_READ_REG);
        return 1;
    }
    iic_start();
    iic_send_byte(KTH577XAddress | I2C_READ);
    if (iic_wait_ack() == 1) {
#line 695
        IIC_FAIL_PRINTF("iic error %s %d\r\n", __func__, __LINE__);
        return 1;
    }
    delay_us(80);
    iic_read_byte();
    iic_ack();
    iic_read_byte();
    iic_ack();
    iic_read_byte();
    iic_ack();
    for (i = 0; i < 6; i++) {
        raw[i] = iic_read_byte();
        iic_ack();
    }
    for (i = 0; i < KTH577X_MEASURE_BYTES; i++) {
        byte = iic_read_byte();
        if (i == 3) {
            if (sensor == SENSOR_LEFT)
                axis_data_left[i] = byte;
            else
                axis_data_right[i] = byte;
            iic_nack();
        } else {
            measure[i] = byte;
            iic_ack();
        }
    }
    iic_stop();
    return 0;
}

uint8_t KTH577XReadReg(uint8_t reg, uint8_t *left, uint8_t *right, uint8_t len)
{
    iic_bus_select(SENSOR_LEFT);
    KTH577XReadRegIIC_SINGAL(reg, left, len);
    iic_bus_select(SENSOR_RIGHT);
    KTH577XReadRegIIC_SINGAL(reg, right, len);
    delay_ms(5);
    return 0;
}

uint8_t KTH577XReadRegAll(void)
{
    uint8_t i;
    _Bool left_update = 1;

    KTH577XReadReg(KTH577X_REG_FIRST, original_left.bytes, original_right.bytes, CAL_REGS_CTRL);
    KTH577XReadReg(KTH577X_REG_CAL_CTRL, original_left.bytes + CAL_REGS_CTRL, original_right.bytes + CAL_REGS_CTRL, CAL_REGS_CENTER - CAL_REGS_CTRL);
    KTH577XReadReg(KTH577X_REG_CENTER_X, original_left.bytes + CAL_REGS_CENTER, original_right.bytes + CAL_REGS_CENTER, CAL_REGS_ANTI - CAL_REGS_CENTER);
    KTH577XReadReg(KTH577X_REG_ANTI, original_left.bytes + CAL_REGS_ANTI, original_right.bytes + CAL_REGS_ANTI, CAL_REGS_BYTES - CAL_REGS_ANTI);
    printf("left calibration reg data:\r\n");
    for (i = 0; i < CAL_REGS_BYTES; i++)
        printf("%02x ", original_left.bytes[i]);
    printf("\r\n");
    printf("right calibration reg data:\r\n");
    for (i = 0; i < CAL_REGS_BYTES; i++)
        printf("%02x ", original_right.bytes[i]);
    printf("\r\n");
    if (original_left.bytes[CAL_REGS_CIRCLE] == CIRCLE_FIRST_DEFAULT) {
        uint8_t matched;
        uint8_t index;

        matched = 0;
        while (matched != CAL_REGS_BYTES - CAL_REGS_CIRCLE - 1) {
            index = matched;
            matched++;
            if ((KTH577XRegDefault + CAL_REGS_CIRCLE + 1)[index] != (original_left.bytes + CAL_REGS_CIRCLE + 1)[index]) {
                matched = index;
                break;
            }
        }
        left_update = matched < CAL_REGS_BYTES - CAL_REGS_CIRCLE - 1;
    }
    for (i = CAL_REGS_CIRCLE; i < CAL_REGS_BYTES; i++)
        if (KTH577XRegDefault[i] != original_right.bytes[i])
            break;
    if (left_update) {
        printf("left joystick need update\r\n");
        return 1;
    }
    if (i < CAL_REGS_BYTES) {
        printf("right joystick need update\r\n");
        return 1;
    }
    printf("joystick data is new, not need update\r\n");
    return 0;
}


uint8_t KTH577XReadRegIIC_SINGAL(uint8_t reg, uint8_t *reg_bytes, uint8_t len)
{
    int i;

    iic_start();
    iic_send_byte(KTH577XAddress);
    if (iic_wait_ack() == 1) {
#line 210
        IIC_FAIL_PRINTF("iic error %s %d\r\n", __func__, __LINE__);
        return 1;
    }
    iic_send_byte(KTH577X_CMD_READ_REG);
    if (iic_wait_ack() == 1) {
#line 217
        IIC_FAIL_PRINTF("iic error %s %d %x\r\n", __func__, __LINE__, KTH577X_CMD_READ_REG);
        return 1;
    }
    iic_send_byte(reg);
    if (iic_wait_ack() == 1) {
#line 224
        IIC_FAIL_PRINTF("iic error %s %d\r\n", __func__, __LINE__);
        return 1;
    }
    iic_send_byte(len / 2);
    if (iic_wait_ack() == 1) {
#line 231
        IIC_FAIL_PRINTF("iic error %s %d\r\n", __func__, __LINE__);
        return 1;
    }
    iic_start();
    iic_send_byte(KTH577XAddress | I2C_READ);
    if (iic_wait_ack() == 1) {
#line 239
        IIC_FAIL_PRINTF("iic error %s %d\r\n", __func__, __LINE__);
        return 1;
    }
    delay_ms(3);
    iic_read_byte();
    iic_ack();
    for (i = 0; i < len; i++) {
        if (i == len - 1) {
            reg_bytes[i] = iic_read_byte();
            iic_nack();
        } else {
            reg_bytes[i] = iic_read_byte();
            iic_ack();
        }
    }
    iic_stop();
    delay_ms(5);
    return 0;
}

uint8_t KTH577XSendCommandIIC(uint8_t *cmd, uint32_t len)
{
    iic_start_dual();
    iic_send_byte_dual(KTH577XAddress);
    DIAG_DUAL_STAGE(DIAG_ACK_ADDRESS);
    if (iic_wait_ack_dual()) {
        iic_stop_dual();
#line 32
        IIC_FAIL_PRINTF("%s %d\r\n", __func__, __LINE__);
        return 1;
    }
    while (len) {
        iic_send_byte_dual(*cmd);
        DIAG_DUAL_STAGE(DIAG_ACK_COMMAND);
        if (iic_wait_ack_dual()) {
            iic_stop_dual();
#line 40
            IIC_FAIL_PRINTF("%s %d\r\n", __func__, __LINE__);
            return 1;
        }
        cmd++;
        len--;
    }
    return 0;
}

uint8_t KTH577XWriteReg(uint8_t reg, uint8_t *left, uint8_t *right, uint8_t len)
{
    printf("wirte reg : %02x, number : %02x data : ", reg, len / 2);
    iic_bus_select(SENSOR_LEFT);
    KTH577XWriteRegIIC_SIGNAL(reg, left, len);
    iic_bus_select(SENSOR_RIGHT);
    KTH577XWriteRegIIC_SIGNAL(reg, right, len);
    printf("\r\n");
    delay_ms(5);
    return 0;
}

uint8_t KTH577XWriteRegIIC_SIGNAL(uint8_t reg, uint8_t *reg_bytes, uint8_t len)
{
    uint8_t ret;
    uint8_t i;

    iic_start();
    iic_send_byte(KTH577XAddress);
    if (iic_wait_ack() == 1) {
#line 283
        IIC_FAIL_PRINTF(" wait ack fail %s %d\r\n", __func__, __LINE__);
        return 1;
    }
    iic_send_byte(KTH577X_CMD_WRITE_REG);
    if (iic_wait_ack() == 1) {
#line 290
        IIC_FAIL_PRINTF(" wait ack fail %s %d %x\r\n", __func__, __LINE__, KTH577X_CMD_WRITE_REG);
        return 1;
    }
    iic_send_byte(reg);
    if (iic_wait_ack() == 1) {
#line 297
        IIC_FAIL_PRINTF(" wait ack fail %s %d\r\n", __func__, __LINE__);
        return 1;
    }
    iic_send_byte(len / 2);
    if (iic_wait_ack() == 1) {
#line 304
        IIC_FAIL_PRINTF(" wait ack fail %s %d reg %x \r\n", __func__, __LINE__, reg);
        return 1;
    }
    for (i = 0; i < len; i++) {
        iic_send_byte(reg_bytes[i]);
        if (iic_wait_ack() == 1) {
#line 312
            IIC_FAIL_PRINTF(" wait ack fail %s %d\r\n", __func__, __LINE__);
            return 1;
        }
    }
    iic_start();
    iic_send_byte(KTH577XAddress | I2C_READ);
    if (iic_wait_ack() == 1) {
#line 321
        IIC_FAIL_PRINTF(" wait ack fail %s %d\r\n", __func__, __LINE__);
        return 1;
    }
    delay_ms(5);
    if (reg == KTH577X_REG_SETUP)
        delay_ms(5);
    ret = iic_read_byte();
    iic_nack();
    iic_stop();
    delay_ms(5);
    if (ret == KTH577X_WRITE_OK)
        return ret;
    if (ret == KTH577X_WRITE_FAIL)
        printf(" fail ");
    else
        printf(" error ret: %d ", ret);
    return 1;
}

uint8_t KTH577XWriteToEEPROM(void)
{
    int ret;

    iic_start();
    iic_send_byte(KTH577XAddress);
    iic_wait_ack();
    iic_send_byte(KTH577X_CMD_SAVE_EEPROM);
    iic_wait_ack();
    iic_start();
    iic_send_byte(KTH577XAddress | I2C_READ);
    iic_wait_ack();
    delay_ms(25);
    ret = iic_read_byte();
    iic_nack();
    iic_stop();
    if (ret == KTH577X_SAVE_OK)
        printf("save reg success\r\n");
    else if (ret == KTH577X_SAVE_FAIL)
        printf("save reg fail\r\n");
    else
        printf("save error ret %d\r\n", ret);
    delay_ms(5);
    return 0;
}

uint8_t data_reset_all(void)
{
    uint16_t value;
    int i;

    value = 0x0300;
    KTH577XWriteRegIIC_SIGNAL(KTH577X_REG_SETUP, (uint8_t *)&value, 2);
    value = 0;
    KTH577XWriteRegIIC_SIGNAL(KTH577X_REG_CAL_CTRL, (uint8_t *)&value, 2);
    value = 0;
    for (i = 0; i < 4; i++)
        KTH577XWriteRegIIC_SIGNAL(KTH577X_REG_CAL_VALUES + i, (uint8_t *)&value, 2);
    value = 0;
    for (i = 0; i < 14; i++)
        KTH577XWriteRegIIC_SIGNAL(KTH577X_REG_CENTER_X + i, (uint8_t *)&value, 2);
    value = 0;
    for (i = 0; i < 12; i++)
        KTH577XWriteRegIIC_SIGNAL(KTH577X_REG_ANTI + i, (uint8_t *)&value, 2);
    printf("clean all data success\r\n");
    return 0;
}

/* Removed by armlink, its second use keeps the string in .rodata as in the firmware */
void data_clean_report(void)
{
    printf("clean all data success\r\n");
}

void processCalibrationData(unsigned char cmd, unsigned char *cal_data, unsigned short length)
{
    unsigned char *request = cmd <= COMMOD_CAL_LEFT_POINTS ? &left_cal_request : &right_cal_request;
    unsigned short i;

    switch (cmd) {
    case COMMOD_CAL_LEFT_POINTS:
    case COMMOD_CAL_RIGHT_POINTS:
        if (length == CAL_POINTS_LENGTH) {
            memcpy((cmd <= COMMOD_CAL_LEFT_POINTS ? &left_cal : &right_cal)->points, cal_data, CAL_POINTS_LENGTH);
            *request |= CAL_REQUEST_POINTS;
        }
        printf("recive length %d \r\n", length);
        printf("\t");
        for (i = 0; i < length; ) {
            printf("%02x ", cal_data[i]);
            i++;
            if (i % 8 == 0)
                printf("\t");
            if (i % 16 == 0)
                printf("\r\n\t");
        }
        printf("\r\n");
        break;
    case COMMOD_CAL_LEFT_CENTER:
    case COMMOD_CAL_RIGHT_CENTER:
        if (length == sizeof(left_cal.center)) {
            *request |= CAL_REQUEST_CENTER;
            memcpy(&(cmd <= COMMOD_CAL_LEFT_POINTS ? &left_cal : &right_cal)->center, cal_data, sizeof(left_cal.center));
        }
        printf("recive length %d \r\n", length);
        printf("\t");
        for (i = 0; i < length; ) {
            printf("%02x ", cal_data[i]);
            i++;
            if (i % 8 == 0)
                printf("\t");
            if (i % 16 == 0)
                printf("\r\n\t");
        }
        printf("\r\n");
        break;
    case COMMOD_CAL_LEFT:
    case COMMOD_CAL_RIGHT:
        left_cal_request = 0;
        left_cal_written = 0;
        right_cal_request = 0;
        right_cal_written = 0;
        break;
    }
}
