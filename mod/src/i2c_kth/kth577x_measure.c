/* Starts a measurement on both sensors and reads it back. */
#include "../include/mod_config.h"
#include "i2c_kth.h"

#if MOD_I2C_DELAY
static uint8_t read_measure_data(void)
#else
uint8_t KTH577XReadMeasureData(void)
#endif
{
    uint8_t cmd = KTH577X_CMD_MEASURE;

    if (KTH577XSendCommandIIC(&cmd, 1) || KTH577XReadDataIIC_DUAL(KTH577X_MEASURE_BYTES, 20))
        return 1;
    return 0;
}

#if MOD_I2C_DELAY
/* Fallback of change 4, the stock read with a shorter wait */
uint8_t KTH577XReadMeasureData(void)
{
    uint16_t stock_delay = kth57cc_iic_00_left.delay;
    uint8_t ret;

    kth57cc_iic_00_left.delay = MOD_I2C_DELAY;
    kth57cc_iic_01_right.delay = MOD_I2C_DELAY;
    ret = read_measure_data();
    kth57cc_iic_00_left.delay = stock_delay;
    kth57cc_iic_01_right.delay = stock_delay;
    return ret;
}
#endif
