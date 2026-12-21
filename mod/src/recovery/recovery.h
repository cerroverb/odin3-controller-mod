/* SPDX-License-Identifier: BSD-3-Clause */
/*
 * Ported from AYNThorOS/thor-gamepad-mcu
 * (https://github.com/AYNThorOS/thor-gamepad-mcu, commit 8b3df3f, docs/DESIGN.md
 * section 7, src/system.c, src/main.c; Copyright (c) 2026, The ThorOS Project,
 * BSD-3-Clause, see LICENSE-ThorOS).
 */
#ifndef RECOVERY_H
#define RECOVERY_H

#include <stdint.h>

#define HOST_TIMEOUT_MS 30000u
#define HEALTHY_UPTIME_MS 10000u

/* Runs before __main initialises RW and ZI data, so it must not use them. */
void recovery_reset_entry(void);
/* Handles 0xE9 inside the interrupt, so a hung main loop can still be reflashed. */
void recovery_rx_byte(uint8_t byte);
#if MOD_RX_GAP
/* Change 11: drops the frame the decoder is in. */
void recovery_rx_restart(void);
#endif
void recovery_poll(void);
/* Feeds only when the 1 ms time base moved, so a stopped time base still resets. */
void recovery_feed_watchdog(void);
/* Without the info page the stock bootloader stays resident. */
void enter_bootloader(void);

#endif
