/* SPDX-License-Identifier: BSD-3-Clause */
/*
 * Ported from boot_check(), boot_mark_link_up(), boot_mark_healthy(),
 * fault_record() and the struct noinit of src/system.c in
 * AYNThorOS/thor-gamepad-mcu (https://github.com/AYNThorOS/thor-gamepad-mcu,
 * commit 8b3df3f, Copyright (c) 2026, The ThorOS Project, BSD-3-Clause, see
 * LICENSE-ThorOS).
 */
#ifndef BOOT_RECORD_H
#define BOOT_RECORD_H

#include <stdint.h>

#define BOOT_RECORD_MAGIC 0x54474E49u

#define BOOTLOADER_AFTER 6u

/* RCU_RSTSCK bits, GD32E23x user manual */
#define RCU_RSTSCK_PORRSTF   (1u << 27)
#define RCU_RSTSCK_FWDGTRSTF (1u << 29)
#define RCU_RSTSCK_WWDGTRSTF (1u << 30)

struct boot_record {
    uint32_t magic;
    uint32_t boot_failures;
    uint32_t fault_pending;
    uint32_t fault_pc;
    uint32_t fault_lr;
    uint32_t boot_count;
    uint32_t link_pending;
    uint32_t reset_flags;
    uint32_t seal;
};

/* A reset before the previous boot heard the host counts as failed, so a hang before the link also escalates. */
int boot_record_on_reset(struct boot_record *r, uint32_t rstsck);
void boot_record_link_up(struct boot_record *r);
void boot_record_healthy(struct boot_record *r);
void boot_record_fault(struct boot_record *r, uint32_t pc, uint32_t lr);

#endif
