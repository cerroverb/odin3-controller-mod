/* SPDX-License-Identifier: BSD-3-Clause */
/* Ported from AYNThorOS/thor-gamepad-mcu, see link_speed.h. */
#include "../include/mod_config.h"

#if MOD_LINK_SPEED

#include "link_speed.h"
#include "../drivers/gd32e23x.h"
#include "../include/odin3_mcu.h"

#define LINE_ERRORS (USART_STAT_PERR | USART_STAT_FERR | USART_STAT_NERR | USART_STAT_ORERR)
/* The reply leaves the line well inside this (15 bytes, 1.3 ms at 115200). */
#define REPLY_TIMEOUT_MS 5u
/* At least 1 ms, longer than the last character at 115200 (87 us). */
#define IDLE_STEPS 2u
#define REQUEST_RATE_BYTES 4u
/* The host UART hands over 4-byte receive transfers: 3 more bytes complete the one holding the reply's tail. */
#define REPLY_PAD_BYTES 3u

void sendCmdData0Buf(unsigned char cmd, unsigned char data0, const unsigned char *buf, unsigned short length);

/* BAUD 625, 313, 156, 78, 72 at 72 MHz, at most 0.16 % off. */
static const uint32_t link_rates[] = { LINK_RATE_DEFAULT, 230400u, 460800u, 921600u, 1000000u };

enum { LINK_IDLE, LINK_COMMIT };

static volatile uint8_t frames_seen;
static volatile uint16_t line_errors;
static volatile uint16_t errors_at_frame;
static volatile uint8_t request_pending;
static volatile uint32_t request_rate;
static uint32_t link_rate = LINK_RATE_DEFAULT;
#if MOD_FRAME_CRC
static volatile uint8_t request_flags;
uint8_t link_report_crc;
#endif
static uint8_t link_state;
static uint8_t frames_at_switch;
static uint32_t switch_ms;
#if MOD_LOOP_IDLE
uint16_t link_tx_lead_bytes = MOD_TX_LEAD_BYTES;
#endif

void link_speed_line_check(void)
{
    uint32_t errors = USART_STAT(USART1) & LINE_ERRORS;

    if (errors) {
        USART_INTC(USART1) = errors;    /* same bit positions in INTC */
        line_errors++;
    }
}

void link_speed_frame(const struct legacy_rx *frame)
{
    frames_seen++;
    errors_at_frame = line_errors;
    if (frame->cmd != FRAME_CMD_COMMOD || frame->data0 != COMMOD_LINK_SPEED || frame->len < 1u + REQUEST_RATE_BYTES)
        return;
    request_rate = frame->data_head[0] | (uint32_t)frame->data_head[1] << 8 | (uint32_t)frame->data_head[2] << 16 |
                   (uint32_t)frame->data_head[3] << 24;
#if MOD_FRAME_CRC
    request_flags = frame->len >= 2u + REQUEST_RATE_BYTES ? frame->data_head[REQUEST_RATE_BYTES] : 0u;
#endif
    request_pending = 1;
}

static int link_rate_supported(uint32_t rate)
{
    unsigned int i;

    for (i = 0; i < sizeof(link_rates) / sizeof(link_rates[0]); i++)
        if (link_rates[i] == rate)
            return 1;
    return 0;
}

static void link_set_rate(uint32_t rate)
{
    usart_disable(USART1);
    usart_baudrate_set(USART1, rate);
    usart_enable(USART1);
    link_rate = rate;
#if MOD_FRAME_CRC
    link_report_crc = rate != LINK_RATE_DEFAULT && (request_flags & LINK_FLAG_REPORT_CRC);
#endif
#if MOD_LOOP_IDLE
    link_tx_lead_bytes = (uint16_t)(MOD_TX_LEAD_BYTES * rate / LINK_RATE_DEFAULT);
#endif
}

