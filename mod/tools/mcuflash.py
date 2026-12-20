#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-2.0-only
#
# The legacy framing, the receive parser, the bootloader update flow, the device
# detection by GET_VERSION and every timeout are ported from thor-gamepad.c
# (leg_encode, tg_parse_one, tg_legacy, tg_flash_locked, tg_detect_locked,
# tg_check_image) in https://github.com/AYNThorOS/android_kernel_ayn_common-modules
# at commit 8bb8fe8, by Iscle, licensed GPL-2.0-only ("SPDX-License-Identifier:
# GPL-2.0-only" in that file). This tool is therefore GPL-2.0-only as well.
# The protocol is documented in https://github.com/AYNThorOS/thor-gamepad-mcu
# docs/PROTOCOL.md, "Update protocol of the stock bootloader" (commit 8b3df3f).
# The file info CRC (CRC-16/XMODEM sent as BE32) follows the stock updater
# librsinput.so as decoded in https://github.com/portare-ch/portareos/issues/447.
"""Odin 3 controller MCU update tool for the stock bootloader (legacy UART link).

Subcommands
  version   GET_VERSION, says whether the application or the bootloader answers
  status    the 0xF0 status reply of the modified firmware, if present
  verify    GET_VERSION against the image, 0xF0, and a short report stream
  flash     checks the image, then 0xE9, 0xEB, data frames, 0xED, then verify

flash writes to the MCU and needs --i-have-the-owners-go. --dry-run prints every
frame instead of opening a device. Every byte sent and received is logged with
timestamps to the log file.
"""

import argparse
import binascii
import fcntl
import os
import re
import select
import struct
import sys
import termios
import time

# Values from thor-gamepad.c.
LEG_MAGIC = b"\xA5\xD3\x5A\x3D"
LEG_HDR_LEN = 8
LEG_MAX_DATA = 300
LEG_TYPE_CMD = 1
LEG_TYPE_DATA = 3
LEG_NOP = 0x01
LEG_GET_VERSION = 0x02
LEG_UPGRADE_START = 0xE9
LEG_UPGRADE_READY = 0xEA
LEG_UPGRADE_PARAM = 0xEB
LEG_UPGRADE_ACK = 0xEC
LEG_UPGRADE_LAST = 0xED
LEG_UPGRADE_DONE = 0xEE
LEG_CHUNK = 256
RX_BUF = 1024  # TG_RX_BUF: a full buffer that does not parse is noise

# Timeouts in ms, as in thor-gamepad.c (tg_write, tg_flash_locked, tg_detect_locked).
WRITE_TIMEOUT_MS = 200
READY_TIMEOUT_MS = 3000
PARAM_TIMEOUT_MS = 2000
CHUNK_TIMEOUT_MS = 2000
DONE_TIMEOUT_MS = 3000
NOP_TIMEOUT_MS = 1000
DETECT_WINDOW_MS = 2000
VERSION_TIMEOUT_MS = 100

BAUD = termios.B115200

# Odin 3 stock application (docs/firmware-overview.md) and the mod (mod/README.md).
SET_PARAMETER = 0x05
REPORT_TYPE = 2
REPORT_PAYLOAD = 14
MOD_STATUS = 0xF0
MOD_STATUS_FORMAT = "<BHBBIII"
REPORT_WINDOW_MS = 1000
MIN_REPORTS = 10  # stock rate is about 344 per second at frame_rate 0 (armada#808)

# Image limits, the same values as tools/check_image.py.
APP_BASE = 0x08002800
APP_AREA = 22 * 1024
SRAM_BASE = 0x20000000
SRAM_MIN = 6 * 1024
VECTOR_BYTES = 51 * 4

EXIT_OK = 0
EXIT_NO_CHANGE = 1          # refused or failed before the application was touched
EXIT_BOOTLOADER = 2         # bootloader resident, application area not marked valid
EXIT_UNKNOWN = 3            # state could not be determined
EXIT_NEEDS_POWER_CYCLE = 4  # image marked valid (0xEE), bootloader still running


class Log:

    def __init__(self, path):
        self.file = open(path, "a", buffering=1)
        self.start = time.monotonic()
        self.line("log start %s" % time.strftime("%Y-%m-%d %H:%M:%S %z"))

    def line(self, text):
        self.file.write("%10.6f %s\n" % (time.monotonic() - self.start, text))

    def traffic(self, direction, blob):
        self.line("%s %s" % (direction, blob.hex(" ")))

    def close(self):
        self.line("log end")
        self.file.close()

    def note(self, text):
        print(text)
        self.line("# " + text)


