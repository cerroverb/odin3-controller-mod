/* SPDX-License-Identifier: BSD-3-Clause */
/*
 * Ported from AYNThorOS/thor-gamepad-mcu
 * (https://github.com/AYNThorOS/thor-gamepad-mcu, commit 8b3df3f, src/cmd.c
 * baud_poll() and FAST_LINK_MAX_ERRORS, src/link.c link_set_baud() and the
 * line error count of USART1_IRQHandler, docs/PROTOCOL.md 0x06 SET_BAUD;
 * Copyright (c) 2026, The ThorOS Project, BSD-3-Clause, see
 * ../recovery/LICENSE-ThorOS).
 */
#ifndef LINK_SPEED_H
#define LINK_SPEED_H

#include <stdint.h>
#include "../recovery/legacy_rx.h"

/* Unused by the stock firmware, so a stock image never answers it. */
#define COMMOD_LINK_SPEED 0xF1u
#define LINK_SPEED_OK 0u
#define LINK_SPEED_REFUSED 1u

#define LINK_RATE_DEFAULT 115200u
/* TGP_BAUD_COMMIT_MS of ThorOS */
#define LINK_COMMIT_MS 200u
/* FAST_LINK_MAX_ERRORS of ThorOS */
#define LINK_MAX_ERRORS 4u

#if MOD_LOOP_IDLE
/* Same lead time at every rate, so a faster link adds no wait before the stick read. */
extern uint16_t link_tx_lead_bytes;
#endif

/* Before the received byte is read, which would clear the error flags. */
void link_speed_line_check(void);
void link_speed_frame(const struct legacy_rx *frame);
void link_speed_poll(void);
#if MOD_FRAME_CRC
#include <stddef.h>

#define LINK_FLAG_REPORT_CRC 0x01u
#define REPORT_CRC_BYTES 2u

extern uint8_t link_report_crc;
/* Returns the new checksum index. */
uint16_t link_report_crc_append(uint8_t *frame);
uint16_t crc16_itu_t(uint16_t seed, const uint8_t *src, size_t len);
#endif

#if MOD_LINK_QUIET
int link_speed_switching(void);
#endif

#endif
