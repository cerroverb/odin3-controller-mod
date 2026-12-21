/* All off builds the stock image byte for byte (mod/README.md). */
#ifndef MOD_CONFIG_H
#define MOD_CONFIG_H

#ifndef MOD_RECOVERY
#define MOD_RECOVERY 0
#endif

#ifndef MOD_TX_DMA
#define MOD_TX_DMA 0
#endif

/* The stick read takes 7 to 10 byte times at 115200, so it ends near the end of the previous frame. */
#ifndef MOD_TX_LEAD_BYTES
#define MOD_TX_LEAD_BYTES 8
#endif

#ifndef MOD_DIAG
#define MOD_DIAG 0
#endif

/* The GENI host UART hands bytes over only after an idle gap, so reports during a switch hold the reply back. */
#ifndef MOD_LINK_QUIET
#define MOD_LINK_QUIET 0
#endif

#ifndef MOD_STICK_ASYNC
#define MOD_STICK_ASYNC 0
#endif

/* Longest frame is 65 bytes, the diag status reply 189, with MOD_STICK_ASYNC 197. */
#if MOD_DIAG && MOD_STICK_ASYNC
#define USART1_DMA_TX_SIZE 200
#elif MOD_DIAG
#define USART1_DMA_TX_SIZE 192
#else
#define USART1_DMA_TX_SIZE 72
#endif

#ifndef MOD_LINK_SPEED
#define MOD_LINK_SPEED 0
#endif

#ifndef MOD_FAST_I2C
#define MOD_FAST_I2C 0
#endif

/* Replaces the stock delay_us(8) of the stick read, 0 keeps it. */
#ifndef MOD_I2C_DELAY
#define MOD_I2C_DELAY 0
#endif

#ifndef MOD_I2C_SAMPLE_LATE
#define MOD_I2C_SAMPLE_LATE 0
#endif

/* One ADC scan of both channels takes about 53 us, so a trigger every 11 us gains nothing. */
#ifndef MOD_ADC_TRIGGER_SCAN
#define MOD_ADC_TRIGGER_SCAN 0
#endif

#ifndef MOD_LOOP_IDLE
#define MOD_LOOP_IDLE 0
#endif

/* Each missed acknowledge prints 26 characters on USART0, 2.26 ms per failed read. */
#ifndef MOD_QUIET_I2C
#define MOD_QUIET_I2C 0
#endif

#ifndef MOD_FRAME_CRC
#define MOD_FRAME_CRC 0
#endif

/* Without the 1 ms floor the line never idles and the GENI host UART loses bytes. */
#ifndef MOD_CRC_CAP
#define MOD_CRC_CAP 0
#endif

#ifndef MOD_KEY_FAST
#define MOD_KEY_FAST 0
#endif

/* Change 11: both receive parsers drop a frame that pauses for RX_GAP_MS (src/protocol/usart_it.c). */
#ifndef MOD_RX_GAP
#define MOD_RX_GAP 0
#endif

/* Change 10: the ADC interrupt below USART1, whose bytes it held back at 1000000 baud (src/drivers/adc_config.c). */
#ifndef MOD_ADC_IRQ_LOW
#define MOD_ADC_IRQ_LOW 0
#endif

/* The tests calibrate their timing on the device rate of the step 7 image e8f99940 (no floor, no reply pad). */
#ifndef MOD_STEP7_REBUILD
#define MOD_STEP7_REBUILD 0
#endif

#if MOD_STEP7_REBUILD && (MOD_FRAME_CRC || !MOD_STICK_ASYNC)
#error "MOD_STEP7_REBUILD rebuilds the change 7 image without the report CRC"
#endif
#if MOD_RX_GAP && !MOD_RECOVERY
#error "MOD_RX_GAP restarts the frame decoder of the recovery layer (MOD_RECOVERY)"
#endif
#if MOD_ADC_IRQ_LOW && !MOD_LINK_SPEED
#error "MOD_ADC_IRQ_LOW is for the faster link of change 3 (MOD_LINK_SPEED)"
#endif
#if MOD_TX_DMA && !MOD_RECOVERY
#error "MOD_TX_DMA needs MOD_RECOVERY: no image without the recovery layer may be flashed"
#endif
#if MOD_LINK_SPEED && !MOD_TX_DMA
#error "MOD_LINK_SPEED is built on change 2 (MOD_TX_DMA): the switch waits for the DMA transmit path"
#endif
#if MOD_FAST_I2C && !MOD_RECOVERY
#error "MOD_FAST_I2C needs MOD_RECOVERY: no image without the recovery layer may be flashed"
#endif
#if MOD_I2C_DELAY && !MOD_RECOVERY
#error "MOD_I2C_DELAY needs MOD_RECOVERY: no image without the recovery layer may be flashed"
#endif
#if MOD_I2C_SAMPLE_LATE && !MOD_FAST_I2C
#error "MOD_I2C_SAMPLE_LATE changes the bit loop of change 4 (MOD_FAST_I2C)"
#endif
#if MOD_QUIET_I2C && !MOD_RECOVERY
#error "MOD_QUIET_I2C needs MOD_RECOVERY: no image without the recovery layer may be flashed"
#endif
#if MOD_ADC_TRIGGER_SCAN && !MOD_RECOVERY
#error "MOD_ADC_TRIGGER_SCAN needs MOD_RECOVERY: no image without the recovery layer may be flashed"
#endif
#if MOD_LOOP_IDLE && !MOD_LINK_SPEED
#error "MOD_LOOP_IDLE scales the transmit lead with the link rate of change 3 (MOD_LINK_SPEED)"
#endif
#if MOD_DIAG && !MOD_TX_DMA
#error "MOD_DIAG times the transmit waits of change 2 (MOD_TX_DMA)"
#endif
#if MOD_DIAG && MOD_FAST_I2C
#error "MOD_DIAG counts the acknowledge waits of the stock stick read (iic.c), not those of change 4"
#endif
#if MOD_STICK_ASYNC && !(MOD_I2C_DELAY && MOD_QUIET_I2C && MOD_LINK_SPEED) || MOD_STICK_ASYNC && (MOD_FAST_I2C || MOD_LOOP_IDLE)
#error "MOD_STICK_ASYNC cuts the 4i stick read into steps: it needs MOD_I2C_DELAY, MOD_QUIET_I2C and MOD_LINK_SPEED, without MOD_FAST_I2C and MOD_LOOP_IDLE"
#endif
#if MOD_LINK_QUIET && !MOD_LINK_SPEED
#error "MOD_LINK_QUIET holds reports back during a switch of change 3 (MOD_LINK_SPEED)"
#endif
#if MOD_FRAME_CRC && !MOD_LINK_SPEED
#error "MOD_FRAME_CRC is asked for with the link speed request of change 3 (MOD_LINK_SPEED)"
#endif
#if MOD_CRC_CAP && !(MOD_FRAME_CRC && MOD_STICK_ASYNC)
#error "MOD_CRC_CAP keeps the report floor of change 7 (MOD_STICK_ASYNC) with change 8 (MOD_FRAME_CRC)"
#endif
#if MOD_KEY_FAST && !(MOD_STICK_ASYNC && MOD_FRAME_CRC)
#error "MOD_KEY_FAST sends key edges from the report path of change 7 (MOD_STICK_ASYNC), only with the CRC of change 8"
#endif
#if MOD_I2C_DELAY && (MOD_I2C_DELAY < 1 || MOD_I2C_DELAY > 7)
#error "MOD_I2C_DELAY is 1 to 7, below the stock delay_us(8)"
#endif

#endif
