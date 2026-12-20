#include <string.h>
#include "diag.h"

#if MOD_DIAG

#include "../include/odin3_mcu.h"
#include "../i2c_kth/i2c_kth.h"

#define SYSTICK_LOAD (*(volatile unsigned int *)0xE000E014u)
#define SYSTICK_VAL (*(volatile unsigned int *)0xE000E018u)
#define STICK_BYTES 4               /* x and y of one sensor, KTH577X_MEASURE_BYTES */
#define SENSORS 2

struct diag_ack_counts {
    uint32_t waits;
    uint32_t polls;
    uint16_t fails;
    uint16_t polls_max;
};

struct diag_sensor_counts {
    struct diag_ack_counts ack[DIAG_ACK_STAGES];
    uint32_t unchanged;
    uint32_t all_ones;              /* read returned FF FF FF FF (SDA never pulled low) */
};

struct diag_counts {
    uint32_t window_start_ms;
    uint32_t stick_reads;
    uint32_t stick_read_fails;
    uint32_t read_cycles_min;
    uint32_t read_cycles_max;
    uint64_t read_cycles_sum;
    uint32_t tx_waits;
    uint64_t tx_wait_cycles_sum;
    uint32_t debug_chars;
    uint32_t debug_chars_dropped;
    struct diag_sensor_counts sensor[SENSORS];
};

uint8_t diag_dual_stage;
volatile uint32_t diag_printf_calls;
static struct diag_counts diag;
static uint8_t last_stick[SENSORS][STICK_BYTES];

static uint32_t diag_cycles(void)
{
    uint32_t ticks, value;

    do {
        ticks = mcu_ticks;
        value = SYSTICK_VAL;
    } while (ticks != mcu_ticks);
    return ticks * (SYSTICK_LOAD + 1) + SYSTICK_LOAD - value;
}

static uint32_t diag_cycles_since(uint32_t start)
{
    uint32_t now = diag_cycles();

    if (now >= start)
        return now - start;
    return now + MCU_TICKS_WRAP * (SYSTICK_LOAD + 1) - start;
}

void diag_ack(uint8_t stage, uint8_t sensor, uint8_t polls, uint8_t failed)
{
    struct diag_ack_counts *ack = &diag.sensor[sensor].ack[stage];

    ack->waits++;
    ack->polls += polls;
    if (polls > ack->polls_max)
        ack->polls_max = polls;
    if (failed)
        ack->fails++;
}

void diag_debug_char(uint8_t dropped)
{
    if (dropped)
        diag.debug_chars_dropped++;
    else
        diag.debug_chars++;
}

static void diag_check_stick(uint8_t sensor, const uint8_t *data)
{
    static const uint8_t ones[STICK_BYTES] = { 0xFF, 0xFF, 0xFF, 0xFF };

    if (memcmp(data, last_stick[sensor], STICK_BYTES) == 0)
        diag.sensor[sensor].unchanged++;
    if (memcmp(data, ones, STICK_BYTES) == 0)
        diag.sensor[sensor].all_ones++;
    memcpy(last_stick[sensor], data, STICK_BYTES);
}

#if MOD_STICK_ASYNC
/* Separate from diag_stick_read so the diag images without MOD_STICK_ASYNC keep their measured bytes. */
static uint32_t diag_read_start;

void diag_stick_read_begin(void)
{
    diag_read_start = diag_cycles();
}

