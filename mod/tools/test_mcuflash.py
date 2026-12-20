#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-2.0-only
"""Unknown bootloader details are modelled pessimistically (no CRC check, a resident session ignores a new 0xE9)."""

import contextlib
import importlib.util
import io
import os
import select
import struct
import tempfile
import threading
import time
import tty
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
spec = importlib.util.spec_from_file_location("mcuflash", os.path.join(HERE, "mcuflash.py"))
mcuflash = importlib.util.module_from_spec(spec)
spec.loader.exec_module(mcuflash)

REAL_IMAGES = [
    os.path.join(HERE, "..", "..", "patcher", "out", "odin3-controller-mod-crc-cap.bin"),
    os.path.join(HERE, "..", "..", "patcher", "out", "odin3-controller-mod-crc.bin"),
    os.path.join(HERE, "..", "..", "patcher", "out", "odin3-controller-mod-4iq.bin"),
]
VERSION_FORMAT = b"V%02d.10.001.01-synthetic\0"
SIM_MOD_MARK = b"SIM-MOD-F0"
BOOTLOADER_VERSION = b"B01.00.000.00 sim"
REPORT_PERIOD_S = 0.003
STATUS_PERIOD_S = 0.5


def make_image(size=18440, mod=False, fill=0x5A):
    image = bytearray([fill]) * size
    struct.pack_into("<II", image, 0, 0x20001120, mcuflash.APP_BASE + 0x101)
    image[0x400:0x400 + len(VERSION_FORMAT)] = VERSION_FORMAT
    if mod:
        image[0x500:0x500 + len(SIM_MOD_MARK)] = SIM_MOD_MARK
    for i in range(0x600, size, 7):  # make every frame distinct
        image[i] = (i >> 3) & 0xFF
    return bytes(image)


