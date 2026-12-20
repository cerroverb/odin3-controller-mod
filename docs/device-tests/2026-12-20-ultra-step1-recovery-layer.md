Flash step 1 on the Odin 3 Ultra, 2026-12-20: mod/out/odin3-mod-recovery.bin (recovery layer only, sha256 91febbf3b6c6371eb0b7e583cb6215bad7e6879d1ec0bec216416b9763e563c5), test module rsinput mcu-update 6b70a58 (sha256 e56d1ac6...). Log /var/opt/odin3-mcu-update/step1.log on the Ultra.

1. Before: stock application V02.10.001.01, 349 reports in 1000 ms; mcu_status: no status reply (stock firmware).
2. enter_bootloader (stock 0xE9), then flash: 19680 bytes in 77 frames, CRC-16 0x3e82, 0xEE received. The bootloader accepted and started the modified image by itself. Application answers, 355 reports in 1000 ms.
3. mcu_status (the recovery layer's 0xF0): boot_count 1, boot_failures 0, record 1, reset flags pin,por,sw, no fault.
4. enter_bootloader again, now handled by the recovery layer's own 0xE9 in the receive interrupt: bootloader "B02.01.001.01 2023-10-07 10:36:36" answers.
5. flash the same image again: done, application answers, 353 reports in 1000 ms. mcu_status: boot_count 2, boot_failures 0, record 1, reset flags sw. The boot record survived the bootloader, so the boot-failure escalation can work on this device.
6. Normal driver restored (forward_paddles=Y, retry timer active). The Ultra now runs the recovery-layer image.

Open: a play test of all buttons, both sticks and both triggers, and a long session to show that the watchdog never fires in normal use. Back-out to the factory image is the proven round trip (enter_bootloader, flash the stock image).
