Stock-image round trip on the Odin 3 Ultra, 2026-12-20. Test module rsinput-mcu-update (armada-rsinput mcu-update 94d829b, sha256 a48ff778...), steps from docs/update-interface.md. Kernel log in /var/opt/odin3-mcu-update/round-trip.log on the Ultra.

1. Staged: stock image /var/opt/odin3-mcu-update/rsinput-mcu-update.bin sha256 fbc935ba... (= answer key), module vermagic 7.2.6 equal to the running driver, retry timer stopped, idle inhibited, dmesg logging.
2. Load with mcu_update=1: driver up, MCU version "V02.10.001.01 (2025-12-12)" (equal to the decompiled image).
3. probe: application answers, 350 reports in 1000 ms.
4. enter_bootloader: 0xE9 sent; MCU answered frame a5 d3 5a 3d 01 01 02 00 ea 16 fe (0xEA ready, 0x16 = 22 KB application area). Info page erased by the stock application.
5. probe: bootloader answers GET_VERSION with "B02.01.001.01 2023-10-07 10:36:36".
6. power_cycle (enable GPIO 85 low, 1000 ms, supply vdd_mcu_3v3 stays on because it is shared): no reply during the first requests, then the bootloader answers "B02.01.001.01 2023-10-07 10:36:36". The bootloader stays resident after a reset with the marker erased.
7. probe after the power cycle: bootloader again.
8. flash: stock image 18440 bytes, CRC-16/XMODEM 0x631c, sha256 fbc935ba..., 73 frames all acknowledged, 0xEE (image marked valid). The bootloader started the application by itself (no extra power cycle needed). Application "V02.10.001.01 (2025-12-12)", 349 reports in 1000 ms.
9. probe: application, 354 reports in 1000 ms.
10. Back to the normal setup: test module unloaded, stock module loaded, swap.sh test put the usual test driver back (forward_paddles=Y), retry timer active, no mcu_update attribute, idle inhibitor and log stopped. MCU version after reload "V02.10.001.01 (2025-12-12)".

Result: the recovery path is proven on this device with the vendor's own sequence. Entering the bootloader with the in-app 0xE9 works, the bootloader (B02.01.001.01 2023-10-07) stays resident across a reset with the marker erased (enable-line cut; the shared 3.3 V supply stayed on), accepts the stock image, marks it valid and starts it. A modified image that keeps working long enough to accept 0xE9, or that falls back to the bootloader by itself (watchdog and boot-failure escalation in mod/), is recoverable the same way. An image that hangs before handling 0xE9 and never erases the marker would still not be recoverable by software: the mod's recovery layer must come first and is the next thing to prove, one change at a time.