class FakeMcu(threading.Thread):

    def __init__(self, fd, app_image, **faults):
        super().__init__(daemon=True)
        self.fd = fd
        self.parser = mcuflash.LegacyParser()
        self.lock = threading.RLock()
        self.stop_event = threading.Event()
        self.seq = 0
        self.faults = faults
        self.rx_bytes = 0
        self.stored = bytearray(app_image)  # application area content
        self.marker_valid = True             # the info page at 0x08002400
        self.power_cycles = 0
        self._boot()


    def _boot(self):
        self.reports_on = False
        self.data_frames = 0
        self.expected_size = None
        self.session_fresh = False
        self.stuck = False
        self.next_status = time.monotonic() + STATUS_PERIOD_S
        if not self.marker_valid:
            self.mode = "bootloader"
            self.session_fresh = True
            if not self.faults.get("no_ea"):
                self._send([mcuflash.LEG_UPGRADE_READY])
        elif mcuflash.check_image(bytes(self.stored)):
            self.mode = "dead"  # marked valid but would fault: the dead image case
        else:
            self.mode = "app"

    def power_cycle(self):
        with self.lock:
            self.power_cycles += 1
            self.parser = mcuflash.LegacyParser()
            self._boot()


    def _send(self, payload, frame_type=mcuflash.LEG_TYPE_CMD):
        self.seq = self.seq % 255 + 1
        os.write(self.fd, mcuflash.leg_encode(self.seq, frame_type, bytes(payload)))

    def run(self):
        while not self.stop_event.is_set():
            readable, _, _ = select.select([self.fd], [], [], 0.001)
            with self.lock:
                if readable:
                    try:
                        data = os.read(self.fd, 4096)
                    except OSError:
                        return
                    self.rx_bytes += len(data)
                    for _, ftype, payload in self.parser.feed(data):
                        self._handle(ftype, payload)
                self._tick()

    def stop(self):
        self.stop_event.set()
        self.join(2)

    def _tick(self):
        if self.mode != "app":
            return
        now = time.monotonic()
        if self.reports_on:
            self._send(bytes(14), frame_type=mcuflash.REPORT_TYPE)
            time.sleep(REPORT_PERIOD_S)
        elif now >= self.next_status:
            self.next_status = now + STATUS_PERIOD_S
            self._send([0x01])  # stock status frame while reports are off


    def _app_version(self):
        start = self.stored.index(b"V%02d")
        text = bytes(self.stored[start:self.stored.index(b"\0", start)])
        return text.replace(b"%02d", b"09")

    def _handle(self, ftype, payload):
        if self.mode == "dead" or self.stuck:
            return
        if self.mode == "app":
            self._handle_app(ftype, payload)
        else:
            self._handle_bootloader(ftype, payload)

    def _handle_app(self, ftype, payload):
        if ftype != mcuflash.LEG_TYPE_CMD or not payload:
            return
        code = payload[0]
        if code == mcuflash.LEG_GET_VERSION:
            self._send(b"\x02" + self._app_version())
        elif code == mcuflash.SET_PARAMETER and len(payload) == 10 and payload[1] == 1:
            self._send([mcuflash.SET_PARAMETER])
            self.reports_on = struct.unpack(">i", payload[6:10])[0] >= 0
        elif code == mcuflash.MOD_STATUS and SIM_MOD_MARK in self.stored:
            self._send(struct.pack(mcuflash.MOD_STATUS_FORMAT, 0xF0, 1 + self.power_cycles,
                                   0, 1, 0x0C000000, 0, 0))
        elif code == mcuflash.LEG_UPGRADE_START and not self.faults.get("app_ignores_e9"):
            self.marker_valid = False  # drv_system_upgrade erases the info page
            self._boot()


    def _handle_bootloader(self, ftype, payload):
        if ftype == mcuflash.LEG_TYPE_DATA:
            self._bootloader_data(payload)
            return
        if ftype != mcuflash.LEG_TYPE_CMD or not payload:
            return
        code = payload[0]
        if code == mcuflash.LEG_GET_VERSION:
            self._send(b"\x02" + BOOTLOADER_VERSION)
        elif code == mcuflash.LEG_UPGRADE_START:
            if self.session_fresh and not self.faults.get("no_ea"):
                self._send([mcuflash.LEG_UPGRADE_READY])
        elif code == mcuflash.LEG_UPGRADE_PARAM and len(payload) == 9:
            self.expected_size, self.expected_crc = struct.unpack(">II", payload[1:9])
            self.stored = bytearray()  # the application area is erased
            self.session_fresh = False
            self._send([mcuflash.LEG_UPGRADE_PARAM])
        elif code == mcuflash.LEG_UPGRADE_LAST:
            if self.expected_size is not None and len(self.stored) == self.expected_size:
                self.marker_valid = True  # no CRC check: the pessimistic model
                if self.faults.get("power_loss_before_ee"):
                    self.power_cycle()
                    return
                self._send([mcuflash.LEG_UPGRADE_DONE])
                if self.faults.get("auto_start", True):
                    self._boot()
        elif code == mcuflash.LEG_NOP:
            self._send([mcuflash.LEG_NOP])

    def _bootloader_data(self, payload):
        if self.expected_size is None:
            return
        index = self.data_frames
        self.data_frames += 1
        if index == self.faults.get("nak_at"):
            self._send([0xEF])  # an unknown code, the frame is not stored
            return
        if index == self.faults.get("timeout_at"):
            self.stuck = True  # stops answering until power is cycled
            return
        self.stored += payload
        if index == self.faults.get("power_loss_at"):
            self.power_cycle()
            return
        self._send([mcuflash.LEG_UPGRADE_ACK])


