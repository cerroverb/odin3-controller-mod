mcuflash.py is the host-side update tool for the stock AYN bootloader of the Odin 3 controller MCU. It has never been run against the MCU.

License and sources
- GPL-2.0-only, because the protocol logic is ported from thor-gamepad.c (leg_encode, tg_parse_one, tg_legacy, tg_flash_locked, tg_detect_locked, tg_check_image), https://github.com/AYNThorOS/android_kernel_ayn_common-modules at commit 8bb8fe8, author Iscle, "SPDX-License-Identifier: GPL-2.0-only".
- Protocol description, https://github.com/AYNThorOS/thor-gamepad-mcu docs/PROTOCOL.md section "Update protocol of the stock bootloader" and docs/DESIGN.md, commit 8b3df3f.
- File info with size and CRC-16/XMODEM, both BE32, data frames of 256 bytes with frame type 3, finish 0xED, from the stock updater librsinput.so as decoded in https://github.com/portare-ch/portareos/issues/447. The Thor driver sends 0 as CRC and says the bootloader ignores it. This tool sends what the stock updater sends.
- Odin 3 sub-commands, report frame and flash layout from ../../docs/firmware-overview.md and ../../docs/recovery.md, the 0xF0 reply from ../README.md, the image limits from check_image.py.
- GET_VERSION and set_parameter frames checked byte for byte against the rsinput driver (Armada kernel patch 0008-retroid-gamepad.patch).

Commands
- version, GET_VERSION polled for 2 s. A reply starting with B is the bootloader, anything else the application.
- status, the mod's 0xF0 reply (boot count, failures, record present, reset flags, fault PC and LR). The stock firmware does not answer it.
- verify IMAGE, GET_VERSION compared with the version format inside IMAGE, then 0xF0, then set_parameter (debounce 40, frame_rate 0 by default) and a count of 14-byte reports over 1 s (at least 10 needed). The stock and mod images share one version string, so verify cannot tell them apart by version. Only 0xF0 does.
- flash IMAGE --i-have-the-owners-go, the full flow below.
- --dry-run with any command prints every frame and opens nothing. --log FILE sets the log, which holds every byte sent and received with timestamps.

The flash flow
1. Image checks before anything is opened. Size at most 22 KB and a multiple of 4, initial SP 8-byte aligned in SRAM (0x20000000 to 0x20001800), reset vector odd, behind the vector table and inside the image. Anything else is refused.
2. GET_VERSION for up to 2 s to see who answers.
3. 0xE9 once, wait 3 s for 0xEA. Without 0xEA the tool polls GET_VERSION again. If the bootloader answers, the application just reset into it and the session is fresh, so the tool continues. If the application answers, nothing was changed. If nothing answers, the state is unknown and the tool stops.
4. If the bootloader was already resident at step 2, it must answer 0xE9 with 0xEA, else the tool stops, because that session may hold an earlier partial transfer. After a power cycle --just-power-cycled lets it continue without 0xEA.
5. 0xEB file info (2 s for 0xEB or 0xEC), the image in 256-byte frames (2 s for 0xEC or 0xEB each), 0xED (3 s for 0xEE), then the NOP 0x01 (1 s, reply optional), then verify.

Every frame is sent once. A frame is never re-sent within a bootloader session, because the bootloader probably does not check the CRC (the Thor driver sends 0), so a repeated frame that was stored anyway would shift the image and could be marked valid. A failed transfer leaves the info page erased, so the bootloader stays resident. The retry is a power cycle of the MCU and a new run of flash.

Exit codes
- 0, done and verified.
- 1, refused or stopped with the application untouched.
- 2, the bootloader is resident and no image is marked valid. Power-cycle the MCU and run flash again.
- 3, state unknown. Stop, keep the log, do not power off, report.
- 4, 0xEE received but the bootloader still runs. Power-cycle the MCU and run verify.

Tests (test_mcuflash.py, 2026-12-19 on the Ultra, 20 tests, all passed, about 2 minutes)

```
cd mod/tools && python3 -I -W error::ResourceWarning test_mcuflash.py
```

