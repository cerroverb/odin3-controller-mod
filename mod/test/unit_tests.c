/* SPDX-License-Identifier: BSD-3-Clause */
/* Decoder cases follow test_legacy() in test/test_proto.c of AYNThorOS/thor-gamepad-mcu (commit 8b3df3f, BSD-3-Clause). */
#include <stdint.h>
#include "../src/recovery/legacy_rx.h"
#include "../src/recovery/boot_record.h"

struct test_result {
    uint32_t checks;
    uint32_t failures;
    uint32_t failed_lines[16];
};

static struct test_result *result;

#define CHECK(c) do {                                                   \
        result->checks++;                                               \
        if (!(c)) {                                                     \
            if (result->failures < 16)                                  \
                result->failed_lines[result->failures] = __LINE__;      \
            result->failures++;                                         \
        }                                                               \
    } while (0)

static unsigned int encode(uint8_t *out, uint8_t seq, uint8_t cmd, const uint8_t *data, unsigned int len)
{
    unsigned int i;
    uint8_t x;

    out[0] = 0xA5;
    out[1] = 0xD3;
    out[2] = 0x5A;
    out[3] = 0x3D;
    out[4] = seq;
    out[5] = cmd;
    out[6] = (uint8_t)len;
    out[7] = (uint8_t)(len >> 8);
    for (i = 0; i < len; i++)
        out[8 + i] = data[i];
    x = 0;
    for (i = 4; i < 8 + len; i++)
        x ^= out[i];
    out[8 + len] = x;
    return 9 + len;
}

static void rx_reset(struct legacy_rx *d)
{
    d->state = 0;
    d->xor = 0;
    d->cmd = 0;
    d->data0 = 0;
    d->len = 0;
    d->pos = 0;
}

static int feed(struct legacy_rx *d, const uint8_t *buf, unsigned int n)
{
    unsigned int i;
    int frames = 0;

    for (i = 0; i < n; i++)
        frames += legacy_rx_byte(d, buf[i]);
    return frames;
}

static void test_legacy_rx(void)
{
    static uint8_t buf[300];
    static uint8_t data[290];
    struct legacy_rx d;
    unsigned int n, i;

    data[0] = 0xE9;
    n = encode(buf, 5, 0x01, data, 1);
    CHECK(n == 10);
    CHECK(buf[9] == (5 ^ 1 ^ 1 ^ 0 ^ 0xE9));
    rx_reset(&d);
    CHECK(feed(&d, buf, n) == 1);
    CHECK(d.cmd == 0x01 && d.len == 1 && d.data0 == 0xE9);

    buf[n - 1] ^= 1;
    rx_reset(&d);
    CHECK(feed(&d, buf, n) == 0);

    buf[0] = 0xA5;
    buf[1] = 0xA5;
    buf[2] = 0xD3;
    buf[3] = 0x00;
    n = 4 + encode(&buf[4], 7, 0x01, data, 1);
    rx_reset(&d);
    CHECK(feed(&d, buf, n) == 1);
    CHECK(d.data0 == 0xE9);

    for (i = 0; i < 20; i++)
        data[i] = (uint8_t)(0xE9 + i);
    n = encode(buf, 9, 0x01, data, 20);
    rx_reset(&d);
    CHECK(feed(&d, buf, n) == 1);
    CHECK(d.len == 20 && d.data0 == 0xE9);

    /* McuProtocolMain accepts it too. */
    n = encode(buf, 3, 0x01, data, 0);
    rx_reset(&d);
    CHECK(feed(&d, buf, n) == 1);
    CHECK(d.len == 0);

    for (i = 0; i < 280; i++)
        data[i] = (uint8_t)i;
    n = encode(buf, 1, 0x02, data, 279);
    rx_reset(&d);
    CHECK(feed(&d, buf, n) == 1);
    n = encode(buf, 1, 0x02, data, 280);
    rx_reset(&d);
    CHECK(feed(&d, buf, n) == 0);

    data[0] = 0x05;
    n = encode(buf, 1, 0x01, data, 9);
    data[0] = 0xE9;
    n += encode(&buf[n], 2, 0x01, data, 1);
    rx_reset(&d);
    CHECK(feed(&d, buf, n) == 2);
    CHECK(d.data0 == 0xE9);
}