class SimTest(unittest.TestCase):
    old_image = make_image(fill=0x11)
    new_image = make_image(fill=0x22, mod=True)

    def setUp(self):
        self.master, self.slave = os.openpty()
        tty.setraw(self.slave)
        self.port = os.ttyname(self.slave)
        self.tmp = tempfile.TemporaryDirectory()
        self.image_path = os.path.join(self.tmp.name, "new.bin")
        with open(self.image_path, "wb") as f:
            f.write(self.new_image)
        self.mcu = None

    def tearDown(self):
        if self.mcu:
            self.mcu.stop()
        os.close(self.master)
        os.close(self.slave)
        self.tmp.cleanup()

    def start(self, **faults):
        self.mcu = FakeMcu(self.master, self.old_image, **faults)
        self.mcu.start()
        return self.mcu

    def tool(self, *argv):
        out = io.StringIO()
        log = os.path.join(self.tmp.name, "mcuflash.log")
        with contextlib.redirect_stdout(out):
            code = mcuflash.main(["--port", self.port, "--log", log] + list(argv))
        self.output = out.getvalue()
        return code

    def flash(self, *extra):
        return self.tool("flash", self.image_path, "--i-have-the-owners-go", *extra)

    def assert_safe(self):
        """Never without a valid application unless the bootloader is resident."""
        with self.mcu.lock:
            if self.mcu.marker_valid:
                self.assertIn(bytes(self.mcu.stored), (self.old_image, self.new_image))
                self.assertNotEqual(self.mcu.mode, "dead")
            else:
                self.assertEqual(self.mcu.mode, "bootloader")

    def assert_new_app(self):
        with self.mcu.lock:
            self.assertTrue(self.mcu.marker_valid)
            self.assertEqual(bytes(self.mcu.stored), self.new_image)
            self.assertEqual(self.mcu.mode, "app")

    def assert_retry_succeeds(self):
        self.assert_safe()
        self.mcu.power_cycle()
        self.assertEqual(self.flash(), mcuflash.EXIT_OK, self.output)
        self.assert_new_app()


class FramingTest(unittest.TestCase):
    def test_frames_match_the_stock_driver_bytes(self):
        # As armada-direct packages/kernel/patches/0008-retroid-gamepad.patch sends them.
        self.assertEqual(mcuflash.leg_encode(2, 1, [0x02]),
                         bytes.fromhex("a5d35a3d 02 01 0100 02 00"))
        self.assertEqual(mcuflash.leg_encode(3, 1, mcuflash.set_parameter_payload(40, 7)),
                         bytes.fromhex("a5d35a3d 03 01 0a00 0501 00000028 00000007 23"))

    def test_file_info(self):
        image = make_image()
        info = mcuflash.file_info(image)
        self.assertEqual(info[0], 0xEB)
        self.assertEqual(struct.unpack(">II", info[1:]), (len(image), mcuflash.binascii.crc_hqx(image, 0)))
        self.assertEqual(mcuflash.binascii.crc_hqx(b"123456789", 0), 0x31C3)  # CRC-16/XMODEM check value

    def test_parser_resyncs(self):
        parser = mcuflash.LegacyParser()
        good = mcuflash.leg_encode(5, 1, b"\xEC")
        bad = bytearray(good)
        bad[-1] ^= 1
        stream = b"\x00\xA5\xD3\xA5" + bytes(bad) + good
        frames = []
        for b in stream:  # one byte at a time
            frames += parser.feed(bytes([b]))
        self.assertEqual(frames, [(5, 1, b"\xEC")])
        self.assertEqual(parser.checksum_errors, 1)


