"""Usage, from mod/: .venv/bin/python -I test/run_tests.py. Exit status 1 when a check fails."""
import binascii
import bisect
import copy
import math
import os
import random
import re
import struct
import subprocess
import sys
from collections import deque

from unicorn import UC_ARCH_ARM, UC_HOOK_CODE, UC_HOOK_MEM_READ, UC_HOOK_MEM_WRITE, UC_MODE_MCLASS, UC_MODE_THUMB, Uc
from unicorn.arm_const import (UC_ARM_REG_IPSR, UC_ARM_REG_LR, UC_ARM_REG_PC, UC_ARM_REG_PRIMASK, UC_ARM_REG_R0,
                               UC_ARM_REG_R1, UC_ARM_REG_R2, UC_ARM_REG_R3, UC_ARM_REG_SP, UC_CPU_ARM_CORTEX_M0)

MOD = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
TC = os.environ.get("TOOLCHAIN", "/opt/odin3-mcu-matchcheck/toolchain") + "/ac6/6.18/bin"
if not os.path.isdir(TC):
    TC = "/var/opt/odin3-mcu-matchcheck/toolchain/ac6/6.18/bin"  # the Ultra
if not os.path.isdir(TC):
    TC = "/run/host" + TC    # the host /var/opt as seen inside the toolbox
CFLAGS = ["--target=arm-arm-none-eabi", "-mcpu=cortex-m0", "-Os", "-fshort-enums", "-fshort-wchar", "-g"]

FLASH_BASE, FLASH_SIZE = 0x08000000, 0x10000
APP_BASE, INFO_PAGE = 0x08002800, 0x08002400
SRAM_BASE, SRAM_SIZE = 0x20000000, 0x2000
BOOT_RECORD = 0x20001200
RETURN_MAGIC = 0x08000100           # inside the bootloader area, never executed by the image
DEVSIG_6K = 0x00060020              # 6 KB SRAM, 32 KB flash (inference for the Odin 3 part)

RCU_CTL0, RCU_CFG0, RCU_RSTSCK = 0x40021000, 0x40021004, 0x40021024
FWDGT_CTL = 0x40003000
FMC_CTL, FMC_ADDR = 0x40022010, 0x40022014
USART0_STAT, USART1_CTL0, USART1_STAT, USART1_RDATA, USART1_TDATA = 0x4001381C, 0x40004400, 0x4000441C, 0x40004424, 0x40004428
USART0_TDATA, USART1_INTC, USART1_BAUD = 0x40013828, 0x40004420, 0x4000440C
STOCK_BAUD = 625        # USART BAUD value for 115200 at 72 MHz
USART_TBE, USART_TC, USART_RBNE, USART_FERR = 1 << 7, 1 << 6, 1 << 5, 1 << 1
GPIOA_CTL, GPIOA_ISTAT, GPIOA_BOP, GPIOA_BC = 0x48000000, 0x48000010, 0x48000018, 0x48000028
GPIOB_ISTAT = 0x48000410
KEY_DPAD_LEFT = 1 << 2      # PB2, low when pressed (read_key), bit 2 of the first report byte
GPIOA_KEY_PINS = 0xFF80     # PA7 to PA15, the key inputs of read_key on GPIOA
SYSTICK_LOAD, SYSTICK_VAL = 0xE000E014, 0xE000E018
NVIC_IPR, SCB_SHPR3 = 0xE000E400, 0xE000ED20
ADC_CTL1, ADC_CTL1_CALIBRATION = 0x40012408, (1 << 2) | (1 << 3)     # CLB and RSTCLB, done at once here
ADC_IRQ, TIMER2_IRQ = 12, 16
THREAD_PRIORITY = 4         # below the four exception priorities of the Cortex-M0
# Line(adc=True), images without change 5: TIMER2 every 11 us, the end of a 53 us scan at the next update
ADC_INTERRUPTS = (("ADC_CMP_IRQHandler", ADC_IRQ, 55.0), ("TIMER2_IRQHandler", TIMER2_IRQ, 11.0))
TIMER2_DMAINTEN, TIMER2_INTF = 0x4000040C, 0x40000410
DMA_CH3CTL, DMA_CH3CNT, DMA_CH3MADDR = 0x40020044, 0x40020048, 0x40020050
NVIC_ISER, SCB_AIRCR = 0xE000E100, 0xE000ED0C
USART1_IRQ = 28
SYSTICK_EXCEPTION = 15
PORRSTF, FWDGTRSTF = 1 << 27, 1 << 29

checks = 0
failures = []


def check(cond, what):
    global checks
    checks += 1
    if not cond:
        failures.append(what)
        print("  FAIL", what)


def read_symbols(map_path, sizes=None):
    syms = {}
    for line in open(map_path):
        m = re.match(r"\s+(\S+)\s+(0x[0-9a-f]{8})\s+(Thumb Code|Data|Number)\s+(\d+)", line)
        if m and m.group(1) not in syms:
            syms[m.group(1)] = int(m.group(2), 16)
            if sizes is not None:
                sizes[m.group(1)] = int(m.group(4))
    return syms


class I2cSensor:
    """Logs every transaction so two images can be compared by what is on the wire."""

    def __init__(self, read_data, nack_at=None, ready_us=0.0, nack_every=None):
        self.read_data = list(read_data)
        self.nack_at = nack_at      # index of the received byte it does not acknowledge (0 = address)
        self.nack_every = nack_every    # it leaves out the acknowledge of every nack_every-th write address
        self.write_addresses = 0
        # STICK_READY_US after the read address acknowledge, SCL edges are not counted and SDA stays low.
        self.ready_us = ready_us
        self.busy_until = None
        self.t = 0.0
        self.log = []
        self.scl = self.sda = 1
        self.state = "idle"
        self.drive_low = False
        self.received = 0           # bytes received since the last STOP
        self.reset_byte()

    def reset_byte(self):
        self.bit = 0
        self.shift = 0

    def poll(self, t):
        """The first byte of a read is ready ready_us after the acknowledge of the read address."""
        self.t = t
        if self.state == "busy" and t >= self.busy_until:
            self.state, self.out = "read", self.read_data.pop(0) if self.read_data else 0xFF
            self.drive_low = not (self.out & 0x80)
            self.reset_byte()

    def update(self, scl, sda, t=0.0):
        self.poll(t)
        if self.state == "busy":
            self.scl, self.sda = scl, sda
            return
        if scl == self.scl and sda != self.sda and scl:
            if sda == 0:
                self.log.append(("start",))
                self.state, self.drive_low = "addr", False
            else:
                self.log.append(("stop",))
                self.state, self.received, self.drive_low = "idle", 0, False
            self.reset_byte()
        elif scl != self.scl:
            if scl:
                self.rising(sda)
            else:
                self.falling()
        self.scl, self.sda = scl, sda

    def rising(self, sda):
        if self.state in ("addr", "write"):
            if self.bit < 8:
                self.shift = (self.shift << 1) | sda
        elif self.state == "read" and self.bit == 8:
            self.log.append(("read", self.out, "ack" if sda == 0 else "nack"))
            self.master_nack = sda == 1
        self.bit += 1

    def falling(self):
        if self.state in ("addr", "write") and self.bit == 8:
            ack = self.received != self.nack_at
            if self.state == "addr" and not self.shift & 1 and self.nack_every:
                self.write_addresses += 1
                ack = ack and self.write_addresses % self.nack_every != 0
            self.log.append(("byte", self.shift, "ack" if ack else "nack"))
            self.drive_low = ack
            if not ack:
                self.state = "ignore"
            elif self.state == "addr" and self.shift & 1:
                self.state = "read_start"
            else:
                self.state = "write"
            self.received += 1
        elif self.state in ("write", "read_start") and self.bit == 9:
            self.drive_low = False
            if self.state == "read_start" and self.ready_us:
                self.state, self.busy_until, self.drive_low = "busy", self.t + self.ready_us, True
                return
            if self.state == "read_start":
                self.state, self.out = "read", self.read_data.pop(0) if self.read_data else 0xFF
                self.drive_low = not (self.out & 0x80)
            self.reset_byte()
        elif self.state == "read":
            if self.bit < 8:
                self.drive_low = not ((self.out << self.bit) & 0x80)
            elif self.bit == 9:
                if self.master_nack:
                    self.state, self.drive_low = "ignore", False
                else:
                    self.out = self.read_data.pop(0) if self.read_data else 0xFF
                    self.drive_low = not (self.out & 0x80)
                self.bit = 0
                return
            else:
                self.drive_low = False


# (SCL pin, SDA pin) of the left and the right stick bus
I2C_PINS = ((0, 1), (4, 5))