void diag_stick_read_end(uint8_t failed)
{
    uint32_t cycles = diag_cycles_since(diag_read_start);

    if (diag.stick_reads == 0 || cycles < diag.read_cycles_min)
        diag.read_cycles_min = cycles;
    if (cycles > diag.read_cycles_max)
        diag.read_cycles_max = cycles;
    diag.read_cycles_sum += cycles;
    diag.stick_reads++;
    if (failed) {
        diag.stick_read_fails++;
    } else {
        diag_check_stick(SENSOR_LEFT, axis_data_left);
        diag_check_stick(SENSOR_RIGHT, axis_data_right);
    }
}
#else
uint8_t diag_stick_read(void)
{
    uint32_t start = diag_cycles();
    uint8_t failed = KTH577XReadMeasureData();
    uint32_t cycles = diag_cycles_since(start);

    if (diag.stick_reads == 0 || cycles < diag.read_cycles_min)
        diag.read_cycles_min = cycles;
    if (cycles > diag.read_cycles_max)
        diag.read_cycles_max = cycles;
    diag.read_cycles_sum += cycles;
    diag.stick_reads++;
    if (failed) {
        diag.stick_read_fails++;
    } else {
        diag_check_stick(SENSOR_LEFT, axis_data_left);
        diag_check_stick(SENSOR_RIGHT, axis_data_right);
    }
    return failed;
}
#endif

void diag_tx_wait(unsigned int bytes_left)
{
    uint32_t start = diag_cycles();

    uart1_tx_wait(bytes_left);
    diag.tx_wait_cycles_sum += diag_cycles_since(start);
    diag.tx_waits++;
}

static uint8_t *put_le16(uint8_t *out, uint32_t value)
{
    out[0] = (uint8_t)value;
    out[1] = (uint8_t)(value >> 8);
    return out + 2;
}

static uint8_t *put_le32(uint8_t *out, uint32_t value)
{
    return put_le16(put_le16(out, value), value >> 16);
}

static uint8_t *put_le64(uint8_t *out, uint64_t value)
{
    return put_le32(put_le32(out, (uint32_t)value), (uint32_t)(value >> 32));
}

#if MOD_STICK_ASYNC
/* Exact in 32 bits for windows up to 71 minutes. */
static uint32_t per_second(uint32_t count, const uint8_t *out)
{
    uint32_t window_ms = out[0] | (uint32_t)out[1] << 8 | (uint32_t)out[2] << 16 | (uint32_t)out[3] << 24;

    if (window_ms == 0)
        return 0;
    return count / window_ms * 1000 + count % window_ms * 1000 / window_ms;
}
#endif

/* Layout in mod/README.md, diagnostic images. */
void diag_status_write(uint8_t *out)
{
    struct diag_counts snap;
    uint32_t printf_calls;
    uint8_t *pos = out;
    uint32_t primask = __builtin_arm_rsr("primask");
    unsigned int s, k;

    __builtin_arm_wsr("primask", 1);
    snap = diag;
    printf_calls = diag_printf_calls;
    memset(&diag, 0, sizeof(diag));
    diag_printf_calls = 0;
    diag.window_start_ms = mcu_time_ms;
    __builtin_arm_wsr("primask", primask);

    pos = put_le32(pos, mcu_time_ms - snap.window_start_ms);
    pos = put_le32(pos, snap.stick_reads);
    pos = put_le32(pos, snap.stick_read_fails);
    pos = put_le32(pos, snap.read_cycles_min);
    pos = put_le32(pos, snap.read_cycles_max);
    pos = put_le64(pos, snap.read_cycles_sum);
    pos = put_le32(pos, snap.tx_waits);
    pos = put_le64(pos, snap.tx_wait_cycles_sum);
    pos = put_le32(pos, printf_calls);
    pos = put_le32(pos, snap.debug_chars);
    pos = put_le32(pos, snap.debug_chars_dropped);
    for (s = 0; s < SENSORS; s++)
        for (k = 0; k < DIAG_ACK_STAGES; k++) {
            pos = put_le32(pos, snap.sensor[s].ack[k].waits);
            pos = put_le32(pos, snap.sensor[s].ack[k].polls);
            pos = put_le16(pos, snap.sensor[s].ack[k].fails);
            pos = put_le16(pos, snap.sensor[s].ack[k].polls_max);
        }
    for (s = 0; s < SENSORS; s++) {
        pos = put_le32(pos, snap.sensor[s].unchanged);
        pos = put_le32(pos, snap.sensor[s].all_ones);
    }
#if MOD_STICK_ASYNC
    pos = put_le32(pos, per_second(snap.stick_reads - snap.stick_read_fails, out));
    put_le32(pos, per_second(snap.tx_waits, out));
#endif
}

#endif