class ImageCheckTest(unittest.TestCase):
    def test_synthetic_image_passes(self):
        self.assertEqual(mcuflash.check_image(make_image()), [])

    def test_refusals(self):
        def patched(sp=0x20001120, reset=mcuflash.APP_BASE + 0x101, size=18440):
            image = bytearray(make_image(size=size))
            struct.pack_into("<II", image, 0, sp, reset)
            return bytes(image)

        for name, image in [
            ("too big", make_image(size=mcuflash.APP_AREA + 4)),
            ("odd size", make_image(size=18441)),
            ("too small", make_image()[:100]),
            ("SP in flash", patched(sp=0x08004000)),
            ("SP above SRAM", patched(sp=0x20002000)),
            ("SP misaligned", patched(sp=0x20001124)),
            ("reset even", patched(reset=mcuflash.APP_BASE + 0x100)),
            ("reset in vector table", patched(reset=mcuflash.APP_BASE + 0x11)),
            ("reset past the end", patched(reset=mcuflash.APP_BASE + 18440 + 1)),
            ("reset in the bootloader", patched(reset=0x08000101)),
        ]:
            with self.subTest(name):
                self.assertNotEqual(mcuflash.check_image(image), [])

    def test_real_images(self):
        found = [p for p in REAL_IMAGES if os.access(p, os.R_OK)]
        if not found:
            self.skipTest("no real image readable")
        for path in found:
            with self.subTest(path), open(path, "rb") as f:
                image = f.read()
                self.assertEqual(mcuflash.check_image(image), [])
                self.assertIsNotNone(mcuflash.expected_version(image))


