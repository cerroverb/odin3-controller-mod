/* SPDX-License-Identifier: BSD-3-Clause */
/*
 * Ported from legacy_decode() in src/proto.c of AYNThorOS/thor-gamepad-mcu
 * (https://github.com/AYNThorOS/thor-gamepad-mcu, commit 8b3df3f,
 * Copyright (c) 2026, The ThorOS Project, BSD-3-Clause, see LICENSE-ThorOS).
 */
#ifndef LEGACY_RX_H
#define LEGACY_RX_H

#include <stdint.h>
#include "../include/mod_config.h"

/* Limit of the stock parser McuProtocolMain, so both accept the same frames. */
#define LEGACY_MAX_LEN 279u

struct legacy_rx {
    uint8_t state;
    uint8_t xor;
    uint8_t cmd;
    uint8_t data0;
    uint16_t len;
    uint16_t pos;
#if MOD_FRAME_CRC
    uint8_t data_head[5];
#elif MOD_LINK_SPEED
    uint8_t data_head[4];
#endif
};

int legacy_rx_byte(struct legacy_rx *d, uint8_t b);

#endif
