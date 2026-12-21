#include "../include/odin3_mcu.h"


void joystick_calibration(void)
{
    printf("%s\r\n", __func__);
    KTH577XReadRegAll();
    KTH577XInit();
}