def leg_encode(seq, frame_type, payload):
    body = bytes([seq, frame_type]) + struct.pack("<H", len(payload)) + bytes(payload)
    checksum = 0
    for b in body:
        checksum ^= b
    return LEG_MAGIC + body + bytes([checksum])


class LegacyParser:
    """Byte stream to legacy frames, resyncing one byte at a time (tg_parse_one)."""

    def __init__(self):
        self.buf = bytearray()
        self.checksum_errors = 0

    def _parse_one(self):
        """Returns (bytes consumed, frame or None); 0 consumed when more bytes are needed."""
        b = self.buf
        if b[0] != LEG_MAGIC[0]:
            return 1, None
        for i in range(1, 4):
            if i >= len(b):
                return 0, None
            if b[i] != LEG_MAGIC[i]:
                return 1, None
        if len(b) < LEG_HDR_LEN:
            return 0, None
        plen = b[6] | b[7] << 8
        if plen > LEG_MAX_DATA:
            return 1, None
        flen = LEG_HDR_LEN + plen + 1
        if len(b) < flen:
            return 0, None
        checksum = 0
        for x in b[4:flen - 1]:
            checksum ^= x
        if checksum != b[flen - 1]:
            self.checksum_errors += 1
            return 1, None
        return flen, (b[4], b[5], bytes(b[LEG_HDR_LEN:LEG_HDR_LEN + plen]))

    def feed(self, data):
        frames = []
        self.buf += data
        while self.buf:
            used, frame = self._parse_one()
            if not used:
                break
            del self.buf[:used]
            if frame:
                frames.append(frame)
        if len(self.buf) >= RX_BUF:
            self.buf.clear()
        return frames


class Link:

    dry_run = False

    def __init__(self, port, log):
        self.log = log
        self.seq = 0
        self.parser = LegacyParser()
        self.reports = 0
        self.fd = os.open(port, os.O_RDWR | os.O_NOCTTY | os.O_NONBLOCK)
        try:
            fcntl.flock(self.fd, fcntl.LOCK_EX | fcntl.LOCK_NB)
            fcntl.ioctl(self.fd, termios.TIOCEXCL)
            self._configure()
        except OSError:
            os.close(self.fd)
            raise
        log.line("opened %s" % port)

    def _configure(self):
        attrs = termios.tcgetattr(self.fd)
        attrs[0] = 0
        attrs[1] = 0
        attrs[2] = termios.CS8 | termios.CREAD | termios.CLOCAL
        attrs[3] = 0
        attrs[4] = BAUD
        attrs[5] = BAUD
        attrs[6][termios.VMIN] = 0
        attrs[6][termios.VTIME] = 0
        termios.tcsetattr(self.fd, termios.TCSANOW, attrs)
        termios.tcflush(self.fd, termios.TCIOFLUSH)

    def close(self):
        fcntl.ioctl(self.fd, termios.TIOCNXCL)
        os.close(self.fd)

    def send(self, frame_type, payload):
        self.seq = (self.seq + 1) & 0xFF
        frame = leg_encode(self.seq, frame_type, payload)
        self.log.traffic("TX", frame)
        deadline = time.monotonic() + WRITE_TIMEOUT_MS / 1000
        sent = 0
        while sent < len(frame):
            left = deadline - time.monotonic()
            if left <= 0:
                raise TimeoutError("write timeout after %d of %d bytes" % (sent, len(frame)))
            _, writable, _ = select.select([], [self.fd], [], left)
            if writable:
                sent += os.write(self.fd, frame[sent:])

    def receive(self, timeout_ms):
        readable, _, _ = select.select([self.fd], [], [], max(timeout_ms, 0) / 1000)
        if not readable:
            return []
        data = os.read(self.fd, 4096)
        if not data:
            return []
        self.log.traffic("RX", data)
        return self.parser.feed(data)

    def request(self, frame_type, payload, want, timeout_ms):
        """Returns the first type-1 reply whose first byte is in want, None at the timeout (tg_legacy)."""
        self.send(frame_type, payload)
        if not want:
            return None
        deadline = time.monotonic() + timeout_ms / 1000
        while True:
            left = (deadline - time.monotonic()) * 1000
            if left <= 0:
                self.log.line("# no reply in %d ms (wanted %s)" % (timeout_ms, bytes(want).hex(" ")))
                return None
            for _, ftype, data in self.receive(left):
                if ftype == REPORT_TYPE and len(data) == REPORT_PAYLOAD:
                    self.reports += 1
                elif ftype == LEG_TYPE_CMD and data and data[0] in want:
                    return data
                else:
                    self.log.line("# other frame type %d: %s" % (ftype, data.hex(" ")))

    def collect_reports(self, window_ms):
        self.reports = 0
        deadline = time.monotonic() + window_ms / 1000
        while True:
            left = (deadline - time.monotonic()) * 1000
            if left <= 0:
                return self.reports
            for _, ftype, data in self.receive(left):
                if ftype == REPORT_TYPE and len(data) == REPORT_PAYLOAD:
                    self.reports += 1


