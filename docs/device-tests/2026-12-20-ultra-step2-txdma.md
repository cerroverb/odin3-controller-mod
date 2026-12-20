Flash step 2 on the Odin 3 Ultra, 2026-12-20: mod/out/odin3-mod-recovery-txdma.bin (recovery layer + report frames by DMA, sha256 df054b1e81f165d09abf01d8900f5674b82c8864b4cd678b8208c197f419f7f9), test module e56d1ac6. Log /var/opt/odin3-mcu-update/step2.log on the Ultra.

1. Before: step 1 image running, 351 reports in 1000 ms, mcu_status boot_count 2, no faults.
2. enter_bootloader through the recovery layer's 0xE9: bootloader ready (0xEA).
3. flash started 35 ms later: no acknowledgement at 1792 of 19800 bytes (frame 8), timeout; the bootloader stayed resident.
4. power_cycle, flash at once: the bootloader sent 0xEA but gave no answer to the file info; timeout; bootloader still resident.
5. power_cycle, 2 s wait, flash: all 78 frames acknowledged, 0xEE, application started by itself.
   Learned: after entering the bootloader or a power cycle, wait about 2 s before flash. The resident bootloader also sends an unprompted 0xEA every second. Each failed transfer left the bootloader resident and retryable, as designed.
6. Result: 461, 468, 473 reports in 1000 ms (step 1 and stock: about 350). mcu_status boot_count 3, boot_failures 0, no fault. No checksum mismatch in the log. Normal driver restored (forward_paddles=Y, retry timer active).