A pty pair, one end the tool, the other a fake MCU thread with the stock application, the mod's 0xF0 and the bootloader. Unknown bootloader details are modelled pessimistically (no CRC check, marks valid at 0xED when the size matches, a session that took a file info ignores a new 0xE9). Cases are frame bytes against the rsinput driver, parser resync, ten image refusals, the factory image and both mod images pass the checks, no bytes sent without the flag or for a bad image, dry run, a normal flash with and without the bootloader starting the image by itself, missing 0xEA, an application that ignores 0xE9, a NAK, a timeout and a power loss mid-transfer, a power loss between 0xED and 0xEE, a resident bootloader without 0xEA, and a sweep of power loss, NAK and timeout at each of the 73 data frames with shortened timeouts. After every case the fake MCU either has a valid marker over the old or the new image, or no marker with the bootloader resident, and after a power cycle a new run of flash succeeds.

Dry run of the factory image (sha256 fbc935ba775f642a...), 18440 bytes, CRC-16/XMODEM 0x631c, 73 frames, the last one 8 bytes. File info frame a5 d3 5a 3d 03 01 09 00 eb 00 00 48 08 00 00 63 1c df. The mod images built before the rebase gave 0xaff4 (19640 bytes) and 0xba92 (19760 bytes). The rebased images give 0x3e82 (odin3-mod-recovery.bin, 19680 bytes) and 0xb023 (odin3-mod-recovery-txdma.bin, 19800 bytes), computed with binascii.crc_hqx, not with a dry run of mcuflash.py.

What only a device run can prove
- That the bootloader answers as described (0xEA after 0xE9, the ack codes, B in GET_VERSION), accepts these images and starts them, with or without a power cycle after 0xEE.
- What a repeated 0xEB or 0xE9 does in a resident bootloader, and whether it checks the CRC.
- That the real tty passes the bytes at 115200 with these timeouts.

Procedure (text only, not tested, blocked on two open points)

The MCU link is UART 89c000.serial (device tree alias serial2), serdev controller serial1, client serial1-0, bound to the rsinput driver. The MCU power is vdd_mcu_3v3 (shared with the I2C devices 0-003c and 1-003c) and enable-gpios TLMM GPIO 85, both driven by rsinput. Linux creates no tty for a UART that has a serdev child in the device tree (tty_port_register_device_attr_serdev and serdev_controller_add in mainline drivers/tty), so unbinding rsinput does not give a tty. No /dev/ttyHS node exists on the Ultra today.

Open point 1. The only route to a tty is a boot with the gamepad node /soc@0/geniqup@8c0000/serial@89c000/gamepad set to status = "disabled" in the device tree, edited the way the paddle debounce dtb change was made. The UART then registers as /dev/ttyHS2 (qcom_geni_serial takes the line from the serial alias, inference to check with ls). rsinput then does not probe, so nothing drives GPIO 85, and whether the MCU has power is unknown.
Open point 2. Exit codes 2 and 4 need a power cycle of the MCU. On that route no driver owns GPIO 85, and no tested way exists to cycle it. A flash must not start until a power cycle method is proven with the stock application (version answers, cycle, version answers again).

With both points settled, the order of ../README.md applies, the stock round trip first. On a boot with the gamepad node disabled

```
echo "=== check the tty and that rsinput is not bound ==="
ls -l /dev/ttyHS2
ls /sys/bus/serial/drivers/rsinput/
echo "=== give the current user access until the next boot ==="
sudo chown $USER /dev/ttyHS2
echo "=== who answers ==="
cd mod/tools
mkdir -p logs
python3 -I mcuflash.py --port /dev/ttyHS2 --log logs/version.log version
python3 -I mcuflash.py --port /dev/ttyHS2 --log logs/status.log status
echo "=== dry run of the factory image ==="
python3 -I mcuflash.py --dry-run --log logs/dry.log flash /var/opt/odin3-mcu-answer-key/mcuapp_firmware.bin
echo "=== stock round trip ==="
python3 -I mcuflash.py --port /dev/ttyHS2 --log logs/flash-stock.log flash /var/opt/odin3-mcu-answer-key/mcuapp_firmware.bin --i-have-the-owners-go
echo "exit code $?"
```

Stop at the first exit code other than 0 and keep logs/. Restore the driver by booting the normal device tree. rsinput then binds serial1-0, powers the MCU and sends its init sequence. Check with

```
echo "=== rsinput bound again ==="
ls /sys/bus/serial/drivers/rsinput/
ls /dev/ttyHS2
```

serial1-0 must be listed and /dev/ttyHS2 must be gone.
