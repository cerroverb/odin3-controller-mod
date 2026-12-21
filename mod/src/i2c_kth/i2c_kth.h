#ifndef I2C_KTH_H
#define I2C_KTH_H

#include <stdint.h>
#include "../include/odin3_mcu.h"
#include "../include/mod_config.h"

/* One bit-banged I2C bus: pin operations and the half-bit delay (delay_us loops). */
typedef struct {
    const char *name;
    uint32_t id;
    void (*scl_high)(void);
    void (*scl_low)(void);
    void (*sda_high)(void);
    void (*sda_low)(void);
    int (*sda_read)(void);
    void (*sda_in)(void);
    void (*sda_out)(void);
    uint16_t delay;
} iic_bus_t;

extern iic_bus_t kth57cc_iic_00_left;     /* PA0 SCL, PA1 SDA */
extern iic_bus_t kth57cc_iic_01_right;    /* PA4 SCL, PA5 SDA */
extern iic_bus_t *volatile kth57cc_iic_current; /* bus used by the single-bus functions */

void delay_us(uint16_t count);

void iic_ack(void);
void iic_ack_dual(void);
void iic_nack(void);
void iic_nack_dual(void);
int iic_read_byte(void);
void iic_read_byte_dual(uint8_t *left, uint8_t *right);
void iic_send_byte(uint8_t txd);
void iic_send_byte_dual(uint8_t txd);
void iic_start(void);
void iic_start_dual(void);
void iic_stop(void);
void iic_stop_dual(void);
uint8_t iic_wait_ack(void);
uint8_t iic_wait_ack_dual(void);


extern uint8_t KTH577XAddress;  /* KTH577X I2C address byte (0x50, write) */
#define I2C_READ 0x01                   /* read bit of the address byte */

/* KTH577X commands (first byte after the address) */
#define KTH577X_CMD_WRITE_REG 0xA0      /* register, word count, data; status byte 0 ok, 2 fail */
#define KTH577X_CMD_READ_REG 0xA1       /* register, word count; one status byte, then the data */
#define KTH577X_CMD_SAVE_EEPROM 0xA2    /* status byte 0x10 success, 0x11 fail */
#define KTH577X_CMD_MEASURE 0xB0        /* x and y, big endian */
#define KTH577X_CMD_READ_RAW 0xB1       /* 3 bytes, 3 raw words, then x and y */
#define KTH577X_WRITE_OK 0
#define KTH577X_WRITE_FAIL 2
#define KTH577X_SAVE_OK 0x10
#define KTH577X_SAVE_FAIL 0x11
#define KTH577X_MEASURE_BYTES 4         /* KTH577XReadDataIIC_DUAL read lengths */
#define KTH577X_RAW_BYTES 13

int puts(const char *s);

/* Debug line of a missing acknowledge (USART0, polled, about 2.3 ms per line at 115200). */
#if MOD_QUIET_I2C
#define IIC_FAIL_PRINTF(...) ((void)0)
#else
#define IIC_FAIL_PRINTF(...) printf(__VA_ARGS__)
#endif

uint8_t KTH577XReadDataIIC_DUAL(uint8_t mode, uint16_t wait);
uint8_t KTH577XReadMeasureData(void);
uint8_t KTH577XReadReg(uint8_t reg, uint8_t *left, uint8_t *right, uint8_t len);
uint8_t KTH577XSendCommandIIC(uint8_t *cmd, uint32_t len);
uint8_t KTH577XWriteReg(uint8_t reg, uint8_t *left, uint8_t *right, uint8_t len);

#endif