/* Returns 0 when the reply did not leave the line in time. */
static int link_reply(uint8_t status, uint32_t rate)
{
#if MOD_FRAME_CRC
    uint8_t reply[2 + REQUEST_RATE_BYTES];
#else
    uint8_t reply[1 + REQUEST_RATE_BYTES];
#endif
    uint32_t start;
#if !MOD_STEP7_REBUILD
    unsigned int pad;
#endif

    reply[0] = status;
    reply[1] = (uint8_t)rate;
    reply[2] = (uint8_t)(rate >> 8);
    reply[3] = (uint8_t)(rate >> 16);
    reply[4] = (uint8_t)(rate >> 24);
#if MOD_FRAME_CRC
    reply[5] = status == LINK_SPEED_OK && rate != LINK_RATE_DEFAULT ? request_flags & LINK_FLAG_REPORT_CRC : 0u;
#endif
    uart1_tx_wait(0);
    while (usart_flag_get(USART1, USART_FLAG_TBE) == RESET)
        ;
    start = mcu_time_ms;
    while (mcu_time_ms - start < IDLE_STEPS)
        ;
    usart_flag_clear(USART1, USART_FLAG_TC);
    sendCmdData0Buf(FRAME_CMD_COMMOD, COMMOD_LINK_SPEED, reply, sizeof(reply));
#if !MOD_STEP7_REBUILD
    for (pad = 0; pad < REPLY_PAD_BYTES; pad++)
        uart1_send_byte(0);
#endif
    uart1_tx_wait(0);
    start = mcu_time_ms;
    while (usart_flag_get(USART1, USART_FLAG_TC) == RESET)
        if (mcu_time_ms - start >= REPLY_TIMEOUT_MS)
            return 0;
    return 1;
}

static void link_request(uint32_t rate)
{
    if (!link_rate_supported(rate)) {
        link_reply(LINK_SPEED_REFUSED, rate);
        return;
    }
    if (!link_reply(LINK_SPEED_OK, rate))
        return;
    frames_at_switch = frames_seen;
    link_set_rate(rate);
    switch_ms = mcu_time_ms;
    link_state = rate == LINK_RATE_DEFAULT ? LINK_IDLE : LINK_COMMIT;
}

#if MOD_FRAME_CRC
uint16_t link_report_crc_append(uint8_t *frame)
{
    uint16_t length = frame[FRAME_LEN_L] | frame[FRAME_LEN_H] << 8;
    uint16_t crc;

    frame[FRAME_LEN_L] = (uint8_t)(length + REPORT_CRC_BYTES);
    frame[FRAME_LEN_H] = (uint8_t)((length + REPORT_CRC_BYTES) >> 8);
    crc = crc16_itu_t(0, &frame[FRAME_SEQ], FRAME_DATA - FRAME_SEQ + length);
    frame[FRAME_DATA + length] = (uint8_t)crc;
    frame[FRAME_DATA + length + 1] = (uint8_t)(crc >> 8);
    return FRAME_DATA + length + REPORT_CRC_BYTES;
}
#endif

#if MOD_LINK_QUIET
int link_speed_switching(void)
{
    return link_state == LINK_COMMIT;
}
#endif

void link_speed_poll(void)
{
    if (request_pending) {
        request_pending = 0;
        link_request(request_rate);
        return;
    }
    if (link_state == LINK_COMMIT) {
        if (frames_seen != frames_at_switch) {
            link_state = LINK_IDLE;
        } else if (mcu_time_ms - switch_ms > LINK_COMMIT_MS) {
            link_set_rate(LINK_RATE_DEFAULT);
            link_state = LINK_IDLE;
        }
        return;
    }
    if (link_rate != LINK_RATE_DEFAULT && (uint16_t)(line_errors - errors_at_frame) >= LINK_MAX_ERRORS) {
        errors_at_frame = line_errors;
        link_set_rate(LINK_RATE_DEFAULT);
    }
}

#endif