static void record_clear(struct boot_record *r)
{
    uint32_t *w = (uint32_t *)r;
    unsigned int i;

    for (i = 0; i < sizeof(*r) / 4; i++)
        w[i] = 0;
}

static void test_boot_record(void)
{
    struct boot_record r;
    unsigned int boot;
    int handover = 0;

    record_clear(&r);
    CHECK(boot_record_on_reset(&r, RCU_RSTSCK_PORRSTF) == 0);
    CHECK(r.magic == BOOT_RECORD_MAGIC && r.boot_failures == 0 && r.boot_count == 1 && r.link_pending == 1);
    CHECK(r.reset_flags == RCU_RSTSCK_PORRSTF);

    for (boot = 1; boot <= 6; boot++) {
        handover = boot_record_on_reset(&r, RCU_RSTSCK_FWDGTRSTF);
        CHECK(handover == (boot == 6));
    }
    CHECK(r.boot_failures == 0);

    /* The bootloader may clear the reset flags. */
    record_clear(&r);
    boot_record_on_reset(&r, RCU_RSTSCK_PORRSTF);
    for (boot = 1; boot <= 5; boot++)
        CHECK(boot_record_on_reset(&r, 0) == 0);
    CHECK(r.boot_failures == 5);
    CHECK(boot_record_on_reset(&r, 0) == 1);

    record_clear(&r);
    boot_record_on_reset(&r, RCU_RSTSCK_PORRSTF);
    for (boot = 1; boot <= 10; boot++) {
        boot_record_link_up(&r);
        CHECK(boot_record_on_reset(&r, 0) == 0);
    }
    CHECK(r.boot_failures == 0 && r.boot_count == 11);

    boot_record_link_up(&r);
    boot_record_fault(&r, 0x08004000u, 0x08005001u);
    CHECK(boot_record_on_reset(&r, 0) == 0);
    CHECK(r.boot_failures == 1 && r.fault_pending == 0 && r.fault_pc == 0x08004000u);

    boot_record_healthy(&r);
    CHECK(r.boot_failures == 0);

    for (boot = 1; boot <= 5; boot++)
        boot_record_on_reset(&r, RCU_RSTSCK_FWDGTRSTF);
    CHECK(r.boot_failures == 5);
    CHECK(boot_record_on_reset(&r, RCU_RSTSCK_PORRSTF) == 0);
    CHECK(r.boot_failures == 0 && r.boot_count == 1);

    for (boot = 1; boot <= 5; boot++)
        boot_record_on_reset(&r, RCU_RSTSCK_FWDGTRSTF);
    r.boot_count ^= 0x10;
    CHECK(boot_record_on_reset(&r, RCU_RSTSCK_FWDGTRSTF) == 0);
    CHECK(r.boot_failures == 1 && r.boot_count == 1);
}

#if MOD_LINK_SPEED
static void test_link_speed_rx(void)
{
    static uint8_t buf[32];
    static const uint8_t request[] = { 0xF1, 0x40, 0x42, 0x0F, 0x00, 0x77 };
    struct legacy_rx d;
    unsigned int n;

    rx_reset(&d);
    n = encode(buf, 9, 0x01, request, 5);
    CHECK(feed(&d, buf, n) == 1);
    CHECK(d.cmd == 0x01 && d.len == 5 && d.data0 == 0xF1);
    CHECK(d.data_head[0] == 0x40 && d.data_head[1] == 0x42 && d.data_head[2] == 0x0F && d.data_head[3] == 0x00);

    rx_reset(&d);
    n = encode(buf, 10, 0x01, request, 6);
    CHECK(feed(&d, buf, n) == 1);
    CHECK(d.len == 6 && d.data_head[3] == 0x00);

    rx_reset(&d);
    n = encode(buf, 11, 0x01, request, 5);
    buf[n - 1] ^= 0x01;
    CHECK(feed(&d, buf, n) == 0);
}
#endif

void test_main(struct test_result *out)
{
    result = out;
    test_legacy_rx();
    test_boot_record();
#if MOD_LINK_SPEED
    test_link_speed_rx();
#endif
}