def uart_chars(data, tx_bit, rx_bit):
    """Majority of samples 7, 8 and 9 of 16 per bit, as the GD32E23x user manual describes the receiver."""
    bits = [0 if i % 10 == 0 else 1 if i % 10 == 9 else (data[i // 10] >> (i % 10 - 1)) & 1
            for i in range(10 * len(data))]
    end = len(bits) * tx_bit

    def level(t):
        return bits[int(t // tx_bit)] if 0 <= t < end else 1

    def sample(t0, k):
        return sum(level(t0 + (16 * k + j) * rx_bit / 16) for j in (7, 8, 9)) >= 2

    chars, t, high = [], 0.0, True
    while t < end:
        low = not level(t)
        if low and high and not sample(t, 0):
            chars.append((t, sum(sample(t, k) << (k - 1) for k in range(1, 9)), not sample(t, 9)))
            t += (16 * 9 + 10) * rx_bit / 16
            high = False
            continue
        high = not low
        t += rx_bit / 16
    return chars


class Line:
    """Leaves out the TIMER2 and ADC interrupts unless adc is set, and SysTick unless systick is set. With adc a pending
    interrupt preempts a running one of lower priority (NVIC_IPR, SHPR3)."""

    def __init__(self, cycles_per_insn, baud=STOCK_BAUD, systick=False, adc=False):
        self.insns_per_cycle = 1.0 / cycles_per_insn
        self.ms_insns = 72000 * self.insns_per_cycle
        self.next_ms = self.ms_insns
        self.systick = systick
        self.tick_insns = CORE_HZ / SYSTICK_HZ * self.insns_per_cycle
        self.next_tick = self.tick_insns
        self.tick_due = False
        self.baud = baud            # USART1 BAUD
        self.host = deque()         # (arrival time, byte, line error flags, USART1 BAUD that receives it)
        self.host_end = 0.0
        self.rdata = None           # unread byte in USART1 RDATA
        self.rx_errors = 0          # line error flags in USART1 STAT until a write to INTC clears them
        self.overwritten = 0        # received bytes lost because the next one arrived before RDATA was read
        self.tx_start = self.tx_end = 0.0
        self.tx_count = 0
        self.tc_cleared = -1.0
        self.debug_tbe_at = self.debug_free_at = 0.0
        self.debug = bytearray()
        self.sent = []              # (start time, bytes) of every DMA transfer and every byte written to TDATA
        self.in_irq = False
        self.irq_due = False
        us = CORE_HZ / 1e6 * self.insns_per_cycle
        # handler: [exception, period, next time, pending]
        self.periodic = {name: [16 + irq, period_us * us, period_us * us, False]
                         for name, irq, period_us in ADC_INTERRUPTS} if adc else {}
        self.active = []            # (priority, exception) of the running handlers, innermost last

    def char_insns(self, baud):
        return 10 * baud * self.insns_per_cycle

    def host_send(self, now, data, baud=STOCK_BAUD, rx_baud=None):
        """With rx_baud also what USART1 receives of them at that BAUD value."""
        start = max(now, self.host_end)
        sent = [(start + (i + 1) * self.char_insns(baud), b, 0, baud) for i, b in enumerate(data)]
        self.host_end = sent[-1][0]
        if rx_baud is not None:
            sent += [(start + (t + 10 * rx_baud) * self.insns_per_cycle, ch, USART_FERR if ferr else 0, rx_baud)
                     for t, ch, ferr in uart_chars(data, baud, rx_baud)]
        self.host = deque(sorted(list(self.host) + sent))

    def rx_update(self, now):
        while self.host and self.host[0][0] <= now:
            _, b, errors, baud = self.host.popleft()
            if baud != self.baud:
                continue
            if self.rdata is not None:
                self.overwritten += 1
            self.rdata = b
            self.rx_errors |= errors

    def rx_ready(self, now):
        while self.host and self.host[0][0] <= now and self.host[0][3] != self.baud:
            self.host.popleft()
        return self.rdata is not None or (self.host and self.host[0][0] <= now)

    def tx_begin(self, now, count, baud):
        self.tx_start = max(now, self.tx_end)
        self.tx_count = count
        self.tx_end = self.tx_start + count * self.char_insns(baud)

    def dma_left(self, now, baud):
        if now < self.tx_start:
            return self.tx_count
        return max(0, self.tx_count - 1 - int((now - self.tx_start) / self.char_insns(baud)))

    def usart1_stat(self, now, baud):
        self.rx_update(now)
        v = 0
        if now >= self.tx_end - self.char_insns(baud):
            v |= USART_TBE
        if now >= self.tx_end > self.tc_cleared:
            v |= USART_TC
        if self.rdata is not None:
            v |= USART_RBNE
        return v | self.rx_errors

    def debug_write(self, now, ch):
        start = max(now, self.debug_free_at)
        self.debug_tbe_at = start
        self.debug_free_at = start + self.char_insns(STOCK_BAUD)
        self.debug.append(ch)


class Mcu:
    """One emulated MCU with persistent SRAM across resets."""

    def __init__(self, image_path, map_path):
        self.image = open(image_path, "rb").read()
        self.size = {}
        self.sym = read_symbols(map_path, self.size)
        self.uc = Uc(UC_ARCH_ARM, UC_MODE_THUMB | UC_MODE_MCLASS)
        self.uc.ctl_set_cpu_model(UC_CPU_ARM_CORTEX_M0)
        # The stock SystemInit writes 0x08000000 to the address held in VTOR, which is 0 here.
        for base, size in ((0, 0x1000), (FLASH_BASE, FLASH_SIZE), (SRAM_BASE, SRAM_SIZE), (0x1FFFF000, 0x1000),
                           (0x40000000, 0x30000), (0x48000000, 0x2000), (0xE000E000, 0x1000)):
            self.uc.mem_map(base, size)
        self.uc.mem_write(FLASH_BASE, b"\xfe\xe7" * ((INFO_PAGE - FLASH_BASE) // 2))  # bootloader: "b ."
        self.uc.mem_write(INFO_PAGE, struct.pack("<II", 0x5A5AA5A5, 10) + b"\x00" * 1016)  # "application valid"
        self.uc.mem_write(APP_BASE, self.image)
        self.uc.mem_write(0x1FFFF7E0, struct.pack("<I", DEVSIG_6K))
        self.flags = 0
        self.rx = []
        self.count = 0
        self.events = []
        self.tx = bytearray()
        self.dma_frames = []
        self.dma_left_reads = 0
        self.ferr_bytes = 0          # received bytes still to come with a framing error
        self.tc_stuck = False        # USART1 never reports transmission complete
        self.insns_per_ms = 0        # instruction-count time base for mcu_time_ms, 0 = off
        self.sensors = None
        self.odr = 0
        self.pin_events = []
        self.line = None             # Line model of the host link, None = the plain flags above
        self.now = 0                 # instructions since the Line model started
        self.total = 0               # instructions since construction, never reset
        self.cpi = None              # cycles per instruction of the real-time model (SysTick, pin times), None = off
        self.rise_us = 0.0           # SDA rise time through the pull-up after the last driver lets go
        self.released_at = [None, None]
        self.samples = []            # real-time model: times of the GPIOA ISTAT reads
        self.tick_count = False      # real-time model: mcu_ticks follows the SysTick wraps (its interrupt)
        self.key_period_us = None    # Line model: PB2 (dpad left) toggles with this period, None = keys released
        self.key_reads = []          # Line model: (instructions, PB2 pressed) of every GPIOB ISTAT read
        self.keys_released = False   # all key inputs of read_key read high (pull-ups, nobody touching the device)
        self.key_wave = None         # Line model: f(us) -> (GPIOA, GPIOB) key pins held low, None = the flags above
        self.uc.hook_add(UC_HOOK_CODE, self._code)
        self.uc.hook_add(UC_HOOK_MEM_READ, self._read)
        self.uc.hook_add(UC_HOOK_MEM_WRITE, self._write)
        self.primask_insn = self._find_primask_clear()

    def _find_primask_clear(self):
        """Address of "msr primask, r0" (f380 8810) in main."""
        main = self.sym["main"] & ~1
        pos = self.image.find(b"\x80\xf3\x10\x88", main - APP_BASE, main - APP_BASE + 120)
        return APP_BASE + pos if pos >= 0 else None

    def u32(self, addr):
        return struct.unpack("<I", self.uc.mem_read(addr, 4))[0]

    def w32(self, addr, value):
        self.uc.mem_write(addr, struct.pack("<I", value & 0xFFFFFFFF))

    def event(self, name, detail=0):
        self.events.append((self.count, name, detail))

    def _code(self, uc, address, size, user):
        self.count += 1
        self.total += 1
        if self.line:
            self._line_tick(uc)
        if address == self.primask_insn and uc.reg_read(UC_ARM_REG_R0) == 0:
            self.event("primask cleared")
        if self.insns_per_ms and self.count % self.insns_per_ms == 0:
            self.w32(self.sym["mcu_time_ms"], self.u32(self.sym["mcu_time_ms"]) + 1)

    def _irq_priority(self, exception):
        if exception == SYSTICK_EXCEPTION:
            return self.u32(SCB_SHPR3) >> 30
        return self.uc.mem_read(NVIC_IPR + exception - 16, 1)[0] >> 6

    def _preempting_irq(self):
        """(priority, exception, handler) of the pending interrupt that would run now, or None."""
        line = self.line
        pending = [(SYSTICK_EXCEPTION, "SysTick_Handler")] if line.tick_due else []
        if line.rx_ready(self.now):
            pending.append((16 + USART1_IRQ, "USART1_IRQHandler"))
        pending += [(p[0], name) for name, p in line.periodic.items() if p[3]]
        running = [exception for _, exception in line.active]
        pending = [(self._irq_priority(e), e, name) for e, name in pending if e not in running]
        if not pending:
            return None
        best = min(pending)
        return best if best[0] < (line.active[-1][0] if line.active else THREAD_PRIORITY) else None

    def _line_tick(self, uc):
        line = self.line
        if line.periodic:
            self._line_tick_nested(uc)
            return
        self.now += 1
        if line.systick:
            if self.now >= line.next_tick:
                line.next_tick += line.tick_insns
                line.tick_due = True
        elif self.now >= line.next_ms:
            line.next_ms += line.ms_insns
            self.w32(self.sym["mcu_time_ms"], self.u32(self.sym["mcu_time_ms"]) + 1)
        if not line.in_irq and not line.irq_due and line.rx_ready(self.now) and \
                uc.reg_read(UC_ARM_REG_PRIMASK) == 0:
            line.irq_due = True
            uc.emu_stop()
        elif line.tick_due and not line.in_irq and uc.reg_read(UC_ARM_REG_PRIMASK) == 0:
            uc.emu_stop()

    def _line_tick_nested(self, uc):
        line = self.line
        self.now += 1
        if self.now >= line.next_tick:
            line.next_tick += line.tick_insns
            line.tick_due = True
        for p in line.periodic.values():
            if self.now >= p[2]:
                p[2] += p[1]
                p[3] = True
        if uc.reg_read(UC_ARM_REG_PRIMASK) == 0 and self._preempting_irq():
            line.irq_due = True
            uc.emu_stop()

    def _line_irq_nested(self):
        """The preempting interrupt's handler, nesting every interrupt that preempts it in turn."""
        line = self.line
        priority, exception, handler = self._preempting_irq()
        if handler == "SysTick_Handler":
            line.tick_due = False
        elif handler in line.periodic:
            line.periodic[handler][3] = False
        ctx = self.uc.context_save()
        line.active.append((priority, exception))
        self.uc.reg_write(UC_ARM_REG_IPSR, exception)
        self.uc.reg_write(UC_ARM_REG_SP, (self.uc.reg_read(UC_ARM_REG_SP) - 64) & ~7)
        self.uc.reg_write(UC_ARM_REG_LR, RETURN_MAGIC | 1)
        pc = self.sym[handler] | 1
        while True:
            line.irq_due = False
            self.uc.emu_start(pc, RETURN_MAGIC, count=2000000)
            pc = self.uc.reg_read(UC_ARM_REG_PC)
            if pc == RETURN_MAGIC:
                break
            if not line.irq_due:
                raise RuntimeError("%s did not return" % handler)
            self._line_irq_nested()
            pc |= 1
        line.active.pop()
        self.uc.context_restore(ctx)
        line.irq_due = False

    def _line_irq(self):
        """The SysTick or the USART1 interrupt between two instructions: entry with IPSR set, the handler, return."""
        line = self.line
        if line.periodic:
            self._line_irq_nested()
            return
        tick = line.tick_due and not line.irq_due
        handler, exception = ("SysTick_Handler", SYSTICK_EXCEPTION) if tick else ("USART1_IRQHandler", 16 + USART1_IRQ)
        ctx = self.uc.context_save()
        line.in_irq = True
        self.uc.reg_write(UC_ARM_REG_IPSR, exception)
        self.uc.reg_write(UC_ARM_REG_SP, (self.uc.reg_read(UC_ARM_REG_SP) - 64) & ~7)
        self.uc.reg_write(UC_ARM_REG_LR, RETURN_MAGIC | 1)
        self.uc.emu_start(self.sym[handler] | 1, RETURN_MAGIC, count=2000000)
        if self.uc.reg_read(UC_ARM_REG_PC) != RETURN_MAGIC:
            raise RuntimeError("%s did not return" % handler)
        self.uc.context_restore(ctx)
        line.in_irq = False
        if tick:
            line.tick_due = False
        else:
            line.irq_due = False

    def line_call(self, name, sp, limit=20000000):
        """Calls name with the Line model running: the USART1 interrupt comes whenever a byte is due."""
        self.uc.reg_write(UC_ARM_REG_SP, sp)
        self.uc.reg_write(UC_ARM_REG_LR, RETURN_MAGIC | 1)
        pc = self.sym[name] | 1
        start = self.now
        while True:
            self.uc.emu_start(pc, RETURN_MAGIC, count=limit)
            pc = self.uc.reg_read(UC_ARM_REG_PC)
            if pc == RETURN_MAGIC:
                return
            if not (self.line.irq_due or self.line.tick_due) or self.now - start >= limit:
                raise RuntimeError("%s did not return (pc 0x%08x)" % (name, pc))
            self._line_irq()
            pc |= 1

    def line_us(self):
        return self.now * self.cpi / (CORE_HZ / 1e6)

    def now_us(self):
        return self.total * self.cpi / (CORE_HZ / 1e6) if self.cpi else 0.0

    def _track_release(self, ctl, t):
        """Remembers when each SDA line was let go by its last low driver, for the rise time."""
        for bus, ((_, sda), sensor) in enumerate(zip(I2C_PINS, self.sensors)):
            master_low = (ctl >> 2 * sda) & 3 == 1 and not (self.odr >> sda) & 1
            low = sensor.drive_low or master_low
            if low:
                self.released_at[bus] = None
            elif self.released_at[bus] is None:
                self.released_at[bus] = t

    def sensors_attach(self, sensors):
        """Both stick buses idle high, as kth_iic_gpio_init leaves them, with a sensor on each."""
        self.sensors = sensors
        self.odr = 0
        ctl = self.u32(GPIOA_CTL)
        for scl, sda in I2C_PINS:
            self.odr |= (1 << scl) | (1 << sda)
            ctl = (ctl & ~(3 << 2 * scl) & ~(3 << 2 * sda)) | (1 << 2 * scl) | (1 << 2 * sda)
        self.w32(GPIOA_CTL, ctl)
        self.pin_events = []
        self.samples = []
        self.released_at = [-1e9, -1e9]

    def bus_lines(self, ctl):
        lines = []
        for (scl, sda), sensor in zip(I2C_PINS, self.sensors):
            master_out = (ctl >> 2 * sda) & 3 == 1
            master_level = (self.odr >> sda) & 1 if master_out else 1
            lines.append(((self.odr >> scl) & 1, 0 if sensor.drive_low else master_level))
        return lines

    def pins_changed(self, ctl):
        t = self.now_us()
        for bus in range(2):
            for _ in range(2):      # a sensor that answers an edge changes SDA, which it then sees too
                scl, sda = self.bus_lines(ctl)[bus]
                sensor = self.sensors[bus]
                if (scl, sda) == (sensor.scl, sensor.sda):
                    break
                self.pin_events.append((bus, scl, sda, t))
                sensor.update(scl, sda, t)
        self._track_release(ctl, t)

    def _read(self, uc, access, address, size, value, user):
        if self.line and self._line_read(address):
            return
        if address == RCU_CTL0:
            self.w32(address, self.u32(address) | (1 << 1) | (1 << 17) | (1 << 25))
        elif address == RCU_CFG0:
            v = self.u32(address)
            self.w32(address, (v & ~0xC) | ((v & 3) << 2))
        elif address == RCU_RSTSCK:
            self.w32(address, self.flags)
        elif address == ADC_CTL1:
            self.w32(address, self.u32(address) & ~ADC_CTL1_CALIBRATION)
        elif address in (USART0_STAT, USART1_STAT):
            v = USART_TBE | USART_TC
            if address == USART1_STAT and self.tc_stuck:
                v = USART_TBE
            if address == USART1_STAT and self.rx:
                v |= USART_RBNE
                if self.ferr_bytes:
                    v |= USART_FERR
            self.w32(address, v)
        elif address == USART1_RDATA and self.rx:
            self.w32(address, self.rx.pop(0))
            self.ferr_bytes = max(0, self.ferr_bytes - 1)
        elif address == SYSTICK_VAL and self.cpi:
            period = self.u32(SYSTICK_LOAD) + 1
            self.w32(address, (period - 1 - int(self.total * self.cpi)) % period)
        elif self.tick_count and address == self.sym["mcu_ticks"]:
            period = self.u32(SYSTICK_LOAD) + 1
            self.w32(address, int(self.total * self.cpi) // period % MCU_TICKS_WRAP)
        elif address == GPIOA_ISTAT and self.sensors:
            t, ctl = self.now_us(), self.u32(GPIOA_CTL)
            for sensor in self.sensors:
                sensor.poll(t)
            self._track_release(ctl, t)
            self.samples.append(t)
            v = self.odr | (GPIOA_KEY_PINS if self.keys_released else 0)
            if self.key_wave:
                v = self.odr | GPIOA_KEY_PINS & ~self.key_wave(self.line_us())[0]
            for bus, ((_, sda), (_, sda_level)) in enumerate(zip(I2C_PINS, self.bus_lines(ctl))):
                if sda_level and t - self.released_at[bus] < self.rise_us:
                    sda_level = 0       # still rising through the pull-up
                v = (v & ~(1 << sda)) | (sda_level << sda)
            self.w32(address, v)
        elif address == GPIOB_ISTAT and self.key_wave:
            self.w32(address, 0xFFFF & ~self.key_wave(self.line_us())[1])
        elif address == GPIOB_ISTAT and self.key_period_us:
            pressed = int(self.now * self.cpi / (CORE_HZ / 1e6) // self.key_period_us) % 2
            self.key_reads.append((self.now, pressed))
            self.w32(address, 0xFFFF & ~(KEY_DPAD_LEFT if pressed else 0))
        elif address == GPIOB_ISTAT and self.keys_released:
            self.w32(address, 0xFFFF)
        elif address == DMA_CH3CNT and self.dma_left_reads:
            self.dma_left_reads -= 1
            self.w32(address, self.dma_left_reads)

    def _line_read(self, address):
        line, now, baud = self.line, self.now, self.u32(USART1_BAUD)
        if address == USART1_STAT:
            self.w32(address, line.usart1_stat(now, baud))
        elif address == USART1_RDATA:
            line.rx_update(now)
            self.w32(address, line.rdata if line.rdata is not None else 0)
            line.rdata = None
        elif address == USART1_INTC:
            self.w32(address, 0)
        elif address == USART0_STAT:
            self.w32(address, (USART_TBE if now >= line.debug_tbe_at else 0) |
                     (USART_TC if now >= line.debug_free_at else 0))
        elif address == DMA_CH3CNT:
            self.w32(address, line.dma_left(now, baud))
        else:
            return False
        return True

    def _line_write(self, address, value):
        line, now, baud = self.line, self.now, self.u32(USART1_BAUD)
        if address == USART1_INTC:
            if value & USART_TC:
                line.tc_cleared = now
            line.rx_errors &= ~value
        elif address == USART0_TDATA:
            line.debug_write(now, value & 0xFF)
        elif address == USART1_TDATA:
            self.tx.append(value & 0xFF)
            line.tx_begin(now, 1, baud)
            line.sent.append((line.tx_start, bytes([value & 0xFF])))
        elif address == DMA_CH3CTL and value & 1 and not self.u32(DMA_CH3CTL) & 1:
            count = self.u32(DMA_CH3CNT)
            frame = bytes(self.uc.mem_read(self.u32(DMA_CH3MADDR), count))
            self.dma_frames.append(frame)
            line.tx_begin(now, count, baud)
            line.sent.append((line.tx_start, frame))
        elif address == USART1_BAUD:
            line.baud = value
            self.event("baud", value)
        else:
            return False
        return True

    def _write(self, uc, access, address, size, value, user):
        if self.line and self._line_write(address, value):
            return
        if address == RCU_RSTSCK and value & (1 << 24):
            self.flags = 0
        elif address == FWDGT_CTL:
            self.event("fwdgt key", value)
        elif address == FMC_CTL and value & (1 << 6) and not self.u32(FMC_CTL) & (1 << 6):
            page = self.u32(FMC_ADDR) & ~0x3FF
            self.uc.mem_write(page, b"\xff" * 1024)
            self.event("flash erase", page)
        elif FLASH_BASE <= address < FLASH_BASE + FLASH_SIZE:
            self.event("flash store", address)
        elif address == SCB_AIRCR and value == 0x05FA0004:
            self.event("system reset")
            uc.emu_stop()
        elif address == NVIC_ISER and value & (1 << USART1_IRQ):
            self.event("usart1 irq enabled")
        elif address == USART1_CTL0 and value & 1:
            self.event("usart1 enabled")
        elif address == USART1_TDATA:
            self.tx.append(value & 0xFF)
        elif address == USART1_BAUD:
            self.event("baud", value)
        elif self.sensors and address in (GPIOA_BOP, GPIOA_BC):
            if address == GPIOA_BOP:
                self.odr = (self.odr | (value & 0xFFFF)) & ~(value >> 16)
            else:
                self.odr &= ~(value & 0xFFFF)
            self.pins_changed(self.u32(GPIOA_CTL))
        elif self.sensors and address == GPIOA_CTL:
            self.pins_changed(value)
        elif address == DMA_CH3CTL and value & 1:
            self.event("dma start")
            count = self.u32(DMA_CH3CNT)
            self.dma_frames.append(bytes(self.uc.mem_read(self.u32(DMA_CH3MADDR), count)))
            self.w32(DMA_CH3CNT, 0)     # the transfer completes at once unless a test holds it

    def power_on(self):
        """SRAM holds arbitrary values at power-on."""
        self.uc.mem_write(SRAM_BASE, bytes((i * 151 + 7) & 0xFF for i in range(SRAM_SIZE)))
        self.flags = PORRSTF

    def bootloader_reset(self, flags):
        """The stock bootloader runs between resets and zero-fills the first 4 KB (seen on the Thor)."""
        self.uc.mem_write(SRAM_BASE, b"\x00" * 4096)
        self.flags = flags

    def run_reset(self, stop_symbol="joystick_init", limit=3000000):
        sp, pc = struct.unpack_from("<II", self.image, 0)
        self.count = 0
        self.events = []
        self.uc.reg_write(UC_ARM_REG_PRIMASK, 0)
        self.uc.reg_write(UC_ARM_REG_SP, sp)
        self.uc.emu_start(pc, self.sym[stop_symbol] & ~1, count=limit)
        return self.uc.reg_read(UC_ARM_REG_PC)

    def call(self, name, *args, sp=None):
        regs = (UC_ARM_REG_R0, UC_ARM_REG_R1, UC_ARM_REG_R2, UC_ARM_REG_R3)
        for reg, value in zip(regs, args):
            self.uc.reg_write(reg, value)
        if sp is not None:
            self.uc.reg_write(UC_ARM_REG_SP, sp)
        self.uc.reg_write(UC_ARM_REG_LR, RETURN_MAGIC | 1)
        self.count = 0
        self.events = []
        self.uc.emu_start(self.sym[name] | 1, RETURN_MAGIC, count=2000000)
        return self.uc.reg_read(UC_ARM_REG_R0)

    def irq_bytes(self, data, sp):
        """One USART1 interrupt per received byte. Stops after a system reset."""
        for b in data:
            self.rx.append(b)
            self.call("USART1_IRQHandler", sp=sp)
            if any(e[1] == "system reset" for e in self.events):
                return True
        return False

    def first(self, name):
        for count, ev, detail in self.events:
            if ev == name:
                return count, detail
        return None

    def snapshot(self):
        return (self.uc.context_save(), bytes(self.uc.mem_read(SRAM_BASE, SRAM_SIZE)),
                bytes(self.uc.mem_read(0x40000000, 0x30000)), bytes(self.uc.mem_read(INFO_PAGE, 1024)))

    def restore(self, snap):
        ctx, sram, periph, info = snap
        self.uc.context_restore(ctx)
        self.uc.mem_write(SRAM_BASE, sram)
        self.uc.mem_write(0x40000000, periph)
        self.uc.mem_write(INFO_PAGE, info)
        self.rx = []
        self.tx = bytearray()
        self.dma_frames = []
        self.ferr_bytes = 0
        self.tc_stuck = False
        self.insns_per_ms = 0
        self.sensors = None
        self.line = None


def frame(seq, cmd, data):
    body = bytes([seq, cmd, len(data) & 0xFF, len(data) >> 8]) + bytes(data)
    x = 0
    for b in body:
        x ^= b
    return b"\xa5\xd3\x5a\x3d" + body + bytes([x])


def run_unit_tests(name, defines):
    print("unit tests (test/unit_tests.c), %s" % name)
    work = os.path.join(MOD, "work", "unit-" + name)
    os.makedirs(work, exist_ok=True)
    objs = []
    for src in ("test/unit_tests.c", "src/recovery/legacy_rx.c", "src/recovery/boot_record.c"):
        obj = os.path.join(work, os.path.basename(src)[:-2] + ".o")
        subprocess.run([TC + "/armclang"] + CFLAGS + defines + ["-c", os.path.join(MOD, src), "-o", obj], check=True)
        objs.append(obj)
    axf = os.path.join(work, "unit.axf")
    subprocess.run([TC + "/armlink", "--cpu=Cortex-M0", "--library_type=microlib", "--ro_base=0x08002800",
                    "--rw_base=0x20000000", "--entry=test_main", "--map", "--symbols", "--list=" + work + "/unit.map",
                    "-o", axf] + objs, check=True, stdout=subprocess.DEVNULL)
    subprocess.run([TC + "/fromelf", "--bin", "-o", work + "/unit.bin", axf], check=True)
    image = open(work + "/unit.bin", "rb").read()
    sym = read_symbols(work + "/unit.map")
    uc = Uc(UC_ARCH_ARM, UC_MODE_THUMB | UC_MODE_MCLASS)
    uc.ctl_set_cpu_model(UC_CPU_ARM_CORTEX_M0)
    uc.mem_map(FLASH_BASE, FLASH_SIZE)
    uc.mem_map(SRAM_BASE, SRAM_SIZE)
    uc.mem_write(APP_BASE, image)
    result = SRAM_BASE + 0x1800
    uc.mem_write(result, b"\x00" * 72)
    uc.reg_write(UC_ARM_REG_R0, result)
    uc.reg_write(UC_ARM_REG_SP, SRAM_BASE + 0x1F00)
    uc.reg_write(UC_ARM_REG_LR, RETURN_MAGIC | 1)
    uc.emu_start(sym["test_main"] | 1, RETURN_MAGIC, count=20000000)
    n, failed = struct.unpack("<II", uc.mem_read(result, 8))
    lines = struct.unpack("<16I", uc.mem_read(result + 8, 64))[:min(failed, 16)]
    check(n > 0 and failed == 0, "unit tests %s: %d checks, %d failed, lines %s" % (name, n, failed, list(lines)))
    print("  %d checks, %d failed" % (n, failed))


def test_reset_path(mcu, label):
    print("reset path, %s" % label)
    mcu.power_on()
    pc = mcu.run_reset()
    check(pc == mcu.sym["joystick_init"] & ~1, "reached joystick_init (pc 0x%08x)" % pc)
    wd = mcu.first("fwdgt key")
    keys = [d for _, ev, d in mcu.events if ev == "fwdgt key"]
    check(keys[:2] == [0xCCCC, 0x5555] and 0xAAAA in keys, "watchdog started (keys %s)" % [hex(k) for k in keys])
    link = mcu.first("usart1 irq enabled")
    prim = mcu.first("primask cleared")
    check(wd is not None and link is not None and prim is not None and wd[0] < link[0] < prim[0],
          "watchdog before link, link before interrupts on")
    check(mcu.uc.reg_read(UC_ARM_REG_PRIMASK) == 0, "interrupts enabled at joystick_init")
    check(mcu.first("flash erase") is None, "no flash write on a normal boot")
    print("  instructions from reset: watchdog started %d, USART1 interrupt enabled %d, interrupts on %d, "
          "joystick_init %d" % (wd[0], link[0], prim[0], mcu.count))
    rec = struct.unpack("<9I", mcu.uc.mem_read(BOOT_RECORD, 36))
    check(rec[0] == 0x54474E49 and rec[1] == 0 and rec[5] == 1 and rec[6] == 1,
          "boot record after power-on: magic, 0 failures, boot 1, link pending (%s)" % [hex(v) for v in rec])
    return prim[0]


def test_upgrade_request(mcu, snap, sp):
    print("0xE9 in the receive interrupt")
    mcu.restore(snap)
    request = frame(1, 0x01, [0xE9])
    reset = mcu.irq_bytes(request[:-1], sp)
    check(not reset, "no action before the checksum byte")
    mcu.rx.append(request[-1])
    mcu.call("USART1_IRQHandler", sp=sp)
    erase = mcu.first("flash erase")
    rst = mcu.first("system reset")
    check(erase is not None and erase[1] == INFO_PAGE, "info page erased")
    check(rst is not None and erase[0] < rst[0], "then system reset")
    check(bytes(mcu.uc.mem_read(INFO_PAGE, 1024)) == b"\xff" * 1024, "info page blank")
    check(bytes(mcu.uc.mem_read(APP_BASE, len(mcu.image))) == mcu.image and mcu.first("flash store") is None,
          "application untouched")
    print("  instructions in the interrupt of the last byte: erase %d, reset %d" % (erase[0], rst[0]))

    cases = [
        ("bad checksum", frame(2, 0x01, [0xE9])[:-1] + b"\x00", False),
        ("other sub-command", frame(2, 0x01, [0x02]), False),
        ("other command byte", frame(2, 0x02, [0xE9]), False),
        ("0xE9 with extra data", frame(3, 0x01, [0xE9, 0x00, 0x01]), True),
        ("after noise and a broken header", b"\x00\xa5\xa5\xd3\x5a\x00" + frame(4, 0x01, [0xE9]), True),
        ("after a full report-size frame", frame(5, 0x01, [0x05] + [0] * 8) + frame(6, 0x01, [0xE9]), True),
    ]
    for name, data, expect in cases:
        mcu.restore(snap)
        got = mcu.irq_bytes(data, sp)
        check(got == expect and (mcu.first("flash erase") is not None) == expect,
              "%s: bootloader entry %s" % (name, "expected" if expect else "not expected"))


def test_escalation(image, mapf):
    print("failed-boot escalation")
    for label, flags in (("watchdog resets", FWDGTRSTF), ("resets without flags, host never heard", 0)):
        mcu = Mcu(image, mapf)
        mcu.power_on()
        mcu.run_reset()
        erased_at = None
        for boot in range(2, 12):
            mcu.bootloader_reset(flags)
            mcu.run_reset()
            if mcu.first("flash erase"):
                erased_at = boot
                check(mcu.first("system reset") is not None and mcu.first("fwdgt key") is None,
                      "%s: erase and reset before the watchdog and SystemInit" % label)
                print("  %s: info page erased on boot %d after %d instructions" % (label, boot, mcu.first("flash erase")[0]))
                break
        check(erased_at == 7, "%s: bootloader on the 6th failed boot after power-on (got boot %s)" % (label, erased_at))

    mcu = Mcu(image, mapf)
    mcu.power_on()
    mcu.run_reset()
    sp = mcu.uc.reg_read(UC_ARM_REG_SP) - 64
    healthy = True
    for boot in range(2, 12):
        mcu.irq_bytes(frame(boot, 0x01, [0x01]), sp)
        mcu.call("recovery_poll", sp=sp)
        mcu.bootloader_reset(0)
        mcu.run_reset()
        healthy &= mcu.first("flash erase") is None
    check(healthy, "host heard every boot: 10 resets without escalation")

    mcu = Mcu(image, mapf)
    mcu.power_on()
    mcu.run_reset()
    for boot in range(5):
        mcu.bootloader_reset(FWDGTRSTF)
        mcu.run_reset()
    mcu.power_on()
    mcu.run_reset()
    rec = struct.unpack("<8I", mcu.uc.mem_read(BOOT_RECORD, 32))
    check(rec[1] == 0 and mcu.first("flash erase") is None, "power-on clears 5 failed boots")

    print("fault handler")
    sp = mcu.uc.reg_read(UC_ARM_REG_SP) - 64
    frame_addr = sp - 32
    mcu.uc.mem_write(frame_addr, struct.pack("<8I", 0, 0, 0, 0, 0, 0x08005001, 0x08004000, 0x01000000))
    mcu.uc.reg_write(UC_ARM_REG_SP, frame_addr)
    mcu.call("HardFault_Handler")
    rec = struct.unpack("<8I", mcu.uc.mem_read(BOOT_RECORD, 32))
    check(mcu.first("system reset") is not None, "HardFault resets")
    check(rec[2] == 1 and rec[3] == 0x08004000 and rec[4] == 0x08005001, "fault PC and LR recorded")
    mcu.bootloader_reset(0)
    mcu.run_reset()
    rec = struct.unpack("<8I", mcu.uc.mem_read(BOOT_RECORD, 32))
    check(rec[1] == 1, "next boot counts the fault as a failed boot")


def test_poll(mcu, snap, sp, diag_bytes):
    print("main loop part: watchdog feed and receive timeout")
    ms = mcu.sym["mcu_time_ms"]
    mcu.restore(snap)
    mcu.w32(ms, 5)
    mcu.call("recovery_poll", sp=sp)
    first = [d for _, e, d in mcu.events if e == "fwdgt key"]
    mcu.call("recovery_poll", sp=sp)
    second = [d for _, e, d in mcu.events if e == "fwdgt key"]
    mcu.w32(ms, 6)
    mcu.call("recovery_poll", sp=sp)
    third = [d for _, e, d in mcu.events if e == "fwdgt key"]
    check(first == [0xAAAA] and second == [] and third == [0xAAAA], "fed once per time base step")
    mcu.w32(ms, 6)
    mcu.call("delay_ms", 0, sp=sp)
    check([d for _, e, d in mcu.events if e == "fwdgt key"] == [], "delay_ms feeds only when the time base moved")

    mcu.restore(snap)
    mcu.irq_bytes(frame(1, 0x01, [0xF0]), sp)
    mcu.call("recovery_poll", sp=sp)
    reply = mcu.dma_frames[0] if mcu.dma_frames else bytes(mcu.tx)
    length = 26 + diag_bytes
    check(len(reply) == length and reply[5] == 0x01 and reply[8] == 0xF0, "status reply frame: %s" % reply.hex())
    if len(reply) == length:
        count, failed, present, flags, pc, lr = struct.unpack_from("<HBBIII", reply, 9)
        check((count, failed, present, flags) == (1, 0, 1, PORRSTF), "status after power-on: boot 1, 0 failures, "
              "record present, power-on flag (%d %d %d 0x%08x)" % (count, failed, present, flags))

    for label, data, now, expect in (("bytes, no valid frame, 29.999 s", b"\x55\x00", 29999, False),
                                     ("bytes, no valid frame, 30 s", b"\x55\x00", 30000, True),
                                     ("quiet line, 60 s", b"", 60000, False),
                                     ("valid frame heard, 60 s", frame(1, 0x01, [0x01]), 60000, False)):
        mcu.restore(snap)
        mcu.irq_bytes(data, sp)
        mcu.w32(ms, now)
        mcu.call("recovery_poll", sp=sp)
        check((mcu.first("flash erase") is not None) == expect, "receive timeout, %s: bootloader %s"
              % (label, "expected" if expect else "not expected"))


def wire_frames(mcu, snap, sp, use_dma):
    """The frames of three senders, as bytes on the wire."""
    out = []
    report = mcu.sym["joystick_report"]
    for length in (14, 26):
        mcu.restore(snap)
        mcu.uc.mem_write(report, bytes(range(0x30, 0x30 + 26)))
        mcu.call("sendCmdBuf", 2, report, length, sp=sp)
        out.append(mcu.dma_frames[0] if use_dma else bytes(mcu.tx))
    mcu.restore(snap)
    mcu.uc.mem_write(mcu.sym["mcu_fw_version"], b"V10.10.001.01 emulator test\x00")
    mcu.call("processWaitingData", 0x02, sp=sp)
    out.append(mcu.dma_frames[0] if use_dma else bytes(mcu.tx))
    return out


def test_tx_dma(base, dma_images):
    print("report path by DMA: wire bytes against the polled stock path")
    base.power_on()
    base.run_reset()
    sp = base.uc.reg_read(UC_ARM_REG_SP) - 64
    stock = wire_frames(base, base.snapshot(), sp, False)
    print("  frame sizes %s" % [len(f) for f in stock])
    check([len(f) for f in stock[:2]] == [23, 35], "report frames are 23 and 35 bytes")
    for label, dma in dma_images:
        dma.power_on()
        dma.run_reset()
        sp = dma.uc.reg_read(UC_ARM_REG_SP) - 64
        frames = wire_frames(dma, dma.snapshot(), sp, True)
        for i, (a, b) in enumerate(zip(stock, frames)):
            check(a == b and len(a) > 9, "%s: frame %d identical (%d bytes): %s" % (label, i, len(a), a.hex()))

    dma = dma_images[0][1]
    sp = dma.uc.reg_read(UC_ARM_REG_SP) - 64
    snap = dma.snapshot()
    dma.restore(snap)
    report = dma.sym["joystick_report"]
    dma.call("sendCmdBuf", 2, report, 14, sp=sp)
    dma.w32(DMA_CH3CTL, dma.u32(DMA_CH3CTL) | 1)
    dma.w32(DMA_CH3CNT, 10)
    dma.dma_left_reads = 10        # the previous frame still has bytes to go
    dma.dma_frames = []
    dma.call("sendCmdBuf", 2, report, 14, sp=sp)
    check(len(dma.dma_frames) == 1 and dma.dma_left_reads == 0, "a new frame waits for the previous one")
    dma.restore(snap)
    dma.w32(DMA_CH3CTL, dma.u32(DMA_CH3CTL) | 1)
    dma.dma_left_reads = 20
    dma.call("uart1_tx_wait", 8, sp=sp)
    check(dma.dma_left_reads == 8, "uart1_tx_wait(8) returns with 8 bytes left")


# Change 3: rate -> USART1 BAUD value at 72 MHz, as usart_baudrate_set rounds it
LINK_RATES = {230400: 313, 460800: 156, 921600: 78, 1000000: 72}
INSNS_PER_MS = 500      # time base for the waits of the link speed switch (instruction count, not real time)


def link_request(seq, rate, flags=None):
    return frame(seq, 0x01, [0xF1] + list(struct.pack("<I", rate)) + ([] if flags is None else [flags]))


def link_flags(mcu):
    """The flag byte a change 8 image answers after the rate (None: an image without it)."""
    return 0 if "link_report_crc" in mcu.sym else None


def bauds(mcu):
    return [d for _, e, d in mcu.events if e == "baud"]


def link_switch(mcu, snap, sp, rate, flags=None):
    """Request, answer and switch. Returns the reply frame and mcu_time_ms after the switch."""
    mcu.restore(snap)
    mcu.insns_per_ms = INSNS_PER_MS
    mcu.irq_bytes(link_request(1, rate, flags), sp)
    mcu.call("link_speed_poll", sp=sp)
    mcu.insns_per_ms = 0
    return (mcu.dma_frames[-1] if mcu.dma_frames else b""), mcu.u32(mcu.sym["mcu_time_ms"])


def reply_ok(reply, status, rate, flags=None):
    data = bytes([0xF1, status]) + struct.pack("<I", rate) + (b"" if flags is None else bytes([flags]))
    return len(reply) == 9 + len(data) and reply[5:8 + len(data)] == bytes([0x01, len(data), 0]) + data


def poll_at(mcu, sp, now):
    mcu.w32(mcu.sym["mcu_time_ms"], now)
    mcu.call("link_speed_poll", sp=sp)


def check_lead_bytes(mcu, rate):
    if "link_tx_lead_bytes" not in mcu.sym:
        return
    lead = struct.unpack("<H", mcu.uc.mem_read(mcu.sym["link_tx_lead_bytes"], 2))[0]
    check(lead == 8 * rate // 115200, "%d: transmit lead %d bytes (%d expected)" % (rate, lead, 8 * rate // 115200))


def report_sent(mcu, sp):
    """True when joystick_process puts a report frame on the line."""
    mcu.uc.mem_write(mcu.sym["send_report_enable"], b"\x01")
    mcu.sensors_attach((I2cSensor(I2C_LEFT * 10), I2cSensor(I2C_RIGHT * 10)))
    mcu.dma_frames, mcu.tx = [], bytearray()
    mcu.call("joystick_process", sp=sp)
    return any(f[5] == 0x02 for f in mcu.dma_frames)


def check_quiet_switch(mcu, snap, sp, label):
    """Images without MOD_LINK_QUIET keep reporting during the switch."""
    quiet = "link_speed_switching" in mcu.sym
    _, t0 = link_switch(mcu, snap, sp, 1000000)
    state = mcu.snapshot()
    check(report_sent(mcu, sp) != quiet, "%s: %s while the switch waits for the host"
          % (label, "no report" if quiet else "reports"))
    mcu.restore(state)
    mcu.irq_bytes(frame(2, 0x01, [0x02]), sp)
    poll_at(mcu, sp, t0 + 1)
    check(report_sent(mcu, sp), "%s: reports after the host's frame at the new rate" % label)
    mcu.restore(state)
    poll_at(mcu, sp, t0 + 201)
    check(report_sent(mcu, sp), "%s: reports after the fallback to 115200" % label)


def test_link_speed(mcu, snap, sp, label):
    print("link speed (change 3), %s" % label)
    mcu.restore(snap)
    for rate, brr in LINK_RATES.items():
        reply, t0 = link_switch(mcu, snap, sp, rate)
        check(reply_ok(reply, 0, rate, link_flags(mcu)), "%d: OK reply at the old rate: %s" % (rate, reply.hex()))
        dma, baud = mcu.first("dma start"), mcu.first("baud")
        check(bauds(mcu) == [brr] and dma and baud and dma[0] < baud[0],
              "%d: BAUD %s written after the reply (expected %d)" % (rate, bauds(mcu), brr))
        check_lead_bytes(mcu, rate)
        state = mcu.snapshot()
        poll_at(mcu, sp, t0 + 200)
        check(bauds(mcu) == [], "%d: no fallback 200 ms after the switch" % rate)
        poll_at(mcu, sp, t0 + 201)
        check(bauds(mcu) == [STOCK_BAUD], "%d: back to 115200 when no frame came within 200 ms" % rate)
        check_lead_bytes(mcu, 115200)
        mcu.restore(state)
        mcu.irq_bytes(frame(2, 0x01, [0x02]), sp)
        poll_at(mcu, sp, t0 + 1)
        poll_at(mcu, sp, t0 + 1000)
        check(bauds(mcu) == [], "%d: a valid frame at the new rate keeps it" % rate)
        committed = mcu.snapshot()
        check(mcu.irq_bytes(frame(3, 0x01, [0xE9]), sp) and mcu.first("flash erase")[1] == INFO_PAGE,
              "%d: 0xE9 enters the bootloader at the new rate" % rate)
        mcu.restore(state)
        check(mcu.irq_bytes(frame(3, 0x01, [0xE9]), sp), "%d: 0xE9 enters the bootloader during the 200 ms" % rate)
        mcu.restore(committed)
        for n in range(4):
            mcu.rx.append(0x00)
            mcu.ferr_bytes = 1
            mcu.call("USART1_IRQHandler", sp=sp)
            mcu.call("link_speed_poll", sp=sp)
            check(bauds(mcu) == ([STOCK_BAUD] if n == 3 else []),
                  "%d: line error %d: %s" % (rate, n + 1, "back to 115200" if n == 3 else "rate kept"))
        check(mcu.irq_bytes(frame(4, 0x01, [0xE9]), sp), "%d: 0xE9 enters the bootloader after the fallback" % rate)

    check_quiet_switch(mcu, snap, sp, label)

    reply, _ = link_switch(mcu, snap, sp, 1000000)
    mcu.irq_bytes(frame(2, 0x01, [0x02]), sp)
    mcu.call("link_speed_poll", sp=sp)
    for burst in range(2):
        mcu.ferr_bytes = 3
        mcu.irq_bytes(b"\x00\x00\x00", sp)
        mcu.call("link_speed_poll", sp=sp)
        mcu.irq_bytes(frame(5 + burst, 0x01, [0x02]), sp)
        mcu.call("link_speed_poll", sp=sp)
    check(bauds(mcu) == [], "3 line errors, a valid frame, 3 line errors: rate kept")

    mcu.restore(snap)
    mcu.ferr_bytes = 10
    mcu.irq_bytes(b"\x00" * 10, sp)
    mcu.call("link_speed_poll", sp=sp)
    check(bauds(mcu) == [], "at 115200 line errors change nothing")

    for name, rate in (("57600", 57600), ("2000000", 2000000), ("0", 0)):
        reply, _ = link_switch(mcu, snap, sp, rate)
        check(reply_ok(reply, 1, rate, link_flags(mcu)) and bauds(mcu) == [], "rate %s refused, rate unchanged" % name)
    reply, _ = link_switch(mcu, snap, sp, 115200)
    check(reply_ok(reply, 0, 115200, link_flags(mcu)) and bauds(mcu) == [STOCK_BAUD], "115200 accepted (the way back)")
    poll_at(mcu, sp, 100000)
    check(bauds(mcu) == [], "115200 needs no commit")

    mcu.restore(snap)
    mcu.irq_bytes(frame(1, 0x01, [0xF1, 0x40, 0x42]), sp)
    mcu.call("link_speed_poll", sp=sp)
    check(not mcu.dma_frames and bauds(mcu) == [], "a request without 4 rate bytes is ignored")

    mcu.restore(snap)
    mcu.tc_stuck = True
    mcu.insns_per_ms = INSNS_PER_MS
    mcu.irq_bytes(link_request(1, 1000000), sp)
    mcu.call("link_speed_poll", sp=sp)
    check(len(mcu.dma_frames) == 1 and bauds(mcu) == [], "reply never completes: no switch")


LINK_FLAG_REPORT_CRC = 0x01


def crc_xmodem(data):
    """CRC-16/XMODEM (binascii.crc_hqx from 0), the driver's crc_itu_t(0, ...)."""
    return binascii.crc_hqx(bytes(data), 0)


def report_frame(mcu, sp):
    """The report frame joystick_process puts on the line, or None."""
    if not report_sent(mcu, sp):
        return None
    return next(f for f in mcu.dma_frames if f[5] == 0x02)


def crc_report_ok(f):
    return (f is not None and len(f) == 25 and f[:8] == FRAME_HEAD + bytes([f[4], 0x02, 16, 0]) and
            f[22] | f[23] << 8 == crc_xmodem(f[4:22]) and xor(f[4:24]) == f[24])


def xor(data):
    x = 0
    for b in data:
        x ^= b
    return x


def test_report_crc(mcu, snap, sp, label):
    """Change 8: the flag byte of the link speed request turns on the report CRC for that rate only."""
    print("report CRC (change 8), %s" % label)
    for rate in LINK_RATES:
        reply, t0 = link_switch(mcu, snap, sp, rate, LINK_FLAG_REPORT_CRC)
        check(reply_ok(reply, 0, rate, LINK_FLAG_REPORT_CRC), "%d with the CRC flag: reply %s" % (rate, reply.hex()))
        state = mcu.snapshot()
        mcu.irq_bytes(frame(2, 0x01, [0x02]), sp)
        poll_at(mcu, sp, t0 + 1)
        f = report_frame(mcu, sp)
        check(crc_report_ok(f), "%d: report of 25 bytes, length 16, CRC-16/XMODEM and XOR right: %s"
              % (rate, f.hex() if f else None))
        reply, _ = link_switch(mcu, mcu.snapshot(), sp, 115200)
        f = report_frame(mcu, sp)
        check(reply_ok(reply, 0, 115200, 0) and f is not None and len(f) == 23 and xor(f[4:22]) == f[22],
              "%d, then 115200: stock report of 23 bytes" % rate)
        mcu.restore(state)
        poll_at(mcu, sp, t0 + 201)
        fallback = bauds(mcu)
        f = report_frame(mcu, sp)
        check(fallback == [STOCK_BAUD] and f is not None and len(f) == 23,
              "%d: no frame within 200 ms, back to 115200 with stock reports" % rate)
    reply, t0 = link_switch(mcu, snap, sp, 1000000)
    mcu.irq_bytes(frame(2, 0x01, [0x02]), sp)
    poll_at(mcu, sp, t0 + 1)
    f = report_frame(mcu, sp)
    check(reply_ok(reply, 0, 1000000, 0) and f is not None and len(f) == 23, "1000000 without the flag: stock reports")
    for name, rate, status in (("115200", 115200, 0), ("2000000", 2000000, 1)):
        reply, _ = link_switch(mcu, snap, sp, rate, LINK_FLAG_REPORT_CRC)
        f = report_frame(mcu, sp)
        check(reply_ok(reply, status, rate, 0) and f is not None and len(f) == 23,
              "%s with the CRC flag: flag not taken, stock reports" % name)


I2C_LEFT, I2C_RIGHT = [0x12, 0x34, 0x56, 0x78], [0x9A, 0xBC, 0xDE, 0xF0]
I2C_CASES = (("both sensors answer", None, None),
             ("left sensor does not acknowledge its address", 0, None),
             ("right sensor does not acknowledge 0xB0", None, 1),
             ("left sensor does not acknowledge the read address", 2, None))


def measure_read(mcu, nack_left, nack_right):
    mcu.power_on()
    mcu.run_reset()
    sp = mcu.uc.reg_read(UC_ARM_REG_SP) - 64
    sensors = (I2cSensor(I2C_LEFT, nack_left), I2cSensor(I2C_RIGHT, nack_right))
    mcu.uc.mem_write(mcu.sym["axis_data_left"], b"\xee" * 4)
    mcu.uc.mem_write(mcu.sym["axis_data_right"], b"\xee" * 4)
    mcu.sensors_attach(sensors)
    ret = mcu.call("KTH577XReadMeasureData", sp=sp)
    data = (bytes(mcu.uc.mem_read(mcu.sym["axis_data_left"], 4)), bytes(mcu.uc.mem_read(mcu.sym["axis_data_right"], 4)))
    return ret, [x.log for x in sensors], data, mcu.count


def test_stick_read_transactions(base, variants):
    print("stick read (change 4 and its fallbacks): transactions on both buses against the stock path")
    for label, nack_left, nack_right in I2C_CASES:
        stock = measure_read(base, nack_left, nack_right)
        for name, mcu in variants:
            mod = measure_read(mcu, nack_left, nack_right)
            check(stock[:3] == mod[:3], "%s, %s: same result, same transactions, same data (returns %d/%d, data %s/%s)"
                  % (name, label, stock[0], mod[0], [d.hex() for d in stock[2]], [d.hex() for d in mod[2]]))
            print("  %s, %s: stock %d instructions, %d" % (name, label, stock[3], mod[3]))


# Rest data of the step 3 image, the driver reports -(value) with center 0 (rsinput.c, cq8725s-ayn-common.dtsi).
STICK_REST = ([0x04, 0x04, 0x04, 0xD4], [0x04, 0x32, 0x03, 0x1D])
STICK_REST_VALUES = [-4, -212, -50, 227]
STICK_STEP4_VALUES = [257, 1025, 257, 1025]
STICK_READY_US = 12.0
SDA_RISE_US = 1.0
OWNER_CPI = 2.2 * 72 / 91      # the owner's figure: delay_us(8), 91 instructions, about 2.2 us at 72 MHz
STEP4_IMAGE = MOD + "/work/step4-fd11ebf9/odin"


def stick_read_real_time(mcu, cpi, ready_us, rise_us=SDA_RISE_US):
    mcu.power_on()
    mcu.run_reset()
    sp = mcu.uc.reg_read(UC_ARM_REG_SP) - 64
    mcu.sensors_attach(tuple(I2cSensor(data, ready_us=ready_us) for data in STICK_REST))
    mcu.cpi, mcu.rise_us = cpi, rise_us
    mcu.call("data_acquire", sp=sp)
    mcu.cpi = None
    report = struct.unpack("<4h", mcu.uc.mem_read(mcu.sym["joystick_report"] + 6, 8))
    return [-v for v in report], list(mcu.pin_events)


def read_start_gaps(events):
    """Per bus, from the SCL fall that ends the acknowledge of the read address to the first data clock."""
    gaps = []
    for bus in (0, 1):
        ev = [e for e in events if e[0] == bus]
        edges = [(ev[i][1], ev[i][3]) for i in range(1, len(ev)) if ev[i][1] != ev[i - 1][1]]
        rises = [i for i, (scl, _) in enumerate(edges) if scl]
        # 0x50 and 0xB0 with their acknowledge (18 clocks), the repeated START (1), 0x51 and its acknowledge (9)
        gaps.append(edges[rises[28]][1] - edges[rises[27] + 1][1])
    return gaps


def bisect_limit(reads_rest, hi):
    """Largest value (to 0.05) for which reads_rest(value) holds, when it holds for every smaller value."""
    lo = 0.0
    while hi - lo > 0.05:
        mid = (lo + hi) / 2
        if reads_rest(mid):
            lo = mid
        else:
            hi = mid
    return lo


def tolerances(mcu, cpi):
    ready = bisect_limit(lambda t: stick_read_real_time(mcu, cpi, t)[0] == STICK_REST_VALUES, 60.0)
    rise = bisect_limit(lambda t: stick_read_real_time(mcu, cpi, 0.0, rise_us=t)[0] == STICK_REST_VALUES, 10.0)
    return ready, rise


def test_stick_read_real_time(cpi, images):
    print("stick read in real time against the device result of step 4 (sensor ready %.1f us after its read "
          "address, SDA rise %.1f us)" % (STICK_READY_US, SDA_RISE_US))
    for label, run_cpi in (("calibrated", cpi), ("delay_us(8) = 2.2 us", OWNER_CPI)):
        stock_gap = None
        for name, mcu, expect in images:
            values, events = stick_read_real_time(mcu, run_cpi, STICK_READY_US)
            gaps = read_start_gaps(events)
            stock_gap = stock_gap or gaps
            ready, rise = tolerances(mcu, run_cpi)
            check(values == expect, "%s, %.2f cycles per instruction: axes %s (device %s)" % (name, run_cpi, values, expect))
            print("  %s, %s %.2f cycles per instruction: axes %s, read address to first data clock %.1f/%.1f us, "
                  "reads correctly up to a sensor ready time of %.1f us and an SDA rise time of %.2f us"
                  % (name, label, run_cpi, values, gaps[0], gaps[1], ready, rise))
            check(expect != STICK_REST_VALUES or rise >= SDA_RISE_US,
                  "%s: reads correctly with an SDA rise time of %.1f us" % (name, SDA_RISE_US))
            if name.startswith("4a"):
                check(min(gaps) >= min(stock_gap) - 0.1, "change 4 keeps the stock gap before the first data clock")
            if name.startswith("4d"):
                proven_rise = rise
            if name.startswith("4e"):
                check(rise >= proven_rise, "%s: tolerates at least the SDA rise time of 4d (%.2f us, runs on the "
                      "Ultra): %.2f us" % (name, proven_rise, rise))
                check(min(gaps) >= STICK_READY_US + 2, "%s: %.1f us from the read address acknowledge to the "
                      "first data clock, 2 us above the modelled sensor ready time" % (name, min(gaps)))


def main_loop_insns(mcu, sp):
    """Instructions of one main loop pass outside joystick_process (no flags due, empty queue)."""
    total = 0
    for name, args in (("recovery_poll", ()), ("link_speed_poll", ()), ("waiting_queue_process", ()),
                       ("Timer_GetFlag", (0x04,)), ("Timer_GetFlag", (0x40,)), ("Timer_GetFlag", (0x80,))):
        if name in mcu.sym:
            mcu.call(name, *args, sp=sp)
            total += mcu.count
    return total


def report_insns(mcu):
    """joystick_process after set_parameter with debounce 6 and frame_rate 0."""
    mcu.power_on()
    mcu.run_reset()
    sp = mcu.uc.reg_read(UC_ARM_REG_SP) - 64
    mcu.irq_bytes(frame(1, 0x01, [0x05, 0x01] + list(struct.pack(">ii", 6, 0))), sp)
    mcu.call("waiting_queue_process", sp=sp)
    mcu.sensors_attach((I2cSensor(I2C_LEFT * 100), I2cSensor(I2C_RIGHT * 100)))
    mcu.dma_frames = []
    mcu.tx = bytearray()
    mcu.call("joystick_process", sp=sp)
    report = mcu.dma_frames[-1] if mcu.dma_frames else bytes(mcu.tx)
    jp = mcu.count
    rest = main_loop_insns(mcu, sp)
    return report, jp, rest


def irq_insns(mcu):
    mcu.power_on()
    mcu.run_reset()
    sp = mcu.uc.reg_read(UC_ARM_REG_SP) - 64
    mcu.w32(TIMER2_DMAINTEN, 1)
    mcu.w32(TIMER2_INTF, 1)
    mcu.call("TIMER2_IRQHandler", sp=sp)
    timer2 = mcu.count
    adc = 0
    for _ in range(128):
        mcu.call("ADC_CMP_IRQHandler", sp=sp)
        adc += mcu.count
    mcu.call("SysTick_Handler", sp=sp)
    return timer2, adc / 128.0, mcu.count


# Interrupt rates from docs/input-path.md, Cortex-M0 exception entry and return 16 cycles each.
CORE_HZ = 72e6
ADC_SCAN_S = 53e-6
SYSTICK_HZ = 10000.0
TIMER2_PSC, TIMER2_CAR = 0x40000428, 0x4000042C
IRQ_OVERHEAD_CYCLES = 32
STOCK_GAP_S = 2.98e-3       # median report gap at report period 0, measured on the device (armada#808)
# About 31 characters with a 7-digit ms count.
DEBUG_LINE_S = 31 * 10 / 115200.0
# Device rates from docs/device-tests.
DEVICE_RATES_115200 = (("changes 1 to 3 (stock stick read)", 466.0), ("4d delay_us(5)", 509.0),
                       ("6 delay_us(5), changes 5 and 6", 500.0))
DEVICE_RATES_1M = (("changes 1 to 3 (stock stick read)", 695.0), ("4d delay_us(5)", 947.0),
                   ("5 delay_us(5), change 5", 835.0), ("6 delay_us(5), changes 5 and 6", 859.0))
CALIBRATION_ROW = "changes 1 to 3 (stock stick read)"
MATCH_115200 = 0.03     # the 115200 model must give every measured 115200 rate within 3 %


def irq_rates(mcu):
    """TIMER2, ADC end of conversion and SysTick interrupts per second for this image."""
    mcu.power_on()
    mcu.run_reset()
    mcu.call("timer_config", sp=mcu.uc.reg_read(UC_ARM_REG_SP) - 64)
    timer2 = CORE_HZ / ((mcu.u32(TIMER2_PSC) + 1) * (mcu.u32(TIMER2_CAR) + 1))
    return timer2, min(timer2, 1 / ADC_SCAN_S), SYSTICK_HZ


def irq_load(cpi, irqs, rates):
    return sum(rate * (n * cpi + IRQ_OVERHEAD_CYCLES) / CORE_HZ for rate, n in zip(rates, irqs))


def cpu_time(insns, cpi, load):
    return insns * cpi / CORE_HZ / (1 - load)


def report_period(rate, jp_s, rest_s, lead_bytes):
    byte_s = 10.0 / rate
    line_s = 23 * byte_s
    return max(line_s, max(rest_s, line_s - lead_bytes * byte_s) + jp_s)


class ReportPath:
    """Instruction counts and settings of one image for the report rate estimate."""

    def __init__(self, name, mcu, irqs):
        self.name = name
        self.report, self.jp, self.rest = report_insns(mcu)
        self.stick = measure_read(mcu, None, None)[3]
        self.irqs = irqs
        self.rates = irq_rates(mcu)
        self.lead_scaled = "link_tx_lead_bytes" in mcu.sym          # change 6
        self.debug_line = b"C%d S%d D%d F%d" in mcu.image

    def per_second(self, cpi, baud):
        load = irq_load(cpi, self.irqs, self.rates)
        lead = 8 * baud // 115200 if self.lead_scaled else 8
        period = report_period(baud, cpu_time(self.jp, cpi, load), cpu_time(self.rest, cpi, load), lead)
        return (1 - (DEBUG_LINE_S if self.debug_line else 0.0)) / period


def solve_cpi(rate_of_cpi, target):
    """Cycles per instruction at which rate_of_cpi gives target (rate_of_cpi falls with the cpi)."""
    lo, hi = 0.5, 6.0
    for _ in range(60):
        mid = (lo + hi) / 2
        if rate_of_cpi(mid) > target:
            lo = mid
        else:
            hi = mid
    return lo


def test_report_timing(base, link, variants):
    """At 1000000 the wait above the model is time outside the report path CPU work (mod/README.md, Report timing)."""
    print("report path timing (instruction counts, calibrated on the device rates at 115200)")
    irqs = irq_insns(base)
    stock = ReportPath("stock", base, irqs)
    rows = [ReportPath(CALIBRATION_ROW, link, irqs)]
    print("  instructions: stock report %d + loop %d; interrupts TIMER2 %d, ADC %.0f, SysTick %d"
          % (stock.jp, stock.rest, *irqs))
    # stock: write_frame polls TBE, so 21 of the 23 bytes are line time on top of the CPU work
    line_wait = 21 * 10 / 115200.0
    gap_cpi = solve_cpi(lambda c: 1 / (cpu_time(stock.jp + stock.rest, c, irq_load(c, irqs, stock.rates)) +
                                       line_wait), 1 / STOCK_GAP_S)
    for name, mcu in variants:
        row = ReportPath(name, mcu, irqs)
        check(len(stock.report) == 23 and row.report[5:-1] == stock.report[5:-1] == rows[0].report[5:-1],
              "%s: one report gives the same 23-byte frame as stock: %s" % (name, row.report.hex()))
        rows.append(row)
    by_name = {row.name: row for row in rows}
    cpi = solve_cpi(lambda c: by_name[CALIBRATION_ROW].per_second(c, 115200), DEVICE_RATES_115200[0][1])
    print("  %.2f cycles per instruction fits step 3 at 115200 (%.0f/s), interrupt load %.0f %% with TIMER2 every "
          "11 us; the stock gap of %.2f ms gives %.2f" % (cpi, DEVICE_RATES_115200[0][1],
                                                         irq_load(cpi, irqs, stock.rates) * 100, STOCK_GAP_S * 1e3,
                                                         gap_cpi))
    for name, rate in DEVICE_RATES_115200:
        model = by_name[name].per_second(cpi, 115200)
        check(abs(model / rate - 1) <= MATCH_115200, "%s at 115200: model %.0f/s, device %.0f/s" % (name, model, rate))
    measured_1m = dict(DEVICE_RATES_1M)
    for row in rows:
        model = row.per_second(cpi, 1000000)
        if row.name in measured_1m:
            device = measured_1m[row.name]
            extra = "device %.0f/s, %.0f us per report outside the model" % (device, (1 / device - 1 / model) * 1e6)
        else:
            extra = "not measured"
        print("  %s: report %d + loop %d instructions, stick read %d instructions %.0f us, TIMER2 %.0f Hz, interrupt "
              "load %.0f %%; 115200 %.0f/s; 1000000 model %.0f/s, %s"
              % (row.name, row.jp, row.rest, row.stick, cpu_time(row.stick, cpi, irq_load(cpi, irqs, row.rates)) * 1e6,
                 row.rates[0], irq_load(cpi, irqs, row.rates) * 100, row.per_second(cpi, 115200), model, extra))
        check(row is rows[0] or row.jp < rows[0].jp, "%s: fewer instructions per report than the stock stick read"
              % row.name)
    print("  the model gives every 115200 rate; at 1000000 every measured image is slower than its CPU work, and 5 "
          "and 6 (fewer TIMER2 interrupts) are slower than 4d although the model gives them less interrupt load")
    return gap_cpi


# Byte for byte from docs/device-tests/2026-12-20-step3-linkspeed-dmesg.txt.
DRIVER_SET_PAR = frame(1, 0x01, [0x05, 0x01] + list(struct.pack(">ii", 6, 0)))
DRIVER_LINK_REQUEST = bytes.fromhex("a5d35a3d02010500f140420f00fa")
STREAM_MS = 10          # reports stream this long before the host sends
REPLY_WINDOW_MS = 100   # MCU_LINK_REPLY_TIMEOUT_MS of the driver


def main_loop_pass(mcu, sp):
    """One pass of the main loop of main.c at report period 0 (the timer flag branches are never due here)."""
    for name in ("recovery_poll", "link_speed_poll", "joystick_process", "waiting_queue_process"):
        if name in mcu.sym:
            mcu.line_call(name, sp)


def stream_and_send(mcu, cpi, host_bytes):
    mcu.power_on()
    mcu.run_reset()
    sp = mcu.uc.reg_read(UC_ARM_REG_SP) - 64
    mcu.irq_bytes(DRIVER_SET_PAR, sp)
    mcu.call("waiting_queue_process", sp=sp)
    mcu.sensors_attach((I2cSensor(I2C_LEFT * 10000), I2cSensor(I2C_RIGHT * 10000)))
    mcu.line, mcu.now, mcu.events = Line(cpi), 0, []
    while mcu.now < STREAM_MS * mcu.line.ms_insns:
        main_loop_pass(mcu, sp)
    sent_at = mcu.now
    mcu.line.host_send(sent_at, host_bytes)
    reply = None
    while reply is None and mcu.now < sent_at + REPLY_WINDOW_MS * mcu.line.ms_insns:
        main_loop_pass(mcu, sp)
        reply = next((f for _, f in mcu.line.sent if len(f) > 8 and f[5] == 0x01 and f[8] == 0xF1), None)
    while reply is not None and not bauds(mcu) and mcu.now < sent_at + REPLY_WINDOW_MS * mcu.line.ms_insns:
        main_loop_pass(mcu, sp)
    baud = next(((c - sent_at) / mcu.line.ms_insns for c, e, _ in mcu.events if e == "baud"), None)
    return reply, baud


def test_link_request_while_streaming(label, image, mapf, cpi):
    print("link speed request while reports stream (USART1 interrupt, DMA and main loop in real time), %s" % label)
    for case, host_bytes in (("the request alone", DRIVER_LINK_REQUEST),
                             ("set_parameter, then the request back to back (the driver's sequence)",
                              DRIVER_SET_PAR + DRIVER_LINK_REQUEST)):
        mcu = Mcu(image, mapf)
        reply, baud = stream_and_send(mcu, cpi, host_bytes)
        line = mcu.line
        reports = sum(1 for _, f in line.sent if len(f) > 5 and f[5] == 0x02)
        print("  %s: %d reports, %d host bytes overwritten unread, BAUD written %s ms after the first byte, "
              "debug output %r" % (case, reports, line.overwritten, "%.1f" % baud if baud is not None else "never",
                                   bytes(line.debug)))
        check(reports >= STREAM_MS * 1000 // 2500, "%s: reports streamed (%d)" % (case, reports))
        check(line.overwritten == 0, "%s: no host byte lost in USART1 (%d overwritten)" % (case, line.overwritten))
        check(reply is not None and reply_ok(reply, 0, 1000000, link_flags(mcu)),
              "%s: OK reply for 1000000 within %d ms (%s)" % (case, REPLY_WINDOW_MS, reply.hex() if reply else None))
        check(bauds(mcu) == [LINK_RATES[1000000]] and baud is not None,
              "%s: BAUD %s after %s ms" % (case, bauds(mcu), "%.1f" % baud if baud is not None else "-"))


VARIANT_NAMES = {"recovery-txdma-link-fasti2c": "4a change 4", "recovery-txdma-link-i2cdelay7": "4b delay_us(7)",
                 "recovery-txdma-link-i2cdelay6": "4c delay_us(6)", "recovery-txdma-link-i2cdelay5": "4d delay_us(5)",
                 "recovery-txdma-link-fasti2c-i2cdelay5": "4e change 4 with delay_us(5), late sample",
                 "recovery-txdma-link-i2cdelay5-adcscan": "5 delay_us(5), change 5",
                 "recovery-txdma-link-i2cdelay5-adcscan-loopidle": "6 delay_us(5), changes 5 and 6",
                 "recovery-txdma-link-i2cdelay5-loopidle": "4g delay_us(5), change 6",
                 "recovery-txdma-link-i2cdelay5-quieti2c": "4i delay_us(5), no acknowledge debug lines"}
# Images whose stick read differs from one already in the real-time test (5 and 6 reuse the 4d read).
REAL_TIME_VARIANTS = ("recovery-txdma-link-fasti2c", "recovery-txdma-link-i2cdelay7", "recovery-txdma-link-i2cdelay6",
                      "recovery-txdma-link-i2cdelay5", "recovery-txdma-link-fasti2c-i2cdelay5")


def test_adc_trigger_and_debug_line(images):
    print("ADC trigger period (change 5), the 1 s debug line (change 6) and the acknowledge debug lines (4i)")
    for name, image, mapf in images:
        mcu = Mcu(image, mapf)
        mcu.power_on()
        mcu.run_reset()
        mcu.call("timer_config", sp=mcu.uc.reg_read(UC_ARM_REG_SP) - 64)
        psc, car = mcu.u32(TIMER2_PSC), mcu.u32(TIMER2_CAR)
        check(psc == 71 and car == (54 if "adcscan" in name else 10),
              "%s: TIMER2 prescaler %d, period %d, an ADC trigger every %d us" % (name, psc, car, car + 1))
        check((b"C%d S%d D%d F%d" in mcu.image) != ("loopidle" in name),
              "%s: 1 s debug line %s" % (name, "absent" if "loopidle" in name else "kept"))
        ack_lines = [text in mcu.image for text in (b"iic error", b"wait ack fail", b"KTH577XSendCommandIIC")]
        check(ack_lines == [("quieti2c" not in name)] * 3,
              "%s: acknowledge debug lines %s" % (name, "absent" if "quieti2c" in name else "kept"))


# Diagnostic images (MOD_DIAG, src/diag) and the image each one counts in.
DIAG_IMAGES = {"recovery-txdma-link-i2cdelay5-diag": "recovery-txdma-link-i2cdelay5",
               "recovery-txdma-link-i2cdelay5-loopidle-diag": "recovery-txdma-link-i2cdelay5-loopidle",
               "recovery-txdma-link-i2cdelay5-quieti2c-diag": "recovery-txdma-link-i2cdelay5-quieti2c"}
DIAG_STATUS_BYTES = 164     # diag/diag.h
DIAG_STAGES = ("address", "command", "read address", "single")
MCU_TICKS_WRAP = 60000


def diag_status(mcu, sp):
    """Layout in mod/README.md, diagnostic images."""
    mcu.dma_frames, mcu.tx = [], bytearray()
    mcu.irq_bytes(frame(1, 0x01, [0xF0]), sp)
    mcu.call("recovery_poll", sp=sp)
    reply = mcu.dma_frames[-1] if mcu.dma_frames else bytes(mcu.tx)
    if len(reply) != 26 + DIAG_STATUS_BYTES:
        check(False, "diagnostic status reply of %d bytes" % len(reply))
        return None
    d = reply[9 + 16:-1]
    keys = ("window_ms", "reads", "read_fails", "read_min", "read_max", "read_sum", "tx_waits", "tx_sum",
            "printf_calls", "chars", "dropped")
    out = dict(zip(keys, struct.unpack_from("<5IQIQ3I", d, 0)))
    off = 52
    for sensor in ("left", "right"):
        for stage in DIAG_STAGES:
            out[sensor, stage] = struct.unpack_from("<IIHH", d, off)    # waits, polls, fails, most polls
            off += 12
    for sensor in ("left", "right"):
        out[sensor, "unchanged"], out[sensor, "all_ones"] = struct.unpack_from("<II", d, off)
        off += 8
    return out


# A missing acknowledge ends a wait after 251 polls.
NACK = (1, 251, 1, 251)
OK = (1, 0, 0, 0)
DIAG_EXPECT = (({("left", "address"): OK, ("right", "address"): OK, ("left", "command"): OK,
                 ("right", "command"): OK, ("left", "read address"): OK, ("right", "read address"): OK}, b""),
               ({("left", "address"): NACK}, b"KTH577XSendCommandIIC 32\r\n"),
               ({("left", "address"): OK, ("right", "address"): OK, ("left", "command"): OK,
                 ("right", "command"): NACK}, b"KTH577XSendCommandIIC 40\r\n"),
               ({("left", "address"): OK, ("right", "address"): OK, ("left", "command"): OK,
                 ("right", "command"): OK, ("left", "read address"): NACK}, b""))


def diag_reads(mcu, sensor_data, reads):
    mcu.power_on()
    mcu.run_reset()
    sp = mcu.uc.reg_read(UC_ARM_REG_SP) - 64
    mcu.sensors_attach(tuple(I2cSensor(data * reads) for data in sensor_data))
    mcu.cpi, mcu.tick_count = 1.0, True
    insns = []
    for _ in range(reads):
        mcu.call("data_acquire", sp=sp)
        insns.append(mcu.count)
    mcu.call("diag_tx_wait", 0, sp=sp)
    counts = diag_status(mcu, sp)
    again = diag_status(mcu, sp)
    mcu.cpi, mcu.tick_count = None, False
    return counts, again, insns


def test_diag(images, diag_images):
    print("diagnostic counters (4d-diag, 4g-diag, 4i-diag)")
    plain = {name: Mcu(image, mapf) for name, image, mapf in images}
    for name, image, mapf in diag_images:
        mcu, counted = Mcu(image, mapf), plain[DIAG_IMAGES[name]]
        boot = None     # debug output of the reset up to joystick_init, counted in the first window too
        for (label, nack_left, nack_right), (stages, line) in zip(I2C_CASES, DIAG_EXPECT):
            if "quieti2c" in name:
                line = b""
            ref = measure_read(counted, nack_left, nack_right)
            got = measure_read(mcu, nack_left, nack_right)
            check(ref[:3] == got[:3], "%s, %s: same result, transactions and data as %s" % (name, label, DIAG_IMAGES[name]))
            counts = diag_status(mcu, mcu.uc.reg_read(UC_ARM_REG_SP) - 64)
            if counts is None:
                continue
            waits = {(s, k): counts[s, k] for s in ("left", "right") for k in DIAG_STAGES if counts[s, k][0]}
            check(waits == stages, "%s, %s: acknowledge waits %s" % (name, label, waits))
            if boot is None:
                boot = counts["printf_calls"], counts["chars"]
            check((counts["printf_calls"], counts["chars"]) == (boot[0] + bool(line), boot[1] + len(line)),
                  "%s, %s: %d printf calls, %d debug characters (reset %d, %d)"
                  % (name, label, counts["printf_calls"], counts["chars"], *boot))
        counts, again, insns = diag_reads(mcu, STICK_REST, 2)
        if counts is None or again is None:
            continue
        print("  %s: stick read %d and %d instructions, counted %d to %d cycles (sum %d)"
              % (name, insns[0], insns[1], counts["read_min"], counts["read_max"], counts["read_sum"]))
        check(counts["reads"] == 2 and counts["read_fails"] == 0, "%s: 2 stick reads counted" % name)
        check(counts["read_min"] + counts["read_max"] == counts["read_sum"] and
              all(0.9 * n < c <= n for n, c in zip(sorted(insns), (counts["read_min"], counts["read_max"]))),
              "%s: read time within the instructions of data_acquire at one cycle each" % name)
        check(counts["left", "unchanged"] == counts["right", "unchanged"] == 1 and
              counts["left", "all_ones"] == counts["right", "all_ones"] == 0,
              "%s: the second read of the same data counts as unchanged" % name)
        check(counts["tx_waits"] == 1, "%s: transmit wait counted" % name)
        check(again["reads"] == again["tx_waits"] == again["left", "address"][0] == 0,
              "%s: a status reply starts a new window" % name)
        counts = diag_reads(mcu, ([], []), 1)[0]
        check(counts is not None and counts["left", "all_ones"] == counts["right", "all_ones"] == 1,
              "%s: a read of FF FF FF FF is counted" % name)


# About 5 % missing address acknowledges per sensor, from 4d-diag on the Ultra.
ASYNC_IMAGE = "recovery-txdma-link-i2cdelay5-quieti2c-stickasync"
ASYNC_DIAG_IMAGE = ASYNC_IMAGE + "-diag"
FOUR_I_IMAGE = "recovery-txdma-link-i2cdelay5-quieti2c"
LINK_QUIET_IMAGE = FOUR_I_IMAGE + "-linkquiet"
DEVICE_RATE_4I = 963.0      # report_rate 961 to 965 at 1000000 (docs/device-tests/2026-12-20-ultra-4i.md)
NACK_EVERY = (19, 20)       # left, right: 5.3 % and 5.0 % of the address acknowledges missing (4d-diag 5.2 and 4.9 %)
ASYNC_READS = 400
STREAM_SIM_MS = 120
FRAME_DATA_AT = 8           # first payload byte of a report frame


def stick_values(k):
    """Sensor bytes of read k: every axis moves by more than the debounce (6) from one read to the next."""
    axes = [(0x200 + 37 * k) % 0x800, (0x500 + 53 * k) % 0x800, (0x300 + 41 * k) % 0x800, (0x100 + 59 * k) % 0x800]
    return [[axes[0] >> 8, axes[0] & 0xFF, axes[1] >> 8, axes[1] & 0xFF],
            [axes[2] >> 8, axes[2] & 0xFF, axes[3] >> 8, axes[3] & 0xFF]], tuple(a - 1024 for a in axes)


def start_reports(mcu):
    """Reset and the driver's set_parameter (report period 0). Returns the stack pointer for the main loop calls."""
    mcu.power_on()
    mcu.run_reset()
    sp = mcu.uc.reg_read(UC_ARM_REG_SP) - 64
    mcu.irq_bytes(DRIVER_SET_PAR, sp)
    mcu.call("waiting_queue_process", sp=sp)
    return sp


def run_stream(mcu, cpi, sim_ms, sp, sensors, usart_baud, key_period_us=None, systick=False):
    mcu.sensors_attach(sensors)
    mcu.w32(USART1_BAUD, usart_baud)
    mcu.cpi, mcu.tick_count, mcu.key_period_us, mcu.key_reads = cpi, True, key_period_us, []
    mcu.line, mcu.now, mcu.events = Line(cpi, usart_baud, systick), 0, []
    start_us = mcu.now_us()
    while mcu.now < sim_ms * mcu.line.ms_insns:
        main_loop_pass(mcu, sp)
    us = cpi / (CORE_HZ / 1e6)
    sent = [(t * us, f) for t, f in mcu.line.sent]
    mcu.cpi, mcu.tick_count, mcu.key_period_us, mcu.line = None, False, None, None
    mcu.w32(DMA_CH3CNT, 0)      # the last frame has left: later calls run without the Line model
    return sent, start_us


def stream_reports(mcu, cpi, sim_ms, key_period_us=None, nack_every=NACK_EVERY):
    sp = start_reports(mcu)
    data = [[], []]
    for k in range(ASYNC_READS):
        for bus, values in enumerate(stick_values(k)[0]):
            data[bus] += values
    initial_axes = struct.unpack("<4h", mcu.uc.mem_read(mcu.sym["joystick_report"] + 6, 8))
    sensors = tuple(I2cSensor(d, nack_every=n) for d, n in zip(data, nack_every))
    sent, start_us = run_stream(mcu, cpi, sim_ms, sp, sensors, LINK_RATES[1000000], key_period_us)
    reports = [(t, f) for t, f in sent if len(f) > 5 and f[5] == 0x02]
    pins = [(bus, scl, sda, t - start_us) for bus, scl, sda, t in mcu.pin_events]
    mcu.initial_axes = initial_axes
    return reports, sensors, pins


def bus_reads(log):
    """A sensor log cut into reads: each read starts with a START that follows a STOP."""
    reads, last = [], ("stop",)
    for entry in log:
        if entry == ("start",) and last == ("stop",):
            reads.append([])
        if reads:
            reads[-1].append(entry)
        last = entry
    return reads


def read_times(pins, bus=0):
    """(START, first STOP after it) of every read on one bus, in us."""
    times, level, start = [], (1, 1), None
    for b, scl, sda, t in pins:
        if b != bus:
            continue
        if scl and level[0] and level[1] != sda:
            if sda == 0 and start is None:
                start = t
            elif sda == 1 and start is not None:
                times.append((start, t))
                start = None
        level = (scl, sda)
    return times


def stream_summary(reports, sensors, pins, sim_ms):
    complete = sum(1 for e in sensors[0].log if e[0] == "read" and e[2] == "nack")
    times = read_times(pins)
    gaps = [b[0] - a[1] for a, b in zip(times, times[1:])]
    return len(reports) * 1000.0 / sim_ms, complete * 1000.0 / sim_ms, times, gaps


def fit_cpi(mcu, device_rate, sim_ms=60):
    """Cycles per instruction at which the stream of mcu gives the device rate."""
    lo, hi = 1.5, 4.5
    for _ in range(7):
        mid = (lo + hi) / 2
        reports = stream_reports(mcu, mid, sim_ms)[0]
        if len(reports) * 1000.0 / sim_ms > device_rate:
            lo = mid
        else:
            hi = mid
    return (lo + hi) / 2


def test_stick_async(images):
    print("change 7, stick read in steps between reports, against 4i (1000000 baud, report period 0)")
    by_name = {name: (image, mapf) for name, image, mapf in images}
    four_i = Mcu(*by_name[FOUR_I_IMAGE])
    split = Mcu(*by_name[ASYNC_IMAGE])
    for label, nack_left, nack_right in I2C_CASES:
        ref = measure_read(four_i, nack_left, nack_right)
        split.power_on()
        split.run_reset()
        sp = split.uc.reg_read(UC_ARM_REG_SP) - 64
        sensors = (I2cSensor(I2C_LEFT, nack_left), I2cSensor(I2C_RIGHT, nack_right))
        split.uc.mem_write(split.sym["axis_data_left"], b"\xee" * 4)
        split.uc.mem_write(split.sym["axis_data_right"], b"\xee" * 4)
        split.sensors_attach(sensors)
        split.cpi, split.tick_count = 2.0, True
        split.call("stick_read_step", sp=sp)
        split.call("stick_read_finish", sp=sp)
        split.cpi, split.tick_count = None, False
        data = (bytes(split.uc.mem_read(split.sym["axis_data_left"], 4)),
                bytes(split.uc.mem_read(split.sym["axis_data_right"], 4)))
        check(ref[1] == [x.log for x in sensors] and ref[2] == data,
              "change 7, %s: same transactions and data as 4i (%s)" % (label, [d.hex() for d in data]))

    cpi = fit_cpi(four_i, DEVICE_RATE_4I)
    rows = {}
    for name, mcu in ((FOUR_I_IMAGE, four_i), (ASYNC_IMAGE, split)):
        reports, sensors, pins = stream_reports(mcu, cpi, STREAM_SIM_MS, key_period_us=97.0)
        rows[name] = (reports, sensors, pins, mcu.key_reads) + stream_summary(reports, sensors, pins, STREAM_SIM_MS)
    ref_reads = [bus_reads(s.log) for s in rows[FOUR_I_IMAGE][1]]
    got_reads = [bus_reads(s.log) for s in rows[ASYNC_IMAGE][1]]
    n = min(len(ref_reads[0]), len(got_reads[0])) - 1
    check(n > 50 and all(r[:n] == g[:n] for r, g in zip(ref_reads, got_reads)),
          "change 7: the first %d reads on both buses (with missing acknowledges) are the transactions of 4i" % n)
    reports, sensors, pins, key_reads, rate, stick_rate, times, gaps = rows[ASYNC_IMAGE]
    ref_gaps, ref_times = rows[FOUR_I_IMAGE][7], rows[FOUR_I_IMAGE][6]
    check(min(gaps) >= min(ref_gaps) - 1.0, "change 7: STOP to next START at least the 4i gap (%.1f us, 4i %.1f us)"
          % (min(gaps), min(ref_gaps)))
    ref_fail = max(b - a for a, b in ref_times)
    got_fail = max(b - a for a, b in times)
    check(0.95 * ref_fail <= got_fail <= ref_fail + 300, "change 7: longest read (missing acknowledge) %.0f us, 4i %.0f us"
          % (got_fail, ref_fail))
    valid = {split.initial_axes} | {stick_values(k)[1] for k in range(ASYNC_READS)}
    axes = [struct.unpack_from("<4h", f, FRAME_DATA_AT + 6) for _, f in reports]
    order = [k for a in axes for k in range(ASYNC_READS) if stick_values(k)[1] == a]
    check(all(a in valid for a in axes) and order == sorted(order),
          "change 7: every one of %d reports carries the four axes of one complete read, in read order" % len(reports))
    stale = []
    for t, f in reports:
        # read_key reads GPIOB once per button; PB2 is one of the reads in the 40 us before the send
        recent = {pressed for n, pressed in key_reads if 0 <= t - n * cpi / (CORE_HZ / 1e6) <= 40}
        stale.append((f[FRAME_DATA_AT] >> 2 & 1) not in recent)
    check(not any(stale), "change 7: every report carries PB2 as read less than 40 us before its send (%d of %d stale)"
          % (sum(stale), len(reports)))
    for name in (FOUR_I_IMAGE, ASYNC_IMAGE):
        r = rows[name]
        print("  %s at %.2f cycles per instruction: %.0f reports/s, %.0f complete stick reads/s, STOP to START %.0f to "
              "%.0f us, read %.0f to %.0f us" % (name, cpi, r[4], r[5], min(r[7]), max(r[7]),
                                                 min(b - a for a, b in r[6]), max(b - a for a, b in r[6])))
    return cpi


ASYNC_DIAG_STATUS_BYTES = DIAG_STATUS_BYTES + 8     # diag/diag.h with change 7: two rates at the end


def test_stick_async_diag(images, cpi):
    print("change 7 with the diagnostic counters")
    by_name = {name: (image, mapf) for name, image, mapf in images}
    mcu = Mcu(*by_name[ASYNC_DIAG_IMAGE])
    four_i = Mcu(*by_name[FOUR_I_IMAGE])
    reports, sensors, pins = stream_reports(mcu, cpi, 40)
    ref_sensors = stream_reports(four_i, cpi, 40)[1]
    got, ref = [bus_reads(x.log) for x in sensors], [bus_reads(x.log) for x in ref_sensors]
    n = min(len(got[0]), len(ref[0])) - 1
    check(n > 20 and all(r[:n] == g[:n] for r, g in zip(ref, got)),
          "change 7 diag: the first %d reads are the transactions of 4i" % n)
    complete = sum(1 for e in sensors[0].log if e[0] == "read" and e[2] == "nack")
    sp = mcu.uc.reg_read(UC_ARM_REG_SP)
    mcu.dma_frames, mcu.tx = [], bytearray()
    mcu.irq_bytes(frame(1, 0x01, [0xF0]), sp)
    mcu.call("recovery_poll", sp=sp)
    reply = mcu.dma_frames[-1] if mcu.dma_frames else bytes(mcu.tx)
    if not check_status_length(reply, 26 + ASYNC_DIAG_STATUS_BYTES):
        return
    d = reply[9 + 16:-1]
    window, reads, fails = struct.unpack_from("<3I", d, 0)
    tx_waits = struct.unpack_from("<I", d, 28)[0]
    stick_rate, report_rate = struct.unpack_from("<2I", d, DIAG_STATUS_BYTES)
    print("  %d ms: %d reads, %d failed, %d reports; status %d complete reads/s, %d reports/s"
          % (window, reads, fails, tx_waits, stick_rate, report_rate))
    check(window == 40 and reads - fails == complete and fails > 0, "change 7 diag: %d reads, %d failed, %d complete "
          "(sensor log %d)" % (reads, fails, reads - fails, complete))
    check(tx_waits == len(reports), "change 7 diag: one transmit wait per report (%d, %d reports)"
          % (tx_waits, len(reports)))
    check(stick_rate == (reads - fails) * 1000 // window and report_rate == tx_waits * 1000 // window,
          "change 7 diag: rates %d and %d per second from the counts of the window" % (stick_rate, report_rate))


# Host model from qcom_geni_serial.c and rsinput.c of Armada kernel 7.2.6, without the qcom,rx-dma-len = 4 of the Odin 3.
STEP7_IMAGE = MOD + "/work/step7/odin"
DEVICE_RATE_7 = 3470.0      # report_rate of the step 7 image at 1000000 (docs/device-tests/2026-12-20-ultra-step7.md)
STEP7_GHOST_KEYS = 0xF107   # keymap bits of D-pad up, down, left, TL, THUMBL, THUMBR, MODE and BACK (Quick Access chord)
IDLE_TRIGGERS = (0x072C, 0x06F1)    # trigger means at rest (the Ultra's step 2 log has 0x0729 and 0x06F5)
IDLE_SIM_MS = 40
IDLE_SECONDS = 60
HOST_STALE_CHARS = 16
HOST_RX_DMA_LEN = 2048
HOST_RX_FIFO_BYTES = 64     # assumption: 16 words (DEF_FIFO_DEPTH_WORDS) of 4 bytes, the real depth is not known
HOST_IRQ_US = (20.0, 1000.0)    # assumption: interrupt latency range of the host, swept over the transfers
FRAME_HEAD = b"\xa5\xd3\x5a\x3d"
REPORT_PAYLOAD = slice(FRAME_DATA_AT, FRAME_DATA_AT + 14)


def crc_link(mcu, sp):
    mcu.insns_per_ms = INSNS_PER_MS
    mcu.irq_bytes(link_request(2, 1000000, LINK_FLAG_REPORT_CRC), sp)
    mcu.call("link_speed_poll", sp=sp)
    mcu.insns_per_ms = 0
    mcu.irq_bytes(frame(3, 0x01, [0x02]), sp)
    mcu.call("link_speed_poll", sp=sp)
    check(mcu.uc.mem_read(mcu.sym["link_report_crc"], 1) == b"\x01", "link at 1000000 with the report CRC")


def rest_inputs(mcu, sim_ms):
    mcu.w32(mcu.sym["data_adc6_mean"], IDLE_TRIGGERS[0])
    mcu.w32(mcu.sym["data_adc8_mean"], IDLE_TRIGGERS[1])
    reads = 2 * sim_ms
    return (I2cSensor(I2C_LEFT * reads, nack_every=NACK_EVERY[0]),
            I2cSensor(I2C_RIGHT * reads, nack_every=NACK_EVERY[1]))


def idle_stream(mcu, cpi, usart_baud, report_crc=False, systick=False):
    sp = start_reports(mcu)
    if report_crc:
        crc_link(mcu, sp)
    sensors = rest_inputs(mcu, IDLE_SIM_MS)
    mcu.keys_released = True
    sent = run_stream(mcu, cpi, IDLE_SIM_MS, sp, sensors, usart_baud, systick=systick)[0]
    mcu.keys_released = False
    return sent


def line_frames(sent):
    """The frames on the line as (start time in us, frame), from DMA transfers and from bytes written one by one."""
    times = [t for t, chunk in sent for t in [t] * len(chunk)]
    data = b"".join(chunk for _, chunk in sent)
    frames, i = [], 0
    while len(data) - i >= 9:
        length = 9 + (data[i + 6] | data[i + 7] << 8)
        frames.append((times[i], data[i:i + length]))
        i += length
    return frames


def steady_part(frames):
    """The frames from the first report that carries the inputs of the last report on, and those inputs."""
    steady = [f for _, f in frames if f[5] == 0x02][-1][REPORT_PAYLOAD]
    first = next(i for i, (_, f) in enumerate(frames) if f[5] == 0x02 and f[REPORT_PAYLOAD] == steady)
    return frames[first:], steady


def replay(frames, seconds, char_us):
    """(arrival time in us, byte) of the frames played again and again for seconds."""
    period = (frames[-1][0] - frames[0][0]) * len(frames) / (len(frames) - 1)
    for k in range(int(seconds * 1e6 / period) + 1):
        for t, f in frames:
            start = t - frames[0][0] + k * period
            for i, b in enumerate(f):
                yield start + (i + 1) * char_us, b


class HostUart:

    def __init__(self, char_us):
        self.stale_us = HOST_STALE_CHARS * char_us
        self.tty = bytearray()
        self.transfer, self.fifo = bytearray(), bytearray()
        self.armed, self.last_rx, self.irq_at, self.overrun = True, None, None, False
        self.transfers = self.lost = 0

    def _end_transfer(self, t):
        lo, hi = HOST_IRQ_US
        self.armed, self.irq_at = False, t + lo + (self.transfers * 37.3) % (hi - lo)
        self.transfers += 1

    def _irq(self):
        if self.overrun:
            self.tty.append(0)      # tty_insert_flip_char(tport, 0, TTY_OVERRUN), serdev passes the byte on
            self.overrun = False
        self.tty += self.transfer
        self.transfer, self.fifo = self.fifo, bytearray()
        self.armed, self.last_rx = True, self.irq_at if self.transfer else None

    def receive(self, t, b):
        while True:
            if self.armed and self.last_rx is not None and t - self.last_rx >= self.stale_us:
                self._end_transfer(self.last_rx + self.stale_us)
            elif not self.armed and t >= self.irq_at:
                self._irq()
            else:
                break
        if self.armed:
            self.transfer.append(b)
            self.last_rx = t
            if len(self.transfer) == HOST_RX_DMA_LEN:
                self._end_transfer(t)
        elif len(self.fifo) < HOST_RX_FIFO_BYTES:
            self.fifo.append(b)
        else:
            self.lost += 1
            self.overrun = True


def driver_payloads(buf, frame_check=False, report_crc=False):
    """Reads 14 payload bytes whatever the frame length, as the driver does."""
    payloads, i, rejected = [], 0, 0
    while len(buf) - i >= 9:
        if buf[i:i + 4] != FRAME_HEAD:
            i = buf.find(FRAME_HEAD, i + 1)
            if i < 0:
                break
            continue
        length = 9 + (buf[i + 6] | buf[i + 7] << 8)
        if length > 1024:
            i += 1
            continue
        if len(buf) - i < length:
            break
        ok = xor(buf[i + 4:i + length - 1]) == buf[i + length - 1]
        if ok and frame_check and buf[i + 5] == 0x02:
            ok = length - 9 == 14 + 2 * report_crc and (
                not report_crc or crc_xmodem(buf[i + 4:i + 22]) == buf[i + 22] | buf[i + 23] << 8)
        if not ok and frame_check:
            rejected += 1
            i += 1
            continue
        if ok and buf[i + 5] == 0x02 and length - 9 >= 6:
            payloads.append(bytes(buf[i + 8:i + 22]))
        i += length
    return payloads, rejected


def idle_ghosts(name, mcu, cpi, frame_check=False, report_crc=False, systick=False):
    usart_baud = LINK_RATES[1000000] if "link_speed_poll" in mcu.sym else STOCK_BAUD
    char_us = 10 * usart_baud / (CORE_HZ / 1e6)
    part, steady = steady_part(line_frames(idle_stream(mcu, cpi, usart_baud, report_crc, systick)))
    reports = [f for _, f in part if f[5] == 0x02]
    check(steady[:2] == b"\0\0" and all(f[REPORT_PAYLOAD] == steady for f in reports),
          "%s: every report after the first stick read carries the same inputs, no key pressed (%d reports)"
          % (name, len(reports)))
    host = HostUart(char_us)
    for t, b in replay(part, IDLE_SECONDS, char_us):
        host.receive(t, b)
    payloads, rejected = driver_payloads(host.tty, frame_check, report_crc)
    keys, axes = [], 0
    for previous, payload in zip([steady] + payloads, payloads):
        if payload[:2] != previous[:2]:
            keys.append(payload[0] | payload[1] << 8)
        if payload[2:] != previous[2:]:
            axes += 1
    print("  %s%s: %.0f reports/s on the line, %.0f at the driver, %d host transfers/s, %d bytes lost, %d frames "
          "rejected, key words %s" % (name, " (frame_check)" if frame_check else "", len(part) * 1e6 / (
              (part[-1][0] - part[0][0]) * len(part) / (len(part) - 1)), len(payloads) / IDLE_SECONDS,
              host.transfers / IDLE_SECONDS, host.lost, rejected, sorted("%04x" % k for k in set(keys))))
    return keys, axes, rejected


def test_idle_ghost_input(images, cpi):
    """60 s with nobody touching the device, for every image: no key and no axis changes at the driver."""
    print("idle ghost-input test, %d s with constant inputs at %.2f cycles per instruction" % (IDLE_SECONDS, cpi))
    for name, image, mapf in images:
        keys, axes, _ = idle_ghosts(name, Mcu(image, mapf), cpi)
        check(not keys and not axes, "%s: idle %d s, %d key changes, %d axis changes" % (name, IDLE_SECONDS, len(keys), axes))


def test_step7_ghosts(images):
    """The step 7 image at its device rate gives the ghost keys of the Ultra; the capped change 7 does not."""
    print("ghost keys of step 7 (e8f99940) at its device rate of %.0f reports/s" % DEVICE_RATE_7)
    if not os.path.exists(STEP7_IMAGE + ".bin"):
        print("  %s.bin missing (README, Tests): the device result of step 7 is not reproduced" % STEP7_IMAGE)
        return
    step7 = Mcu(STEP7_IMAGE + ".bin", STEP7_IMAGE + ".map")
    cpi = fit_cpi(step7, DEVICE_RATE_7, 20)
    keys = idle_ghosts("step 7 (e8f99940)", step7, cpi)[0]
    check(STEP7_GHOST_KEYS in keys, "step 7 at %.2f cycles per instruction: the driver sees key word %04x (Ultra: D-pad "
          "up, down, left, TL, THUMBL, THUMBR, MODE and A of the BACK chord)" % (cpi, STEP7_GHOST_KEYS))
    keys = idle_ghosts("step 7 (e8f99940)", step7, cpi, frame_check=True)[0]
    print("  patch 1329 without the report CRC (exact length, resync): %d key changes" % len(keys))
    by_name = {name: (image, mapf) for name, image, mapf in images}
    for name in (ASYNC_IMAGE, ASYNC_DIAG_IMAGE):
        keys, axes, _ = idle_ghosts(name, Mcu(*by_name[name]), cpi)
        check(not keys and not axes, "%s at %.2f cycles per instruction: idle %d s, %d key changes, %d axis changes"
              % (name, cpi, IDLE_SECONDS, len(keys), axes))
    keys, axes, _ = idle_ghosts(CRC_IMAGE, Mcu(*by_name[CRC_IMAGE]), cpi, frame_check=True, report_crc=True)
    check(not keys and not axes, "%s with the report CRC, uncapped, at %.2f cycles per instruction: idle %d s, %d key "
          "changes, %d axis changes" % (CRC_IMAGE, cpi, IDLE_SECONDS, len(keys), axes))
    return cpi


CRC_IMAGE = ASYNC_IMAGE + "-crc"
CRC_CAP_IMAGE = CRC_IMAGE + "-cap"


def test_crc_cap(images, cpi):
    print("report CRC with the 1 ms floor of change 7 (MOD_CRC_CAP) at %.2f cycles per instruction" % cpi)
    by_name = {name: (image, mapf) for name, image, mapf in images}
    for name in (CRC_IMAGE, CRC_CAP_IMAGE):
        frames = line_frames(idle_stream(Mcu(*by_name[name]), cpi, LINK_RATES[1000000], report_crc=True))
        times = [t for t, f in frames if f[5] == 0x02]
        rate = (len(times) - 1) * 1e6 / (times[-1] - times[0])
        print("  %s: %d reports in %d ms, %.0f reports/s" % (name, len(times), IDLE_SIM_MS, rate))
        if name == CRC_IMAGE:
            continue
        check(all(times[j] - times[i] > (j - i - 1) * 1000 for i in range(len(times)) for j in range(i + 1, len(times)))
              and 950 <= rate <= 1000 * len(times) / (len(times) - 1),
              "%s: at most one report per ms, %.0f reports/s" % (name, rate))
        check(all(crc_report_ok(f) for _, f in frames if f[5] == 0x02), "%s: CRC valid on all %d reports"
              % (name, len(times)))
        keys, axes, rejected = idle_ghosts(name, Mcu(*by_name[name]), cpi, frame_check=True, report_crc=True)
        check(not keys and not axes and not rejected, "%s: idle %d s, %d key changes, %d axis changes, %d frames "
              "rejected by frame_check" % (name, IDLE_SECONDS, len(keys), axes, rejected))


KEY_FAST_IMAGE = CRC_CAP_IMAGE + "-keyfast"
# (GPIOA pins, GPIOB pins) held low by a key, and its bit in the report key word
KEY_DPAD_LEFT_PIN, KEY_MODE_PIN, KEY_A_PIN = (0, 1 << 2), (0, 1 << 4), (1 << 12, 0)
REPORT_KEY_BIT = {KEY_DPAD_LEFT_PIN: 1 << 2, KEY_MODE_PIN: 1 << 14, KEY_A_PIN: 1 << 7}
KEY_PRESSES = 40
KEY_CYCLE_US = 16000.0     # every edge lands past the 5.2 ms lock of change 9
# toggles (us) of a bounced press and release, each inside the 5.2 ms lock
BOUNCES = (((0, 40, 90, 160, 300, 600, 1100), (0, 50, 120, 700, 2000)),
           ((0, 15, 30, 2500, 2600), (0, 10, 4000)),
           ((0, 300, 450, 4000, 4100), (0, 180, 230, 900, 3500, 3600, 5000)))
CHORD_DELAYS_US = (0, 50, 150, 400, 900)
# one sample period, a whole report frame still on the line and one stick read step
KEY_EDGE_MAX_US = 200 + 250 + 150


class KeyWave:
    """Key pins over time from (us, key, pressed) events: f(us) -> (GPIOA, GPIOB) pins held low."""

    def __init__(self, events):
        self.times, self.levels, held = [], [], set()
        for t, key, pressed in sorted(events):
            (held.add if pressed else held.discard)(key)
            self.times.append(t)
            self.levels.append((sum(k[0] for k in held), sum(k[1] for k in held)))

    def __call__(self, t):
        i = bisect.bisect_right(self.times, t)
        return self.levels[i - 1] if i else (0, 0)


def key_stream(mcu, cpi, events, sim_ms):
    sp = start_reports(mcu)
    crc_link(mcu, sp)
    sensors = rest_inputs(mcu, sim_ms)
    mcu.key_wave = KeyWave(events)
    sent = run_stream(mcu, cpi, sim_ms, sp, sensors, LINK_RATES[1000000], systick=True)[0]
    mcu.key_wave = None
    return line_frames(sent), sensors


def report_keys(frames):
    return [(t, f[FRAME_DATA_AT] | f[FRAME_DATA_AT + 1] << 8) for t, f in frames if f[5] == 0x02]


def driver_key_changes(frames):
    """Key words where they change at the driver with patch 1329 frame_check."""
    payloads, rejected = driver_payloads(b"".join(f for _, f in frames), True, True)
    words = [p[0] | p[1] << 8 for p in payloads]
    return [w for previous, w in zip([0] + words, words) if w != previous], len(payloads), rejected


def press_latencies(frames, events):
    """Time (us) from each key event to the start of the first report that carries it."""
    keys = report_keys(frames)
    out = []
    for t, key, pressed in events:
        bit = REPORT_KEY_BIT[key]
        out.append(next(r - t for r, word in keys if r >= t and bool(word & bit) == pressed))
    return out


def percentile(values, q):
    values = sorted(values)
    return values[min(len(values) - 1, int(q * len(values)))]


def test_key_fast(images, cpi):
    """Change 9 against the capped CRC image: key latency, rate, CRC, bounce, chords, idle and stick transactions."""
    print("change 9, keys in SysTick and key edges sent at once, at %.2f cycles per instruction" % cpi)
    by_name = {name: (image, mapf) for name, image, mapf in images}
    rng = random.Random(9)
    events = []
    for k in range(KEY_PRESSES):
        t = 3000 + k * KEY_CYCLE_US + rng.uniform(0, 2000)
        events += [(t, KEY_DPAD_LEFT_PIN, True), (t + 6000 + rng.uniform(0, 2000), KEY_DPAD_LEFT_PIN, False)]
    sim_ms = int((3000 + KEY_PRESSES * KEY_CYCLE_US) / 1000) + 2
    char_us = 10 * LINK_RATES[1000000] / (CORE_HZ / 1e6)
    reads = {}
    for name in (CRC_CAP_IMAGE, KEY_FAST_IMAGE):
        frames, sensors = key_stream(Mcu(*by_name[name]), cpi, events, sim_ms)
        reads[name] = [bus_reads(x.log) for x in sensors]
        reports = [(t, f) for t, f in frames if f[5] == 0x02]
        lat = press_latencies(frames, events)
        rate = len(reports) * 1000.0 / sim_ms
        changes, accepted, rejected = driver_key_changes(frames)
        print("  %s: %d presses and releases, report start %.0f us after the edge at most, median %.0f, 90 %% %.0f, "
              "least %.0f (last byte %.0f us later); %.0f reports/s, %d key changes at the driver"
              % (name, len(lat), max(lat), percentile(lat, 0.5), percentile(lat, 0.9), min(lat), 25 * char_us, rate,
                 len(changes)))
        check(all(crc_report_ok(f) for _, f in reports) and rejected == 0 and accepted == len(reports),
              "%s: CRC valid on all %d reports, frame_check accepts all (%d accepted, %d rejected)"
              % (name, len(reports), accepted, rejected))
        check(changes == [REPORT_KEY_BIT[KEY_DPAD_LEFT_PIN], 0] * KEY_PRESSES,
              "%s: the driver sees each of the %d presses and releases once" % (name, KEY_PRESSES))
        if name == KEY_FAST_IMAGE:
            check(max(lat) <= KEY_EDGE_MAX_US, "%s: every key edge on the line within %d us (most %.0f us)"
                  % (name, KEY_EDGE_MAX_US, max(lat)))
            check(950 <= rate <= 1000 + 2 * KEY_PRESSES * 1000.0 / sim_ms + 5,
                  "%s: %.0f reports/s, about 1000 plus %.0f key edges/s" % (name, rate, 2 * KEY_PRESSES * 1000.0 / sim_ms))
    n = min(len(reads[CRC_CAP_IMAGE][0]), len(reads[KEY_FAST_IMAGE][0])) - 1
    check(n > 50 and all(a[:n] == b[:n] for a, b in zip(reads[CRC_CAP_IMAGE], reads[KEY_FAST_IMAGE])),
          "%s: the first %d reads on both buses are the transactions of %s" % (KEY_FAST_IMAGE, n, CRC_CAP_IMAGE))

    for name in (CRC_CAP_IMAGE, KEY_FAST_IMAGE):
        bounce_events, t = [], 3000.0
        for press, release in BOUNCES:
            bounce_events += [(t + d, KEY_DPAD_LEFT_PIN, i % 2 == 0) for i, d in enumerate(press)]
            bounce_events += [(t + 20000 + d, KEY_DPAD_LEFT_PIN, i % 2 == 1) for i, d in enumerate(release)]
            t += 40000
        frames = key_stream(Mcu(*by_name[name]), cpi, bounce_events, int(t / 1000))[0]
        changes = driver_key_changes(frames)[0]
        print("  %s, %d bounced presses and releases: %d key changes at the driver" % (name, len(BOUNCES),
                                                                                      len(changes)))
        if name == KEY_FAST_IMAGE:
            check(changes == [REPORT_KEY_BIT[KEY_DPAD_LEFT_PIN], 0] * len(BOUNCES),
                  "%s: each bounced press and release is one press and one release at the driver" % name)

    mode, both = REPORT_KEY_BIT[KEY_MODE_PIN], REPORT_KEY_BIT[KEY_MODE_PIN] | REPORT_KEY_BIT[KEY_A_PIN]
    chord_events, t = [], 3000.0
    for d in CHORD_DELAYS_US:
        chord_events += [(t, KEY_MODE_PIN, True), (t + d, KEY_A_PIN, True),
                         (t + 20000, KEY_A_PIN, False), (t + 20000 + d, KEY_MODE_PIN, False)]
        t += 40000
    frames = key_stream(Mcu(*by_name[KEY_FAST_IMAGE]), cpi, chord_events, int(t / 1000))[0]
    changes = driver_key_changes(frames)[0]
    print("  %s, MODE then A after %s us, held 20 ms, A then MODE released: driver key words %s"
          % (KEY_FAST_IMAGE, list(CHORD_DELAYS_US), " ".join("%04x" % w for w in changes)))
    check(set(changes) <= {0, mode, both} and changes.count(both) == len(CHORD_DELAYS_US) and changes[-1] == 0,
          "%s: every chord reaches MODE+A, A never without MODE, no change while held" % KEY_FAST_IMAGE)

    keys, axes, rejected = idle_ghosts(KEY_FAST_IMAGE, Mcu(*by_name[KEY_FAST_IMAGE]), cpi, frame_check=True,
                                       report_crc=True, systick=True)
    check(not keys and not axes and not rejected, "%s: idle %d s, %d key changes, %d axis changes, %d frames rejected"
          % (KEY_FAST_IMAGE, IDLE_SECONDS, len(keys), axes, rejected))


def report_bytes(seq, payload, report_crc):
    """A report frame as write_frame builds it, with the CRC of change 8 when report_crc."""
    if not report_crc:
        return frame(seq, 0x02, payload)
    return frame(seq, 0x02, payload + struct.pack("<H", crc_xmodem(bytes([seq, 0x02, 16, 0]) + payload)))


def splice_ghosts(payload, report_crc, frame_check):
    ghosts = []
    for seq in range(1, 256):
        frames = [report_bytes((seq + n - 2) % 255 + 1, payload, report_crc) for n in range(4)]
        stream, at = b"".join(frames), len(frames[0])
        for p in range(at, at + len(frames[1])):
            for k in range(1, 25):
                for fill in (b"", b"\0"):
                    got = driver_payloads(stream[:p] + fill + stream[p + k:], frame_check, report_crc)[0]
                    ghosts += [g for g in got if g != payload]
    return ghosts


def test_splices(images, cpi):
    """The XOR check passes spliced reports, patch 1329 with the report CRC passes none."""
    print("spliced reports: every loss of 1 to 24 bytes inside a report, every sequence number")
    by_name = {name: (image, mapf) for name, image, mapf in images}
    for name, report_crc in ((ASYNC_IMAGE, False), (CRC_IMAGE, True)):
        mcu = Mcu(*by_name[name])
        usart_baud = LINK_RATES[1000000]
        part, steady = steady_part(line_frames(idle_stream(mcu, cpi, usart_baud, report_crc)))
        reports = [f for _, f in part if f[5] == 0x02]
        check(all(f == report_bytes(f[4], steady, report_crc) for f in reports),
              "%s: the %d reports on the line are the frames of the model" % (name, len(reports)))
        for frame_check in ((False, True) if not report_crc else (True,)):
            ghosts = splice_ghosts(steady, report_crc, frame_check)
            keys = {g[0] | g[1] << 8 for g in ghosts if g[:2] != steady[:2]}
            print("  %s, %s: %d spliced reports accepted, %d with keys pressed, key words %s"
                  % (name, "patch 1329 frame_check" + (" with the report CRC" if report_crc else "") if frame_check
                     else "XOR check", len(ghosts), sum(1 for g in ghosts if g[:2] != steady[:2]),
                     sorted("%04x" % k for k in keys)[:12]))
            if report_crc:
                check(not ghosts, "%s with the report CRC: no spliced report accepted" % name)
            elif not frame_check:
                check(STEP7_GHOST_KEYS in keys, "%s, XOR check: spliced reports with key word %04x accepted"
                      % (name, STEP7_GHOST_KEYS))


# rmmod and insmod do not reset the MCU, so a load can find it still at 1000000.
DRIVER_GET_VERSION = frame(0, 0x01, [0x02])
RELOAD_GAP_MS = 20      # 100 ms in the driver, shorter here: nothing on the MCU waits on time in between
SETTLE_MS = 5
RELOAD_FLAGS = (LINK_FLAG_REPORT_CRC, None, LINK_FLAG_REPORT_CRC)   # frame_check 1, 0, 1 as in the battery test


def run_line_until(mcu, sp, t_ms):
    while mcu.now < t_ms * mcu.line.ms_insns:
        main_loop_pass(mcu, sp)


def commod_sent(mcu, since, data0):
    """Start times of the type 1 frames with data0 the MCU sent since instruction time since."""
    return [(t, f) for t, f in mcu.line.sent if t >= since and len(f) > 8 and f[5] == 0x01 and f[8] == data0]


def stream_sensors():
    return (I2cSensor(I2C_LEFT * 4000, nack_every=NACK_EVERY[0]), I2cSensor(I2C_RIGHT * 4000, nack_every=NACK_EVERY[1]))


def driver_load(mcu, sp, flags):
    line, ms, fast = mcu.line, mcu.line.ms_insns, LINK_RATES[1000000]
    start = mcu.now
    line.host_send(start, DRIVER_GET_VERSION, rx_baud=fast)
    run_line_until(mcu, sp, start / ms + RELOAD_GAP_MS)
    version = bool(commod_sent(mcu, start, 0x02))
    lost, sent_at = line.overwritten, mcu.now
    line.host_send(sent_at, DRIVER_SET_PAR + link_request(2, 1000000, flags), rx_baud=fast)
    reply = []
    while not reply and mcu.now < sent_at + REPLY_WINDOW_MS * ms:
        main_loop_pass(mcu, sp)
        reply = commod_sent(mcu, sent_at, 0xF1)
    if not reply:
        return version, None, line.overwritten - lost, None
    t, f = reply[0]
    run_line_until(mcu, sp, (t + len(f) * line.char_insns(STOCK_BAUD)) / ms + SETTLE_MS)
    line.host_send(mcu.now, frame(3, 0x01, [0x02]), baud=fast)
    run_line_until(mcu, sp, mcu.now / ms + SETTLE_MS)
    return version, f, line.overwritten - lost, (t - sent_at) / ms


def test_reload_while_fast(images, cpi):
    print("driver reload while the link runs at 1000000 (Line model at %.2f cycles per instruction)" % cpi)
    for name, image, mapf in images:
        mcu = Mcu(image, mapf)
        crc = "link_report_crc" in mcu.sym
        sp = start_reports(mcu)
        mcu.insns_per_ms = INSNS_PER_MS
        mcu.irq_bytes(link_request(2, 1000000, LINK_FLAG_REPORT_CRC), sp)
        mcu.call("link_speed_poll", sp=sp)
        mcu.insns_per_ms = 0
        mcu.irq_bytes(frame(3, 0x01, [0x02]), sp)
        mcu.call("link_speed_poll", sp=sp)
        mcu.sensors_attach(stream_sensors())
        mcu.keys_released = True
        fast_keys = "key_fast_sample" in mcu.sym
        if fast_keys:
            mcu.key_wave = KeyWave([(t * 1000.0 + 300, KEY_DPAD_LEFT_PIN, t % 2 == 0) for t in range(0, 2000, 7)])
        mcu.cpi, mcu.tick_count = cpi, True
        mcu.line, mcu.now, mcu.events = Line(cpi, LINK_RATES[1000000], fast_keys), 0, []
        run_line_until(mcu, sp, STREAM_MS)
        for n, flags in enumerate(RELOAD_FLAGS):
            label = "%s, load %d%s" % (name, n + 1, " with the CRC flag" if flags else "")
            version, reply, lost, reply_ms = driver_load(mcu, sp, flags)
            want_flags = (flags or 0) if crc else link_flags(mcu)
            reports = [f for t, f in mcu.line.sent if t >= mcu.now - SETTLE_MS * mcu.line.ms_insns and len(f) > 5 and f[5] == 0x02]
            state = mcu.uc.mem_read(mcu.sym["link_state"], 1)[0]
            print("  %s: GET_VERSION %s, reply %s after %s ms, %d host bytes lost after GET_VERSION, BAUD %d, %d "
                  "reports in the last %d ms (%s bytes)" % (label, "answered" if version else "not answered",
                  reply.hex() if reply else None, "%.1f" % reply_ms if reply_ms is not None else "-", lost,
                  mcu.line.baud, len(reports), SETTLE_MS, sorted({len(f) for f in reports})))
            check(not version, "%s: the 115200 GET_VERSION is not answered while the link runs at 1000000" % label)
            check(lost == 0, "%s: no byte of set_parameter and the request lost (%d)" % (label, lost))
            check(reply is not None and reply_ok(reply, 0, 1000000, want_flags) and reply_ms < REPLY_WINDOW_MS,
                  "%s: OK reply within %d ms" % (label, REPLY_WINDOW_MS))
            check(mcu.line.baud == LINK_RATES[1000000] and state == 0, "%s: 1000000 committed" % label)
            check(reports and all(len(f) == (25 if want_flags else 23) for f in reports),
                  "%s: reports %s the CRC at the new rate" % (label, "with" if want_flags else "without"))
        mcu.cpi, mcu.tick_count, mcu.line, mcu.keys_released, mcu.key_wave = None, False, None, False, None


ADC_IRQ_IMAGE = KEY_FAST_IMAGE + "-adcirq"
ADC_FILTER_INDEXES = ("data_filter_adc0_index", "data_filter_adc1_index")
ADC_FILTER_LAST = 127       # ADC_SAMPLES - 1: the next call sums both 128-sample windows
LS_DATA, PARSE_DATA = 8, 8  # legacy_rx and McuProtocolMain states inside the data of a frame
# start of the first link confirmation before the ADC interrupt that sums: its header bytes 4 to 8 meet the sums
CONFIRM_LEADS_US = (45, 55, 65, 75)
LINK_COMMIT_MS = 200


def parser_states(mcu):
    """(legacy_rx state, its frame length, McuProtocolMain state)."""
    rx = mcu.uc.mem_read(mcu.sym["recovery_rx"], 6)
    return rx[0], rx[4] | rx[5] << 8, mcu.uc.mem_read(mcu.sym["cmd_parse_state"], 1)[0]


def confirm_against_adc_sums(mcu, sp, snap, lead_us):
    """First confirmation lead_us before the ADC sums: (bytes lost, answered, parser states 3 ms later)."""
    state, line, now, total, cpi = snap
    mcu.restore(state)
    mcu.line, mcu.now, mcu.total = copy.deepcopy(line), now, total
    mcu.sensors_attach(stream_sensors())
    mcu.keys_released, mcu.cpi, mcu.tick_count = True, cpi, True
    line, us = mcu.line, mcu.line.ms_insns / 1000.0
    adc = line.periodic["ADC_CMP_IRQHandler"]
    sums_at = adc[2] + 3 * adc[1]
    line.host_send(sums_at - lead_us * us, frame(3, 0x01, [0x02]), baud=LINK_RATES[1000000])
    while mcu.now < sums_at - adc[1] / 2:
        main_loop_pass(mcu, sp)
    for name in ADC_FILTER_INDEXES:
        mcu.w32(mcu.sym[name], ADC_FILTER_LAST)
    sent_at = mcu.now
    run_line_until(mcu, sp, mcu.now / line.ms_insns + 3)
    return line.overwritten, bool(commod_sent(mcu, sent_at - lead_us * us, 0x02)), parser_states(mcu)


def test_confirm_against_adc_sums(images, cpi):
    """Portal load 19 of 20 (mod/README.md change 10): the ADC sums cost the confirmation bytes, both parsers hang."""
    print("link confirmation at 1000000 against the ADC sums (Line model with TIMER2 and ADC at %.2f cycles per "
          "instruction)" % cpi)
    by_name = {name: (image, mapf) for name, image, mapf in images}
    for name in (KEY_FAST_IMAGE, ADC_IRQ_IMAGE):
        mcu = Mcu(*by_name[name])
        sp = start_reports(mcu)
        mcu.insns_per_ms = INSNS_PER_MS
        mcu.call("adc_config", sp=sp)
        mcu.call("timer_config", sp=sp)
        mcu.insns_per_ms = 0
        priorities = [mcu._irq_priority(16 + irq) for irq in (ADC_IRQ, TIMER2_IRQ, USART1_IRQ)]
        print("  %s: NVIC priority ADC %d, TIMER2 %d, USART1 %d" % (name, *priorities))
        mcu.sensors_attach(stream_sensors())
        mcu.keys_released, mcu.cpi, mcu.tick_count = True, cpi, True
        mcu.line, mcu.now, mcu.events = Line(cpi, STOCK_BAUD, True, adc=True), 0, []
        run_line_until(mcu, sp, STREAM_MS)
        sent_at = mcu.now
        mcu.line.host_send(sent_at, link_request(2, 1000000, LINK_FLAG_REPORT_CRC))
        while not commod_sent(mcu, sent_at, 0xF1):
            main_loop_pass(mcu, sp)
        run_line_until(mcu, sp, mcu.now / mcu.line.ms_insns + SETTLE_MS)
        check(mcu.line.baud == LINK_RATES[1000000], "%s: OK reply, switch to 1000000" % name)
        snap = (mcu.snapshot(), copy.deepcopy(mcu.line), mcu.now, mcu.total, cpi)
        swallowed = None
        for lead in CONFIRM_LEADS_US:
            lost, answered, (rx_state, rx_len, stock_state) = confirm_against_adc_sums(mcu, sp, snap, lead)
            print("  %s, GET_VERSION %d us before the sums: %d bytes lost, %s, legacy_rx state %d length %d, "
                  "McuProtocolMain state %d" % (name, lead, lost, "answered" if answered else "not answered", rx_state,
                                                 rx_len, stock_state))
            if name == ADC_IRQ_IMAGE:
                check(lost == 0 and answered, "%s: GET_VERSION %d us before the sums, no byte lost, answered" % (name, lead))
            elif rx_state == LS_DATA and stock_state == PARSE_DATA and rx_len > 250 and swallowed is None:
                swallowed = lead
        if name == ADC_IRQ_IMAGE:
            continue
        check(swallowed is not None, "%s: a confirmation that lost bytes 4 and 5 leaves both parsers in a long frame" % name)
        if swallowed is None:
            continue
        confirm_against_adc_sums(mcu, sp, snap, swallowed)
        run_line_until(mcu, sp, mcu.now / mcu.line.ms_insns + LINK_COMMIT_MS + SETTLE_MS)
        check(mcu.line.baud == STOCK_BAUD, "%s: no frame at 1000000, back at 115200 after the commit window" % name)
        replies = []
        for seq in range(4, 7):
            sent_at = mcu.now
            mcu.line.host_send(sent_at, link_request(seq, 1000000, LINK_FLAG_REPORT_CRC))
            run_line_until(mcu, sp, sent_at / mcu.line.ms_insns + REPLY_WINDOW_MS)
            replies += commod_sent(mcu, sent_at, 0xF1)
        rx_state, rx_len, stock_state = parser_states(mcu)
        print("  %s, then 3 requests at 115200: %d replies, legacy_rx state %d, McuProtocolMain state %d"
              % (name, len(replies), rx_state, stock_state))
        check(not replies and rx_state == LS_DATA and stock_state == PARSE_DATA,
              "%s: three requests at 115200 after it unanswered, both parsers still in the frame of %d bytes"
              % (name, rx_len))
    mcu.cpi, mcu.tick_count, mcu.line = None, False, None


RX_GAP_IMAGE = ADC_IRQ_IMAGE + "-rxgap"
RX_GAP_TRIALS = 12          # GET_VERSION frames per rate with 2 random bytes lost
RX_GAP_WAIT_MS = 5          # host silence after a broken frame, as between the driver's requests


def link_at(mcu, sp, cpi, rate):
    """Reports streaming on the Line model at rate (115200 or 1000000 with the CRC), as after a driver load."""
    if rate != 115200:
        mcu.insns_per_ms = INSNS_PER_MS
        mcu.irq_bytes(link_request(2, rate, LINK_FLAG_REPORT_CRC), sp)
        mcu.call("link_speed_poll", sp=sp)
        mcu.insns_per_ms = 0
        mcu.irq_bytes(frame(3, 0x01, [0x02]), sp)
        mcu.call("link_speed_poll", sp=sp)
    mcu.sensors_attach(stream_sensors())
    mcu.keys_released, mcu.cpi, mcu.tick_count = True, cpi, True
    baud = STOCK_BAUD if rate == 115200 else LINK_RATES[rate]
    mcu.line, mcu.now, mcu.events = Line(cpi, baud, "key_fast_sample" in mcu.sym), 0, []
    run_line_until(mcu, sp, STREAM_MS)
    return baud


def test_rx_gap(images, cpi):
    """Change 11: GET_VERSION frames with 2 random bytes lost at 115200 and 1000000, then a whole one 5 ms later."""
    print("receive gap (change 11): requests with lost bytes, then the next request")
    by_name = {name: (image, mapf) for name, image, mapf in images}
    for rate in (115200, 1000000):
        for name in (ADC_IRQ_IMAGE, RX_GAP_IMAGE):
            rng = random.Random(11)
            mcu = Mcu(*by_name[name])
            sp = start_reports(mcu)
            baud = link_at(mcu, sp, cpi, rate)
            hung = []
            for trial in range(RX_GAP_TRIALS):
                request = frame(3, 0x01, [0x02])
                lost = sorted(rng.sample(range(len(request)), 2))
                mcu.line.host_send(mcu.now, bytes(b for i, b in enumerate(request) if i not in lost), baud=baud)
                run_line_until(mcu, sp, mcu.now / mcu.line.ms_insns + RX_GAP_WAIT_MS)
                sent_at = mcu.now
                mcu.line.host_send(sent_at, frame(4, 0x01, [0x02]), baud=baud)
                run_line_until(mcu, sp, sent_at / mcu.line.ms_insns + RX_GAP_WAIT_MS)
                if not commod_sent(mcu, sent_at, 0x02):
                    hung.append(lost)
                    mcu.uc.mem_write(mcu.sym["recovery_rx"], b"\x00")
                    mcu.uc.mem_write(mcu.sym["cmd_parse_state"], b"\x00")
            print("  %s at %d: next request unanswered after losing bytes %s" % (name, rate, hung))
            if name == RX_GAP_IMAGE:
                check(not hung, "%s at %d: the next request answered after all %d broken ones" % (name, rate, RX_GAP_TRIALS))
            else:
                check(hung, "%s at %d: some losses leave the parsers in a long frame" % (name, rate))
            mcu.cpi, mcu.tick_count, mcu.line, mcu.keys_released = None, False, None, False


def test_request_during_start_up(mcu, snap, label):
    """A request before the main loop runs is kept and answered in its first pass."""
    crc_flag = None if link_flags(mcu) is None else LINK_FLAG_REPORT_CRC
    mcu.restore(snap)
    mcu.power_on()
    mcu.run_reset()
    sp = mcu.uc.reg_read(UC_ARM_REG_SP) - 64
    mcu.insns_per_ms = INSNS_PER_MS
    mcu.irq_bytes(DRIVER_GET_VERSION + DRIVER_SET_PAR + link_request(2, 1000000, LINK_FLAG_REPORT_CRC), sp)
    mcu.call("link_speed_poll", sp=sp)
    mcu.insns_per_ms = 0
    reply = mcu.dma_frames[-1] if mcu.dma_frames else b""
    check(reply_ok(reply, 0, 1000000, crc_flag) and bauds(mcu) == [LINK_RATES[1000000]],
          "%s: request from before the main loop answered in its first pass, then BAUD 72" % label)
    poll_at(mcu, sp, mcu.u32(mcu.sym["mcu_time_ms"]) + 201)
    check(bauds(mcu) == [STOCK_BAUD], "%s: no frame at the new rate, back to 115200 after 201 ms" % label)
    mcu.insns_per_ms = INSNS_PER_MS
    mcu.irq_bytes(link_request(4, 1000000, LINK_FLAG_REPORT_CRC), sp)
    mcu.call("link_speed_poll", sp=sp)
    mcu.insns_per_ms = 0
    check(mcu.dma_frames and reply_ok(mcu.dma_frames[-1], 0, 1000000, crc_flag),
          "%s: the next request is answered" % label)


HOST_RX_TRANSFER = 4    # qcom,rx-dma-len of the Odin 3 serial@89c000 (Armada patch 1303)
STEP8_IMAGE = MOD + "/work/step8-fcd85fdb/odin"


def reply_tail_delivered(mcu, snap, sp):
    """The host UART delivers 4-byte receive transfers (docs/device-tests/logs/link-diag)."""
    reply, _ = link_switch(mcu, snap, sp, 1000000, LINK_FLAG_REPORT_CRC)
    sent = len(reply) + len(mcu.tx)
    return sent, all(-(-(o + len(reply)) // HOST_RX_TRANSFER) * HOST_RX_TRANSFER - o <= sent
                     for o in range(HOST_RX_TRANSFER))


def test_reply_tail(mcu, snap, sp, label):
    sent, ok = reply_tail_delivered(mcu, snap, sp)
    check(ok, "%s: %d bytes before the switch complete the host transfer with the reply's tail" % (label, sent))


def check_status_length(reply, length):
    check(len(reply) == length, "status reply of %d bytes (%d expected)" % (len(reply), length))
    return len(reply) == length


def main():
    run_unit_tests("changes 1 and 2", [])
    run_unit_tests("change 3", ["-DMOD_RECOVERY=1", "-DMOD_TX_DMA=1", "-DMOD_LINK_SPEED=1"])
    images = [(name, MOD + "/out/odin3-mod-%s.bin" % name, MOD + "/work/%s/odin.map" % name)
              for name in ("recovery", "recovery-txdma", "recovery-txdma-link") + tuple(VARIANT_NAMES)]
    diag_images = [(name, MOD + "/out/odin3-mod-%s.bin" % name, MOD + "/work/%s/odin.map" % name) for name in DIAG_IMAGES]
    async_images = [(name, MOD + "/out/odin3-mod-%s.bin" % name, MOD + "/work/%s/odin.map" % name)
                    for name in (LINK_QUIET_IMAGE, ASYNC_IMAGE, ASYNC_DIAG_IMAGE, CRC_IMAGE, CRC_CAP_IMAGE, KEY_FAST_IMAGE,
                                 ADC_IRQ_IMAGE, RX_GAP_IMAGE)]
    status_bytes = dict({name: DIAG_STATUS_BYTES for name in DIAG_IMAGES}, **{ASYNC_DIAG_IMAGE: ASYNC_DIAG_STATUS_BYTES})
    for name, image, mapf in images + diag_images + async_images:
        mcu = Mcu(image, mapf)
        test_reset_path(mcu, name)
        check(bauds(mcu) == [STOCK_BAUD], "%s: USART1 starts at 115200 (BAUD %s)" % (name, bauds(mcu)))
        sp = mcu.uc.reg_read(UC_ARM_REG_SP) - 64
        snap = mcu.snapshot()
        test_upgrade_request(mcu, snap, sp)
        test_poll(mcu, snap, sp, status_bytes.get(name, 0))
        if "link" in name:
            test_link_speed(mcu, snap, sp, name)
        if "link_report_crc" in mcu.sym:
            test_report_crc(mcu, snap, sp, name)
        if "link" in name:
            test_reply_tail(mcu, snap, sp, name)
            test_request_during_start_up(mcu, snap, name)
    test_escalation(images[0][1], images[0][2])
    if os.path.exists(STEP8_IMAGE + ".bin"):
        step8 = Mcu(STEP8_IMAGE + ".bin", STEP8_IMAGE + ".map")
        test_reset_path(step8, "step 8 (fcd85fdb)")
        sp = step8.uc.reg_read(UC_ARM_REG_SP) - 64
        sent, ok = reply_tail_delivered(step8, step8.snapshot(), sp)
        check(not ok and sent == 16, "step 8 (fcd85fdb): the switch follows the 16 reply bytes, the host can keep "
              "up to 3 of them (%d bytes)" % sent)
    else:
        print("  %s.bin missing: the cut reply tail of step 8 is not reproduced" % STEP8_IMAGE)
    base = Mcu(MOD + "/work/baseline/odin.bin", MOD + "/work/baseline/odin.map")
    test_tx_dma(base, [(name, Mcu(image, mapf)) for name, image, mapf in images[1:]])
    link = Mcu(images[2][1], images[2][2])
    variants = [(VARIANT_NAMES[name], Mcu(image, mapf)) for name, image, mapf in images[3:]]
    test_adc_trigger_and_debug_line(images + async_images)
    test_stick_read_transactions(base, variants)
    cpi = test_report_timing(base, link, variants)
    real_time = [("stock", base, STICK_REST_VALUES), ("step 3", link, STICK_REST_VALUES)]
    if os.path.exists(STEP4_IMAGE + ".bin"):
        real_time.append(("step 4 (fd11ebf9)", Mcu(STEP4_IMAGE + ".bin", STEP4_IMAGE + ".map"), STICK_STEP4_VALUES))
    else:
        print("  %s.bin missing (README, Tests): the device result of step 4 is not reproduced" % STEP4_IMAGE)
    test_stick_read_real_time(cpi, real_time + [(VARIANT_NAMES[name], mcu, STICK_REST_VALUES)
                                                for (name, _, _), (_, mcu) in zip(images[3:], variants)
                                                if name in REAL_TIME_VARIANTS])
    for name, image, mapf in images[2:] + async_images:
        test_link_request_while_streaming(name, image, mapf, cpi)
    test_diag(images, diag_images)
    fitted = test_stick_async(images + async_images)
    test_stick_async_diag(images + async_images, fitted)
    test_idle_ghost_input(images + async_images, fitted)
    step7_cpi = test_step7_ghosts(images + async_images)
    test_splices(images + async_images, step7_cpi or fitted)
    test_crc_cap(async_images, step7_cpi or fitted)
    test_reload_while_fast([i for i in async_images if i[0] in (ASYNC_IMAGE, CRC_IMAGE, CRC_CAP_IMAGE, KEY_FAST_IMAGE)],
                           step7_cpi or fitted)
    test_key_fast(async_images, step7_cpi or fitted)
    test_confirm_against_adc_sums(async_images, step7_cpi or fitted)
    test_rx_gap(async_images, step7_cpi or fitted)
    print("%d checks, %d failed" % (checks, len(failures)))
    sys.exit(1 if failures else 0)


main()
