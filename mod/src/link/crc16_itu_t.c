/*
 * Copyright (c) 2017 Intel Corporation.
 *
 * SPDX-License-Identifier: Apache-2.0
 */
/* crc16_itu_t of subsys/crc/crc16_sw.c, zephyrproject-rtos/zephyr commit 0c5af6f (LICENSE-Zephyr), without __weak */
#include "../include/mod_config.h"

#if MOD_FRAME_CRC

#include "link_speed.h"

uint16_t crc16_itu_t(uint16_t seed, const uint8_t *src, size_t len)
{
	for (; len > 0; len--) {
		seed = (seed >> 8U) | (seed << 8U);
		seed ^= *src;
		++src;
		seed ^= (seed & 0xffU) >> 4U;
		seed ^= seed << 12U;
		seed ^= (seed & 0xffU) << 5U;
	}

	return seed;
}

#endif