class DryRunLink:

    dry_run = True

    def __init__(self, log):
        self.log = log
        self.seq = 0
        self.reports = 0

    def close(self):
        pass

    def send(self, frame_type, payload):
        self.seq = (self.seq + 1) & 0xFF
        frame = leg_encode(self.seq, frame_type, payload)
        self.log.traffic("DRY-TX", frame)
        print(frame.hex(" "))

    def request(self, frame_type, payload, want, timeout_ms):
        self.send(frame_type, payload)
        return bytes(want[:1]) if want else None

    def collect_reports(self, window_ms):
        return 0


def check_image(image):
    """An image that faults before its link is up could not be replaced over the UART (tg_check_image)."""
    if len(image) < VECTOR_BYTES:
        return ["size %d is smaller than the vector table (%d)" % (len(image), VECTOR_BYTES)]
    problems = []
    if len(image) > APP_AREA:
        problems.append("size %d exceeds the %d byte application area" % (len(image), APP_AREA))
    if len(image) % 4:
        problems.append("size %d is not a multiple of 4" % len(image))
    sp, reset = struct.unpack_from("<II", image, 0)
    if not SRAM_BASE < sp <= SRAM_BASE + SRAM_MIN or sp % 8:
        problems.append("initial SP 0x%08x is not 8-byte aligned inside SRAM" % sp)
    if not (reset & 1 and APP_BASE + VECTOR_BYTES <= reset - 1 < APP_BASE + len(image)):
        problems.append("reset vector 0x%08x is not odd or not inside the image" % reset)
    return problems


def expected_version(image):
    """Regex for the GET_VERSION text of an image whose version format is 'V%02d...'."""
    m = re.search(rb"V%02d[\x20-\x7e]*", image)
    if not m:
        return None
    return re.compile(re.escape(m.group(0).decode()).replace(re.escape("%02d"), r"\d{2}") + r"\Z")


def file_info(image):
    """0xEB with size and CRC-16/XMODEM, both BE32, as the stock updater sends them."""
    return bytes([LEG_UPGRADE_PARAM]) + struct.pack(">II", len(image), binascii.crc_hqx(image, 0))


def detect(link):
    """The bootloader may answer for a while after reset, so only a window without an app answer counts (tg_detect_locked)."""
    if link.dry_run:
        link.request(LEG_TYPE_CMD, [LEG_GET_VERSION], (LEG_GET_VERSION,), VERSION_TIMEOUT_MS)
        return "app", "(dry run)"
    deadline = time.monotonic() + DETECT_WINDOW_MS / 1000
    bootloader_text = None
    while time.monotonic() < deadline:
        reply = link.request(LEG_TYPE_CMD, [LEG_GET_VERSION], (LEG_GET_VERSION,), VERSION_TIMEOUT_MS)
        if reply and len(reply) > 1:
            text = reply[1:].decode("ascii", "replace")
            if reply[1] != ord("B"):
                return "app", text
            bootloader_text = text
    if bootloader_text is not None:
        return "bootloader", bootloader_text
    return "silent", ""


