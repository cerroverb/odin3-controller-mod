Controller firmware mod for the AYN Odin 3 and Odin 3 Portal. 1000 reports per second instead of 344, with a CRC on every report. No AYN firmware bytes are included, the patcher builds the images from your own stock firmware.

| Odin 3 Ultra | stock | uncapped | capped |
|---|---|---|---|
| reports/s idle | 343-344 | 2734-2752 | 997-998 |
| reports/s, all 8 cores busy | 344 | 2727-2767 | 997-1000 |
| stick value changes at rest in 30 s, deadzones off | 0 | 1 | 0 |
| gap between reports, mean / sd / max (us) | 2909 / 804 / 6768 | 364 / 109 / 3700 | 1002 / 113 / 3485 |

- The uncapped image dropped to 861-1352/s for about 80 s in Monster Hunter Generations Ultimate, the capped key-edge image held 996-1005/s in the same game.
- Idle draw is 1.99 W at 1000/s, 2.17 W uncapped, 1.98 W at 115200.
- No ghost input in 60 s idle checks. The Portal measured the same.

Needs Armada with the rsinput patches 1325 to 1331 (cerroverb/armada-rsinput) and the stock /vendor/firmware/mcuapp_firmware.bin (10.001.01, sha256 fbc935ba775f642a2fde16d452793a0c5bc0fdc8b696127735df2ee3824bfc5f).

To rebuild the decompile and the images from source instead, set TOOLCHAIN to your Arm Compiler 6.18 folder (holding ac6/6.18/bin) and STOCK_FIRMWARE to your stock file, then run build/link.sh and mod/build.sh (docs/BUILD.md).

```
echo "=== build the images from the stock file ==="
python3 -I patcher/apply_patch.py mcuapp_firmware.bin
```

Use odin3-controller-mod-crc-cap-keyfast-adcirq-rxgap.bin, the capped image that reports a button press or release at once. Emulator press latency median about 0.2 ms against 0.6 ms for crc-cap, tap tests on the Ultra clean. It also fixes a rare stuck fast link after a driver reload, 100 of 100 reloads on both devices. The others are crc-cap-keyfast, crc-cap, the uncapped and the no-CRC variants. ~/rsinput.ko below is the armada-rsinput module for your kernel.

```
echo "=== stage the image ==="
sudo install -D -m 0644 patcher/out/odin3-controller-mod-crc-cap-keyfast-adcirq-rxgap.bin /var/opt/odin3-controller-mod/rsinput-mcu-update.bin
echo -n /var/opt/odin3-controller-mod | sudo tee /sys/module/firmware_class/parameters/path
echo "=== flash ==="
sudo rmmod rsinput
sudo insmod ~/rsinput.ko mcu_update=1
echo enter_bootloader | sudo tee /sys/bus/serial/devices/serial1-0/mcu_update
echo flash | sudo tee /sys/bus/serial/devices/serial1-0/mcu_update
echo "=== reload with the fast link and CRC, expect: mcu link at 1000000 baud, reports with CRC ==="
sudo rmmod rsinput
sudo insmod ~/rsinput.ko link_baud=1000000 frame_check=1
sudo systemctl restart armada-input-calibration.service
sudo dmesg | grep "mcu link at" | tail -n 1
```

Flash the stock file the same way to go back. If a flash fails, write power_cycle to mcu_update and flash again.

Tested on one Ultra and one Portal. Use at your own risk.

src/ is the matching decompile of the stock firmware. With Arm Compiler 6.18 and the stock file in place (docs/BUILD.md), build/link.sh rebuilds it byte-identical and mod/build.sh builds the mod images.

docs/ has the firmware analysis, the build notes and every device test.

Thanks to AYNThorOS/thor-gamepad-mcu (BSD-3-Clause) for the recovery, link and key code, Iscle's thor-gamepad.c (GPL-2.0-only) for mcuflash.py, Zephyr's crc16_sw.c (Apache-2.0), and portare-ch/portareos issue 447 for the update protocol notes.

GPL-3.0-or-later for my own code, except mod/src which is MIT (mod/src/LICENSE) so it can be built into AYN's firmware. Ported files keep their licences (SPDX lines, mod/src/recovery/LICENSE-ThorOS, mod/src/link/LICENSE-Zephyr). The GD32E23x library and startup file keep their BSD-3-Clause headers. The decompiled firmware code reproduces AYN's program and is not licensed by me. The stock firmware binary belongs to AYN and is not part of this repository.