class RefusalTest(SimTest):
    def test_no_owners_go_sends_nothing(self):
        mcu = self.start()
        self.assertEqual(self.tool("flash", self.image_path), mcuflash.EXIT_NO_CHANGE)
        self.assertEqual(mcu.rx_bytes, 0)

    def test_bad_image_sends_nothing(self):
        mcu = self.start()
        with open(self.image_path, "wb") as f:
            f.write(make_image(size=mcuflash.APP_AREA + 4))
        self.assertEqual(self.flash(), mcuflash.EXIT_NO_CHANGE)
        time.sleep(0.05)
        self.assertEqual(mcu.rx_bytes, 0)

    def test_dry_run_opens_nothing(self):
        out = io.StringIO()
        with contextlib.redirect_stdout(out):
            code = mcuflash.main(["--dry-run", "--log", os.path.join(self.tmp.name, "dry.log"),
                                  "flash", self.image_path])
        self.assertEqual(code, mcuflash.EXIT_OK)
        frames = [l for l in out.getvalue().splitlines() if l.startswith("a5 d3 5a 3d")]
        data_frames = -(-len(self.new_image) // mcuflash.LEG_CHUNK)
        # GET_VERSION, E9, EB, data, ED, NOP, then verify: GET_VERSION, F0, 05
        self.assertEqual(len(frames), 3 + data_frames + 2 + 3)
        self.assertEqual(frames[1], mcuflash.leg_encode(2, 1, [0xE9]).hex(" "))


class FlashTest(SimTest):
    def test_version_and_status(self):
        self.start()
        self.assertEqual(self.tool("version"), mcuflash.EXIT_OK)
        self.assertIn("application", self.output)
        self.assertEqual(self.tool("status"), mcuflash.EXIT_OK)
        self.assertIn("no 0xF0 reply", self.output)

    def test_flash_with_auto_start(self):
        self.start()
        self.assertEqual(self.flash(), mcuflash.EXIT_OK, self.output)
        self.assert_new_app()
        self.assertIn("0xF0 boot_count", self.output)
        self.assertEqual(self.tool("version"), mcuflash.EXIT_OK)
        self.assertIn("V09.10.001.01", self.output)

    def test_flash_bootloader_stays_until_power_cycle(self):
        mcu = self.start(auto_start=False)
        self.assertEqual(self.flash(), mcuflash.EXIT_NEEDS_POWER_CYCLE, self.output)
        self.assertTrue(mcu.marker_valid)
        mcu.power_cycle()
        self.assertEqual(self.tool("verify", self.image_path), mcuflash.EXIT_OK, self.output)
        self.assert_new_app()

    def test_missing_ea(self):
        self.start(no_ea=True)
        self.assertEqual(self.flash(), mcuflash.EXIT_OK, self.output)
        self.assertIn("no 0xEA, but the bootloader answers", self.output)
        self.assert_new_app()

    def test_app_ignores_e9(self):
        mcu = self.start(app_ignores_e9=True)
        self.assertEqual(self.flash(), mcuflash.EXIT_NO_CHANGE, self.output)
        self.assertEqual(bytes(mcu.stored), self.old_image)
        self.assert_safe()

    def test_nak_on_a_frame(self):
        self.start(nak_at=5)
        self.assertEqual(self.flash(), mcuflash.EXIT_BOOTLOADER, self.output)
        self.assert_safe()
        # Without a power cycle the stale session ignores 0xE9: the tool sends no data.
        frames_before = self.mcu.data_frames
        self.assertEqual(self.flash(), mcuflash.EXIT_BOOTLOADER, self.output)
        self.assertEqual(self.mcu.data_frames, frames_before)
        self.mcu.faults.pop("nak_at")
        self.assert_retry_succeeds()

    def test_timeout_mid_transfer(self):
        self.start(timeout_at=30)
        self.assertEqual(self.flash(), mcuflash.EXIT_BOOTLOADER, self.output)
        self.mcu.faults.pop("timeout_at")
        self.assert_retry_succeeds()

    def test_power_loss_mid_transfer_and_retry(self):
        mcu = self.start(power_loss_at=40)
        self.assertEqual(self.flash(), mcuflash.EXIT_BOOTLOADER, self.output)
        self.assert_safe()
        mcu.faults.pop("power_loss_at")
        # The power loss itself restarted the bootloader: a plain rerun works.
        self.assertEqual(self.flash(), mcuflash.EXIT_OK, self.output)
        self.assert_new_app()

    def test_power_loss_before_ee(self):
        mcu = self.start(power_loss_before_ee=True)
        code = self.flash()
        self.assertIn(code, (mcuflash.EXIT_OK, mcuflash.EXIT_BOOTLOADER), self.output)
        self.assert_safe()
        self.assert_new_app()

    def test_resident_bootloader_without_ea_needs_the_flag(self):
        mcu = self.start(no_ea=True)
        mcu.marker_valid = False
        mcu.power_cycle()
        self.assertEqual(self.flash(), mcuflash.EXIT_BOOTLOADER, self.output)
        self.assertEqual(mcu.data_frames, 0)
        self.assertEqual(self.flash("--just-power-cycled"), mcuflash.EXIT_OK, self.output)
        self.assert_new_app()


class SweepTest(SimTest):
    """Power loss, NAK and timeout at every data frame, with the timeouts scaled down."""

    def setUp(self):
        super().setUp()
        self.saved = {n: getattr(mcuflash, n) for n in
                      ("READY_TIMEOUT_MS", "PARAM_TIMEOUT_MS", "CHUNK_TIMEOUT_MS",
                       "DONE_TIMEOUT_MS", "NOP_TIMEOUT_MS", "DETECT_WINDOW_MS",
                       "REPORT_WINDOW_MS")}
        for name, value in self.saved.items():
            setattr(mcuflash, name, max(value // 20, 50))

    def tearDown(self):
        for name, value in self.saved.items():
            setattr(mcuflash, name, value)
        super().tearDown()

    def test_every_frame(self):
        frames = -(-len(self.new_image) // mcuflash.LEG_CHUNK)
        for fault in ("power_loss_at", "nak_at", "timeout_at"):
            for index in range(frames):
                with self.subTest(fault=fault, frame=index):
                    if self.mcu:
                        self.mcu.stop()
                        os.close(self.master)
                        os.close(self.slave)
                        self.master, self.slave = os.openpty()
                        tty.setraw(self.slave)
                        self.port = os.ttyname(self.slave)
                    self.start(**{fault: index})
                    self.assertEqual(self.flash(), mcuflash.EXIT_BOOTLOADER, self.output)
                    self.assert_safe()
                    self.mcu.faults.pop(fault)
                    self.assert_retry_succeeds()


if __name__ == "__main__":
    unittest.main(verbosity=2)