def read_status(link):
    deadline = time.monotonic() + DETECT_WINDOW_MS / 1000
    while time.monotonic() < deadline:
        reply = link.request(LEG_TYPE_CMD, [MOD_STATUS], (MOD_STATUS,), VERSION_TIMEOUT_MS)
        if link.dry_run:
            return None
        if reply and len(reply) >= struct.calcsize(MOD_STATUS_FORMAT):
            fields = struct.unpack_from(MOD_STATUS_FORMAT, reply)
            return dict(zip(("code", "boot_count", "boot_failures", "record_present",
                             "reset_flags", "fault_pc", "fault_lr"), fields))
    return None


def print_status(log, status):
    if status is None:
        log.note("no 0xF0 reply (stock firmware, bootloader, or no answer)")
        return
    log.note("0xF0 boot_count %(boot_count)d boot_failures %(boot_failures)d "
             "record_present %(record_present)d reset_flags 0x%(reset_flags)08x "
             "fault_pc 0x%(fault_pc)08x fault_lr 0x%(fault_lr)08x" % status)


def set_parameter_payload(debounce, frame_rate):
    return bytes([SET_PARAMETER, 1]) + struct.pack(">ii", debounce, frame_rate)


def verify(link, log, image, args):
    state, text = detect(link)
    if state == "bootloader":
        log.note("the bootloader answers \"%s\": the image is not running. If 0xEE was "
                 "received, power-cycle the MCU and run verify again" % text)
        return EXIT_NEEDS_POWER_CYCLE
    if state == "silent":
        log.note("no answer to GET_VERSION: state unknown")
        return EXIT_UNKNOWN
    log.note("application answers \"%s\"" % text)
    pattern = expected_version(image)
    if pattern is None:
        log.note("the image has no V%02d version format: version not compared")
    elif not link.dry_run and not pattern.match(text):
        log.note("version does not match the image (%s)" % pattern.pattern)
        return EXIT_UNKNOWN
    print_status(log, read_status(link))
    link.request(LEG_TYPE_CMD, set_parameter_payload(args.debounce, args.frame_rate),
                 (SET_PARAMETER,), VERSION_TIMEOUT_MS)
    reports = link.collect_reports(REPORT_WINDOW_MS)
    if link.dry_run:
        return EXIT_OK
    log.note("%d reports in %d ms" % (reports, REPORT_WINDOW_MS))
    if reports < MIN_REPORTS:
        log.note("fewer than %d reports: the image does not report normally" % MIN_REPORTS)
        return EXIT_UNKNOWN
    log.note("verified")
    return EXIT_OK


def enter_bootloader(link, log, args):
    """Returns None for a fresh bootloader session, else an exit code."""
    state, text = detect(link)
    if state == "silent":
        log.note("no answer to GET_VERSION: nothing was changed")
        return EXIT_NO_CHANGE
    log.note("%s answers \"%s\"" % ("application" if state == "app" else "bootloader", text))
    # Sent once, as the stock driver does: a repeat would reach the bootloader.
    if link.request(LEG_TYPE_CMD, [LEG_UPGRADE_START], (LEG_UPGRADE_READY,), READY_TIMEOUT_MS):
        return None
    if state == "bootloader" and not args.just_power_cycled:
        log.note("the resident bootloader sent no 0xEA, so it may hold a partial "
                 "transfer. Power-cycle the MCU and run flash again (add "
                 "--just-power-cycled if it again sends no 0xEA)")
        return EXIT_BOOTLOADER
    if state == "bootloader":
        return None
    state, text = detect(link)
    if state == "app":
        log.note("no 0xEA and the application still answers: nothing was changed")
        return EXIT_NO_CHANGE
    if state == "silent":
        log.note("no 0xEA and no answer after 0xE9: state unknown, the bootloader "
                 "may be resident. Power-cycle the MCU and run version")
        return EXIT_UNKNOWN
    # The application just reset into the bootloader, so its session is fresh.
    log.note("no 0xEA, but the bootloader answers \"%s\": continuing" % text)
    return None


def transfer(link, log, image):
    """Each frame is sent once, since the bootloader checks no CRC and a repeated stored frame could be marked valid."""
    if not link.request(LEG_TYPE_CMD, file_info(image),
                        (LEG_UPGRADE_PARAM, LEG_UPGRADE_ACK), PARAM_TIMEOUT_MS):
        log.note("no answer to the file info: the bootloader stays resident")
        return EXIT_BOOTLOADER
    for offset in range(0, len(image), LEG_CHUNK):
        chunk = image[offset:offset + LEG_CHUNK]
        if not link.request(LEG_TYPE_DATA, chunk, (LEG_UPGRADE_ACK, LEG_UPGRADE_PARAM),
                            CHUNK_TIMEOUT_MS):
            log.note("no acknowledgement for the frame at offset %d of %d: stopped, the "
                     "bootloader stays resident. Power-cycle the MCU and run flash "
                     "again" % (offset, len(image)))
            return EXIT_BOOTLOADER
    if not link.request(LEG_TYPE_CMD, [LEG_UPGRADE_LAST], (LEG_UPGRADE_DONE,), DONE_TIMEOUT_MS):
        return None
    return EXIT_OK


