/* Starts a measurement on both sensors and reads it back. */
#include "i2c_kth.h"

uint8_t KTH577XReadMeasureData(void)
{
    uint8_t cmd = KTH577X_CMD_MEASURE;

    if (KTH577XSendCommandIIC(&cmd, 1) || KTH577XReadDataIIC_DUAL(KTH577X_MEASURE_BYTES, 20))
        return 1;
    return 0;
}
