/* Change 4, the stock dual byte transfers without pin calls inside a byte, same edges and waits (mod/README.md) */
#include "../include/mod_config.h"

#if MOD_FAST_I2C

#include "../drivers/gd32e23x.h"
#include "i2c_kth.h"

#define BUS (*kth57cc_iic_current)
#define BUS0 kth57cc_iic_00_left
#define BUS1 kth57cc_iic_01_right

#define SCL_BOTH (GPIO_PIN_0 | GPIO_PIN_4)  /* iic00_scl_*, iic01_scl_* */
#define SDA_LEFT GPIO_PIN_1                 /* iic00_sda_* */
#define SDA_RIGHT GPIO_PIN_5                /* iic01_sda_* */

void iic_send_byte_dual(uint8_t txd)
{
    uint8_t t;

    BUS0.sda_out();
    BUS1.sda_out();
    GPIO_BC(GPIOA) = SCL_BOTH;
    for (t = 0; t < 8; t++) {
        if (txd & 0x80)
            GPIO_BOP(GPIOA) = SDA_LEFT | SDA_RIGHT;
        else
            GPIO_BC(GPIOA) = SDA_LEFT | SDA_RIGHT;
        delay_us(BUS.delay);
        GPIO_BOP(GPIOA) = SCL_BOTH;
        delay_us(BUS.delay);
        delay_us(BUS.delay);
        GPIO_BC(GPIOA) = SCL_BOTH;
        txd <<= 1;
    }
}

void iic_read_byte_dual(uint8_t *left, uint8_t *right)
{
    uint8_t i = 7;
    uint32_t sda;

    BUS0.sda_in();
    BUS1.sda_in();
    /* Stock pin calls for the first bit, the sensor needs that gap after an acknowledge */
    *left <<= 1;
    *right <<= 1;
    BUS0.scl_low();
    BUS1.scl_low();
    delay_us(BUS.delay);
    BUS0.scl_high();
    BUS1.scl_high();
    if (BUS0.sda_read())
        *left |= 1;
    if (BUS1.sda_read())
        *right |= 1;
    delay_us(BUS.delay);
    while (i--) {
        GPIO_BC(GPIOA) = SCL_BOTH;
        delay_us(BUS.delay);
        GPIO_BOP(GPIOA) = SCL_BOTH;
#if MOD_I2C_SAMPLE_LATE
        /* Late sample gives SDA the whole clock to rise through the pull-up */
        delay_us(BUS.delay);
        sda = GPIO_ISTAT(GPIOA);
#else
        sda = GPIO_ISTAT(GPIOA);
#endif
        *left = (uint8_t)(*left << 1 | ((sda & SDA_LEFT) != 0));
        *right = (uint8_t)(*right << 1 | ((sda & SDA_RIGHT) != 0));
#if !MOD_I2C_SAMPLE_LATE
        delay_us(BUS.delay);
#endif
    }
}

#endif