def flash(link, log, image, args):
    code = enter_bootloader(link, log, args)
    if code is not None:
        return code
    log.note("bootloader ready, sending %d bytes in %d frames"
             % (len(image), -(-len(image) // LEG_CHUNK)))
    code = transfer(link, log, image)
    if code is None:
        log.note("no 0xEE after 0xED: checking which side runs")
        state, text = detect(link)
        if state != "app":
            log.note("state after the missing 0xEE is \"%s\"" % state)
            return EXIT_BOOTLOADER if state == "bootloader" else EXIT_UNKNOWN
        return verify(link, log, image, args)
    if code != EXIT_OK:
        return code
    log.note("0xEE received: the image is marked valid")
    # The stock flow answers 0xEE with a NOP; harmless if unanswered.
    link.request(LEG_TYPE_CMD, [LEG_NOP], (LEG_NOP,), NOP_TIMEOUT_MS)
    return verify(link, log, image, args)


def parse_args(argv):
    parser = argparse.ArgumentParser(description=__doc__,
                                     formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--port", help="tty of the MCU link (see README.md)")
    parser.add_argument("--dry-run", action="store_true",
                        help="print every frame instead of opening a device")
    parser.add_argument("--log", default=time.strftime("mcuflash-%Y%m%d-%H%M%S.log"),
                        help="log file (default %(default)s)")
    parser.add_argument("--debounce", type=int, default=40,
                        help="set_parameter debounce for the report check (default 40, as the stock driver)")
    parser.add_argument("--frame-rate", type=int, default=0,
                        help="set_parameter frame_rate for the report check (default 0)")
    sub = parser.add_subparsers(dest="command", required=True)
    sub.add_parser("version")
    sub.add_parser("status")
    verify_parser = sub.add_parser("verify")
    verify_parser.add_argument("image")
    flash_parser = sub.add_parser("flash")
    flash_parser.add_argument("image")
    flash_parser.add_argument("--i-have-the-owners-go", action="store_true", dest="owners_go")
    flash_parser.add_argument("--just-power-cycled", action="store_true",
                              help="the MCU was power-cycled since the last transfer attempt")
    return parser.parse_args(argv)


def main(argv=None):
    args = parse_args(argv)
    image = None
    if args.command in ("flash", "verify"):
        with open(args.image, "rb") as f:
            image = f.read()
    if args.command == "flash":
        problems = check_image(image)
        if problems:
            for problem in problems:
                print("refused:", problem)
            return EXIT_NO_CHANGE
        print("image ok: %d bytes, CRC-16/XMODEM 0x%04x" % (len(image), binascii.crc_hqx(image, 0)))
        if not args.dry_run and not args.owners_go:
            print("refused: flash writes to the MCU and needs --i-have-the-owners-go")
            return EXIT_NO_CHANGE
    if not args.dry_run and not args.port:
        print("refused: --port is required unless --dry-run is given")
        return EXIT_NO_CHANGE

    log = Log(args.log)
    log.line("argv %s" % " ".join(sys.argv if argv is None else argv))
    if args.dry_run:
        log.note("dry run: nothing is opened or sent, every reply below is assumed")
    link = DryRunLink(log) if args.dry_run else Link(args.port, log)
    try:
        if args.command == "version":
            state, text = detect(link)
            log.note({"app": "application", "bootloader": "bootloader",
                      "silent": "no answer"}[state] + (" \"%s\"" % text if text else ""))
            return EXIT_OK if state != "silent" else EXIT_UNKNOWN
        if args.command == "status":
            print_status(log, read_status(link))
            return EXIT_OK
        if args.command == "verify":
            return verify(link, log, image, args)
        return flash(link, log, image, args)
    finally:
        link.close()
        log.close()


if __name__ == "__main__":
    sys.exit(main())
