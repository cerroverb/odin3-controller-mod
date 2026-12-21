Modified Odin 3 controller MCU firmware, built from the decompiled stock source and described while it was made (2026-12-19 to 2026-12-21). Paths under src/ mean mod/src, ../src is the decompiled stock source. The published images are 4i-q (sha256 2995ca1d...), change 8 with the padded link reply (sha256 87ccd52e...) and the same with the 1 ms floor kept (MOD_CRC_CAP, sha256 48ab5985...), that with change 9 (MOD_KEY_FAST, sha256 836a418c...), that with change 10 (MOD_ADC_IRQ_LOW, sha256 15750978...) and that with change 11 (MOD_RX_GAP, sha256 2fae09cd...). Section Tests refers to test/run_tests.py, build.sh rebuilds the step 7 image e8f99940 it calibrates on (MOD_STEP7_REBUILD, work/step7), the older step 4 and 8 images are not in the repository.

The rule this follows is that no image may ever be flashed unless it stays recoverable even when it hangs. The only way into the stock bootloader is sub-command 0xE9 inside the application (../docs/recovery.md). So the first change makes the image keep that door open by itself, and every later change is built on top of it, never without it.

Build

```
cd mod && ./build.sh
```

Tests (python3-unicorn installed).

```
cd mod && python3 -I test/run_tests.py
```

build.sh compiles mod/src with the same Arm Compiler builds, flags, startup file, scatter file and microlib as ../build/link.sh, once per image, and checks every image with tools/check_image.py.

- out/odin3-mod-recovery.bin, change 1, 19680 bytes, CRC-16/XMODEM 0x3e82
- out/odin3-mod-recovery-txdma.bin, change 1 and change 2, 19800 bytes, CRC-16/XMODEM 0xb023
- out/odin3-mod-recovery-txdma-link.bin, changes 1 to 3, 20488 bytes, CRC-16/XMODEM 0xdcbb
- out/odin3-mod-recovery-txdma-link-fasti2c.bin, changes 1 to 4, 20520 bytes, CRC-16/XMODEM 0x2a03
- out/odin3-mod-recovery-txdma-link-i2cdelay7.bin, out/odin3-mod-recovery-txdma-link-i2cdelay6.bin and out/odin3-mod-recovery-txdma-link-i2cdelay5.bin, changes 1 to 3 and the fallback of change 4 (stock stick read with delay_us(7), (6) or (5)), 20512 bytes each, CRC-16/XMODEM 0x70dc, 0x51a0 and 0x3224
- out/odin3-mod-recovery-txdma-link-fasti2c-i2cdelay5.bin, step 4e, changes 1 to 4 with delay_us(5) and the late sample (below), 20544 bytes, CRC-16/XMODEM 0x9bcc
- out/odin3-mod-recovery-txdma-link-i2cdelay5-adcscan.bin, step 5, the 4d image plus change 5, 20512 bytes, CRC-16/XMODEM 0x09cd
- out/odin3-mod-recovery-txdma-link-i2cdelay5-adcscan-loopidle.bin, step 6, the 4d image plus changes 5 and 6, 20464 bytes, CRC-16/XMODEM 0x45ee
- out/odin3-mod-recovery-txdma-link-i2cdelay5-loopidle.bin, step 4g, the 4d image plus change 6 (stock ADC trigger), 20464 bytes, CRC-16/XMODEM 0x7e07. It differs from image 6 in one byte, the TIMER2 period.
- out/odin3-mod-recovery-txdma-link-i2cdelay5-diag.bin, 4d-diag, the 4d image with the diagnostic counters (MOD_DIAG, section Diagnostic images), 22424 bytes, CRC-16/XMODEM 0x9eee, sha256 dcd2fbc47eb0025bf5827296768aef3108018946572da65c8ff22d7f75aa12da
- out/odin3-mod-recovery-txdma-link-i2cdelay5-loopidle-diag.bin, 4g-diag, the 4g image with the same counters, 22368 bytes, CRC-16/XMODEM 0xe79f, sha256 6503803f1a1b1d5e7db54d5429cdd55ee5c21fa0d5ccf86ecee9fd4c84035e19
- out/odin3-mod-recovery-txdma-link-i2cdelay5-quieti2c.bin, 4i, the 4d image without the debug lines of a missing acknowledge (MOD_QUIET_I2C, section Step 4i), 19992 bytes, CRC-16/XMODEM 0xf726, sha256 123d31bf232b0b0b0f3e0f5f937a130f01e578a30562309a086f48fc2eda6ea9
- out/odin3-mod-recovery-txdma-link-i2cdelay5-quieti2c-diag.bin, 4i-diag, the 4i image with the diagnostic counters, 21752 bytes, CRC-16/XMODEM 0xe30f, sha256 3a9cda0133c88be63a9cf453bc340c5eb75ebbfa3f018cd855bb20e18cd19b37
- out/odin3-mod-recovery-txdma-link-i2cdelay5-quieti2c-linkquiet.bin, 4i-q, the 4i image without reports while a link speed switch waits for the host (MOD_LINK_QUIET, section Change 7), 20016 bytes, CRC-16/XMODEM 0x0334, sha256 2995ca1dfdb258cc9828e03ce9c5a085f7c4eeda0ebfcb0ac673c887ae19818b
- out/odin3-mod-recovery-txdma-link-i2cdelay5-quieti2c-stickasync.bin, change 7, the 4i-q image with the stick read in steps between reports (MOD_STICK_ASYNC, section Change 7) and at most one report per ms, 20504 bytes, CRC-16/XMODEM 0x5d2a, sha256 0d190100c78b96c744b4f67371beebf39678009ab070a8f420f6ceb7e8ea4f31 (the first build e8f99940 sent back to back frames, section Change 7)
- out/odin3-mod-recovery-txdma-link-i2cdelay5-quieti2c-stickasync-diag.bin, change 7 with the diagnostic counters and the two rates, 22440 bytes, CRC-16/XMODEM 0x65c3, sha256 a0e95fa01857e305c5a1bea76f3c8a8f08e8fbb41500b4e3be8e6e4ac53567f5
- out/odin3-mod-recovery-txdma-link-i2cdelay5-quieti2c-stickasync-crc.bin, change 7 with change 8 (report CRC on request, MOD_FRAME_CRC, section Change 8), 20704 bytes, sha256 fcd85fdba2da6b7bc81e94a34cabe0aaa7fa86ed4e632fd6d946a48f97b6badc
- out/odin3-mod-recovery-txdma-link-i2cdelay5-quieti2c-stickasync-crc-cap.bin, change 8 with the 1 ms floor of change 7 kept while the CRC is on (MOD_CRC_CAP, section Change 8), 20696 bytes, CRC-16/XMODEM 0x1b0a, sha256 48ab59851b644525de161514b476ccb2fef1eca62c7c75974c6ae1c602514747
- out/odin3-mod-recovery-txdma-link-i2cdelay5-quieti2c-stickasync-crc-cap-keyfast.bin, the crc-cap image with change 9 (keys in SysTick, key edges sent at once, MOD_KEY_FAST, section Change 9), 20936 bytes, CRC-16/XMODEM 0x7b19, sha256 836a418c61475d50fb2f89892700e3378c9ea22e4b9509ae7209cd91be0627ab
- out/odin3-mod-recovery-txdma-link-i2cdelay5-quieti2c-stickasync-crc-cap-keyfast-adcirq.bin, the keyfast image with change 10 (ADC interrupt below USART1, MOD_ADC_IRQ_LOW, section Change 10), 20936 bytes, CRC-16/XMODEM 0x3a91, sha256 15750978991091afe26a68548a8a29f8085bcf37356b6fedddc9f6cfd6f7e3dc
- out/odin3-mod-recovery-txdma-link-i2cdelay5-quieti2c-stickasync-crc-cap-keyfast-adcirq-rxgap.bin, the adcirq image with change 11 (receive gap, MOD_RX_GAP, section Change 11), 20976 bytes, CRC-16/XMODEM 0x54db, sha256 2fae09cdac74620102df273a544d881db58536ce33783eaa8050c01e466c57d4
- out/SHA256SUMS
- work/baseline/odin.bin, all switches off, 18440 bytes. build.sh fails unless it is byte-identical to the factory image mcuapp_firmware.bin (sha256 fbc935ba775f642a2fde16d452793a0c5bc0fdc8b696127735df2ee3824bfc5f), which shows that mod/src without switches is still the stock firmware. It was identical on 2026-12-19 after the rebase. The factory file stays the rollback image.
- stock-to-mod.diff, every change to the copied stock files (the new files src/recovery, src/link, src/diag, src/i2c_kth/iic_fast.c, src/i2c_kth/stick_async.c/.h and src/main/key_fast.c/.h are not in it).

The switches are in src/include/mod_config.h (MOD_RECOVERY, MOD_TX_DMA, MOD_TX_LEAD_BYTES, MOD_LINK_SPEED, MOD_FAST_I2C, MOD_I2C_DELAY, MOD_I2C_SAMPLE_LATE, MOD_ADC_TRIGGER_SCAN, MOD_LOOP_IDLE, MOD_DIAG, MOD_QUIET_I2C, MOD_LINK_QUIET, MOD_STICK_ASYNC, MOD_FRAME_CRC, MOD_CRC_CAP, MOD_KEY_FAST, MOD_ADC_IRQ_LOW, MOD_RX_GAP). MOD_ADC_IRQ_LOW without MOD_LINK_SPEED and MOD_RX_GAP without MOD_RECOVERY are compile errors. MOD_KEY_FAST without MOD_STICK_ASYNC and MOD_FRAME_CRC is a compile error. MOD_CRC_CAP without MOD_FRAME_CRC and MOD_STICK_ASYNC is a compile error. MOD_LINK_QUIET without MOD_LINK_SPEED is a compile error. MOD_STICK_ASYNC without MOD_I2C_DELAY, MOD_QUIET_I2C and MOD_LINK_SPEED or with MOD_FAST_I2C or MOD_LOOP_IDLE is a compile error. MOD_DIAG without MOD_TX_DMA or with MOD_FAST_I2C, MOD_TX_DMA, MOD_FAST_I2C, MOD_I2C_DELAY, MOD_QUIET_I2C or MOD_ADC_TRIGGER_SCAN without MOD_RECOVERY, MOD_LINK_SPEED without MOD_TX_DMA, MOD_I2C_SAMPLE_LATE without MOD_FAST_I2C and MOD_LOOP_IDLE without MOD_LINK_SPEED are compile errors. The images of steps 1 to 6 are byte-identical to the ones built before step 4g (same sha256 in out/SHA256SUMS, the 4d image 040ccbcf is the one running on the Ultra).

check_image.py fails the build unless the image fits the 22 KB application area (the stock GET_APP_SIZE reply 06 16, so it ends below 0x08008000), the initial SP is the stock 0x20001120, the reset vector and every handler are odd and inside the image, the vector table has the stock layout (51 entries, zero where stock is zero), and the linked RAM ends at or below the initial SP. build.sh shrinks the stack by what the changes add to RAM (2024, 1984 and 1960 bytes instead of 2048) so the initial SP stays the stock value, whatever the bootloader checks. armlink's static call graph gives 144 bytes plus printf internals as the deepest path.

Change 1, recovery layer (MOD_RECOVERY, src/recovery)

Ported from AYNThorOS/thor-gamepad-mcu, https://github.com/AYNThorOS/thor-gamepad-mcu at commit 8b3df3f (BSD-3-Clause, Copyright (c) 2026 The ThorOS Project, license in src/recovery/LICENSE-ThorOS, notice kept in each ported file), docs/DESIGN.md section 7, src/system.c, src/main.c and src/proto.c. Same chip family, same bootloader and info page layout.

- Boot path. The startup Reset_Handler calls recovery_reset_entry before SystemInit and __main. It reads and clears the reset flags, updates the boot record, hands over to the bootloader when the record says so, and starts the watchdog. Then the stock path runs unchanged (SystemInit, __main, main, which brings up USART1 and enables interrupts before joystick_init, sensors, ADC and the loop). recovery_reset_entry uses only registers and the boot record, because __main initialises RAM after it.
- 0xE9 in the receive interrupt. USART1_IRQHandler hands every byte to recovery_rx_byte before the stock parser. A separate decoder (src/recovery/legacy_rx.c, from legacy_decode in ThorOS src/proto.c, length limit of the stock parser) acts on a valid frame A5 D3 5A 3D, seq, cmd 0x01, length, data[0] 0xE9, XOR right in the interrupt. enter_bootloader (from ThorOS) erases the info page 0x08002400 with a blank check and up to 3 tries, locks the flash controller and resets with the stock nvic_system_reset. It does not depend on the main loop or on the stock parser.
- Watchdog. FWDGT, IRC40K / 32, reload 1250, so 1 s nominal and 0.67 to 1.33 s over the IRC40K tolerance (ThorOS uses 250 ms, this is longer because the stock init runs before the loop, about 100 to 200 ms by estimate). It is fed once per main loop pass and only when the 1 ms time base (mcu_time_ms) moved, and inside delay_ms under the same condition, because the host's frame_rate makes delay_ms as long as it asks.
- Faults. HardFault_Handler (ThorOS form) records PC and LR in the boot record and resets. Every unexpected interrupt goes there too (the startup Default_Handler branches to it). NMI, SVC and PendSV keep the stock empty handlers.
- Boot record and escalation (src/recovery/boot_record.c, from ThorOS boot_check). A sealed 36-byte record at 0x20001200, above everything the image links (it ends at 0x20001120) and above the 4 KB that the stock bootloader zero-fills on the Thor. The stock initial SP 0x20001120 already shows the part has more than 4 KB of SRAM, and the device signature (0x1FFFF7E0) is checked at run time, without the SRAM there is no record and no escalation. A failed boot is a recorded fault, a watchdog reset flag, or a reset before the previous boot heard a valid host frame. On the 6th failed boot in a row the info page is erased before anything else runs. Power-on and 10 s of running clear the count.
- Receive timeout. When bytes arrived but no valid frame within 30 s of the time base start, the image assumes its receive path is broken and enters the bootloader. A quiet line never triggers it.
- Status reply 0xF0. A frame with cmd 0x01, data F0 is answered from the main loop with type 1, data F0 followed by u16 boot_count, u8 boot_failures, u8 record present, u32 reset flags of this boot, u32 fault PC, u32 fault LR, little endian (26-byte frame). The stock firmware ignores 0xF0, so it also tells stock and mod apart. This is new, for the device tests below.
- Not ported. ThorOS safe mode, its clock setup with fallback (the stock SystemInit stays), image CRC, the TGP protocol and its link code.
- One stock behaviour is kept on purpose. The stock SystemInit calls nvic_vector_table_set, which writes 0x08000000 to the address held in VTOR (../src/main/NOTES.md, a double dereference reproduced from the image). recovery_reset_entry does not set VTOR, so that store goes where it goes in the stock image. Faults before main therefore still use the bootloader's table, and the watchdog covers them.

Change 2, report path speed-up (MOD_TX_DMA, needs MOD_RECOVERY)

- write_frame hands a finished frame to DMA channel 3, which the stock DMA_Config already sets up for USART1 transmit (memory to USART1_TDATA, 8 bit, DENT on) and leaves disabled. uart1_send_frame_dma waits for the previous transfer, copies the frame into usart1_dma_tx_buffer (72 bytes, the longest stock frame is 65) and restarts the channel in the order of tx_kick in ThorOS src/link.c. No DMA interrupt is used. uart1_send_byte (sendUartTest) waits for the DMA first, so bytes never interleave.
- joystick_process waits until MOD_TX_LEAD_BYTES (8, about 0.7 ms) of the previous frame are left before it reads the sticks, so the I2C read overlaps the end of the previous frame, and it reads the keys last, right before the send, instead of first. Keys are fresher than in stock, sticks about as fresh.
- The wire format is unchanged (same frames, 23 or 35 bytes for reports, same sequence and XOR), and so are the baud rate (115200) and the ADC trigger.
- Expected effect (inference, from ../docs/input-path.md) the loop becomes line bound, about 2.0 ms per 23-byte report, about 500 reports per second instead of 344.
- The 90.9 kHz ADC trigger is not changed here (change 5 changes it). The earlier statement here that the 128-sample block average gives a new trigger value every 1.4 ms assumed one scan per trigger. One scan takes about 53 us (below, change 5), so the block mean changes about every 7 ms, as ../docs/firmware-overview.md says.

Change 3, link speed (MOD_LINK_SPEED, needs MOD_TX_DMA, src/link)

Ported from AYNThorOS/thor-gamepad-mcu at commit 8b3df3f (BSD-3-Clause), namely baud_poll() and FAST_LINK_MAX_ERRORS in src/cmd.c, link_set_baud() and the line error count of USART1_IRQHandler in src/link.c, the SET_BAUD sequence of docs/PROTOCOL.md. The host side is patch 1326 of cerroverb/armada-rsinput (below).

- The image starts at 115200 exactly as stock (uart1_config unchanged, BAUD 625), so the stock driver, the stock updater and 0xE9 work as before.
- Request. A frame with cmd 0x01, data F1 followed by the rate as u32 little endian. 0xF1 is unused in the stock dispatcher (processData logs it as unknown, as it does 0xF0), so a stock image never answers it. The recovery decoder takes it in the USART1 interrupt (legacy_rx keeps data[1] to data[4] in this image), link_speed_poll in the main loop answers.
- Reply, at the old rate. cmd 0x01, data F1, status (0 OK, 1 refused), the rate (u32 LE), a 15-byte frame. Rates outside the table are refused and change nothing.
- Switch. Before the reply the main loop waits until the DMA channel is done, the data register is empty and two time base steps have passed (the line is idle), clears TC, sends the reply, waits for TC (the reply has left, at most 5 ms, otherwise no switch), then usart_disable, usart_baudrate_set and usart_enable, the GD32 library calls of the stock uart1_config. Reports wait meanwhile, about 1 to 2 ms once.
- No log inside an interrupt (fix of 2026-12-20). The stock McuProtocolMain runs in USART1_IRQHandler and logs set_parameter and unknown sub-commands through printf on the debug UART, about 4 ms per line, while USART1 keeps only the newest unread byte (usart_overrun_disable). On the Ultra the driver's set_parameter and the 0xF1 request came back to back, so 13 of the 14 request bytes were overwritten and the request was never seen (../docs/device-tests/2026-12-20-ultra-step3-link.md). Images 3 and 4 skip LOGE in an interrupt (protocol.h) and fputc drops characters written there. Logs from the main loop stay.
- Commit. Any valid frame at the new rate within 200 ms keeps it. Otherwise the MCU goes back to 115200 by itself at 201 ms. A request for 115200 switches back at once and needs no commit.
- Fallback on line errors. At any rate other than 115200, 4 line errors (framing, noise, parity, overrun flags read in USART1_IRQHandler before the byte and cleared through INTC) with no valid frame in between bring the MCU back to 115200. A host that talks at 115200 again (a reloaded stock driver) produces exactly that.
- Rates and BAUD values at 72 MHz (usart_baudrate_set rounds 72 MHz / rate, 16x oversampling, 4-bit fraction).

| rate | BAUD | actual rate | error | 23-byte report on the line |
|---|---|---|---|---|
| 115200 | 625 | 115200 | 0 | 1997 us |
| 230400 | 313 | 230032 | -0.16 % | 1000 us |
| 460800 | 156 | 461538 | +0.16 % | 498 us |
| 921600 | 78 | 923077 | +0.16 % | 249 us |
| 1000000 | 72 | 1000000 | 0 | 230 us |

  230400 cannot give 1000 reports per second (the frame alone takes 1 ms). 1000000 is exact on the MCU and is the rate ThorOS runs on the Thor (same MCU family, same SoC UART family).
- 0xE9 stays in the USART1 interrupt and does not depend on the rate, so it works at every rate, during the 200 ms commit window and after a fallback. The bootloader then runs at its own 115200, the driver follows (patch 1326 asks for 115200 before every mcu_update step).

Driver side, patch 1326-input-rsinput-optional-faster-link-to-the-mcu.patch on branch mcu-update of cerroverb/armada-rsinput, on top of 1325 (sequence and timeouts from tg_switch_baud_locked in thor-gamepad.c, AYNThorOS/android_kernel_ayn_common-modules 8bb8fe8, GPL-2.0-only).

- Module parameter link_baud, default 0 (stays at 115200, no new code path in use). Accepted values 230400, 460800, 921600, 1000000, anything else logs a warning and stays at 115200.
- After set_parameter at every power on (probe, resume) the driver sends the request, takes the reply within 100 ms, switches the host UART (serdev, refuses a host rate more than 1 % off), waits 5 ms and confirms with GET_VERSION at the new rate (3 tries of 40 ms). Kernel log "mcu link at 1000000 baud".
- No reply or no confirmation. One more request 500 ms later (added 2026-12-20, below). After a refusal or a second failure, host back to 115200, 300 ms wait (the MCU falls back after 200 ms), and no new request until the module is reloaded.
- Why the second request. Image 6 once did not answer the first request after a flash (docs/device-tests/2026-12-20-ultra-steps5-6.md). The driver sends GET_VERSION 100 ms after the enable line, set_parameter 100 ms later and the link request right behind it, then waits 100 ms. The MCU receives the request in its USART1 interrupt at any time and keeps it, but answers only from the main loop, and before the main loop the stock start-up runs: about 25 ms ADC start, 10 ms and a 25 ms flag for the sensors, then joystick_calibration and KTH577XInit (5 register reads of both sensors at about 21 ms of waits each, a register write per sensor with 15 ms of waits, about 500 characters of calibration log at 115200 on USART0, about 43 ms). That is about 260 ms from reset, plus the time the bootloader takes before it starts the application (not known). So the reply can come after the 100 ms window (inference from the code, the start-up was not timed on the device). The MCU then switches, sees no frame at the new rate, and is back at 115200 200 ms later, where the second request finds it in its main loop. Nothing changes on the MCU side. In the main loop the longest section is the 1 s debug line (2.7 ms), well inside the window, and the request is answered in the next pass.
- While the link runs faster, 500 ms without a valid frame (an MCU reset or its own fallback) bring the host back to 115200 and send GET_VERSION and set_parameter again. The next power on asks again.
- Reloads (2026-12-20). rmmod and insmod do not reset the MCU. On the Ultra a load after a session at 1000000 got no answer to its 115200 GET_VERSION (kernel log at 7327 s and 11591 s of 2026-12-20, the link came up on the first request), so the enable line does not stop the MCU and a load can find it still at 1000000. In the Line model (test/run_tests.py, uart_chars: what USART1 at BAUD 72 receives from 115200 bytes) GET_VERSION alone gives USART1 12 framing errors, the MCU is back at 115200 0.5 ms into it, leaves it unanswered as on the device and answers the request behind set_parameter 4 to 7 ms later with no host byte lost, load after load (change 7 and change 8, CRC flag on, off, on). The model does not reproduce the 2 of 8 loads of the battery test (../docs/device-tests/2026-12-20-ultra-battery-ab.md) where neither request was answered, so their cause is not established. Not modelled are the host UART, the TIMER2, ADC and DMA interrupts and the USART disable at the fallback while a DMA transfer runs. After a flash a reply once came about 200 ms after the second request (Unhandled CMD_COMMOD sub-command 0xf1 101 ms after its timeout, 35431.93 s).
- Cut reply tail (2026-12-20, test module link_diag, docs/device-tests/logs/link-diag). In every unanswered request the host held 13 to 15 of the 16 reply bytes, and every delivered count was a multiple of 4. The firmware already waits for TC after the reply's DMA before the switch, so the tail was on the wire and stayed in an unfinished 4-byte receive transfer of the host (qcom,rx-dma-len = 4); with MOD_LINK_QUIET nothing follows at 115200 to finish it. Fix: 3 zero bytes after the reply before TC and the switch (REPLY_PAD_BYTES in src/link/link_speed.c), which the driver's parser skips. Every link image changes (CRC image 87ccd52e..., link 950529f8..., 4i-q ebe2515e...). The test keeps fcd85fdb in work/step8-fcd85fdb and shows it stops at 16 bytes.
- Later requests, patch 1330-input-rsinput-ask-for-the-faster-link-again-later.patch of cerroverb/armada-rsinput on top of 1329. After the two requests of a power on fail without a refusal the driver asks once more after 1, 2, 4, 8 and 16 s, then keeps 115200 until the module is reloaded ("link stays at 115200 baud until the module is reloaded"). A refusal still ends the tries, an update step cancels a pending request. The firmware takes a request at any time, so nothing changes on the MCU side. The stock firmware never answers: with link_baud set it costs five more requests per load, each holding the input reports for the 100 ms reply window. Without link_baud nothing changes. Step 14 records per load whether GET_VERSION was answered (the MCU was at 115200), late replies, the bytes of the link step (dyndbg) and boot_count before and after, to separate the remaining causes.
- Every mcu_update step first asks for 115200 (or, without an answer, sets the host to 115200 and lets the MCU follow on line errors), so updates and the back-out run on the link the round trip was proven on.
- Built in fedora:44 with build-module.sh for Armada main f5af3abd (PR patches 1319 to 1324, 1325, 1326), sha256 7384e0f7193b2bf8bf5743bc48f727e95c4f0a88fc38174e73206340f4e528fc (before the second request, replaced by the 1327 build below), vermagic 7.2.6 SMP preempt mod_unload aarch64, no W=1 warning in rsinput.c. This build has the flash fix of 2026-12-20 in 1325 (one GET_VERSION at a time, 2 s after a power cycle or 0xE9 and 300 ms of quiet line before the file info, resync after a checksum mismatch, ../docs/update-interface.md). The branch workflow builds the same for Armada's newest main. Not loaded on any device.

Driver side, patch 1327-input-rsinput-report-rate-attribute-with-the-test-path.patch on branch mcu-update of cerroverb/armada-rsinput, on top of 1326. With mcu_update=1 the driver adds a read-only attribute report_rate next to mcu_update. A read counts the report frames with a valid checksum that reach the input device over the next second (the read waits 1 s) and returns reports per second. The receive path gains one counter increment. Built in fedora:44 for Armada main f5af3abd (patches 1319 to 1327, 1326 with the second link request), armada-rsinput/work/mcu/out/rsinput.ko, sha256 ac73c0ab86fdb8cf32d76e3a6acc262a8871b31bcf6ab4b329c4c3adc12d9cca, vermagic 7.2.6 SMP preempt mod_unload aarch64, no W=1 warning in rsinput.c. Not loaded on any device. Steps 5 to 7 ran with the previous build e86a06cd (without the second request). Step 8 (4g) uses this one.

Diagnostic images (MOD_DIAG, src/diag)

4d-diag and 4g-diag are 4d and 4g with counters and nothing else. Every stock path runs as in 4d and 4g (same I2C transactions and data in every acknowledge case of the emulator, section Tests). The counters cost a few instructions per acknowledge wait, per debug character and per report (two SysTick reads around the stick read and each transmit wait), and the images are 1.9 KB larger (stack 1528 bytes instead of 1960, ends 0x08007f98 and 0x08007f60 of 0x08008000). The 0xF0 status reply keeps its 16 bytes first and appends 164 bytes, counted since the previous status request (the first window starts at boot), little endian:

- window ms, stick reads, failed stick reads (KTH577XReadMeasureData returned 1), read time min and max (u32) and sum (u64) in core cycles (72 MHz, SysTick tick count and current value), transmit waits (both uart1_tx_wait calls of joystick_process) and their cycles (u64), printf calls, debug characters sent on USART0 (115200, about 87 us each), debug characters dropped inside an interrupt
- per sensor (left, right) and per acknowledge stage (address, command 0xB0, read address, single bus): waits, polls (how often SDA was still high after the first wait, the stock retry loop of up to 250 polls), fails (u16) and most polls in one wait (u16). Single bus covers every iic_wait_ack outside the per-report read, which includes the paths behind the "iic error" and "wait ack fail" lines.
- per sensor, reads that returned the same four bytes as the read before (stale data, a stick at rest without noise counts too) and reads that returned FF FF FF FF

Driver side, patch 1328-input-rsinput-decode-the-diagnostic-counters-in-mcu-status.patch on branch mcu-update of cerroverb/armada-rsinput, on top of 1327. The mcu_status word decodes the counters when the reply carries them, times in us (read_us min/avg/max, tx_wait_us avg), acknowledge waits as waits/polls/fails/most polls per sensor and stage. Built in fedora:44 for Armada main f5af3abd (patches 1319 to 1328), armada-rsinput/work/mcu/out/rsinput.ko, sha256 ba612028ddd04c855f635f0c962529eb557eb5c08b470a23dca99ca0e95ccc0b, vermagic 7.2.6 SMP preempt mod_unload aarch64, no W=1 warning in rsinput.c. Not loaded on any device.

Step 4i, no debug lines on a missing acknowledge (MOD_QUIET_I2C, needs MOD_RECOVERY)

- 4d-diag on the Ultra (../docs/device-tests/2026-12-20-ultra-4d-diag.md) counted 9.4 to 9.8 % failed stick reads, all at the address stage (KTH577XSendCommandIIC, 251 polls, the sensor does not acknowledge its address yet). Each failure prints "KTH577XSendCommandIIC 32" and CR LF, 26 characters polled on USART0 at 115200 (86.8 us each), 2.26 ms per failure, 212 to 221 us per report on average.
- 4i is 4d with the 19 acknowledge failure printf calls of src/i2c_kth/kth577x.c ("iic error", "wait ack fail", "KTH577XSendCommandIIC") compiled out through IIC_FAIL_PRINTF (i2c_kth.h). Same bus timing, waits, polls, return values and transactions, same 150 us idle wait, same 1 s debug line, same ADC trigger. Calibration and register messages stay. The image is 520 bytes smaller, so the functions after kth577x.c move (no cache on this Cortex-M0, flash wait states only, inference).
- Prediction at 1000000 (inference). 4d per report 1042 to 1082 us (924 to 960/s) minus 212 to 221 us gives 1160 to 1210/s, about 1190/s. The 214 us per report that 4d had outside the model (section Report rate) is this print time, and the model gives 1187/s for 4d without it. Lower if faster reads find the sensor busy more often (4g removed 150 us per report and got more address failures), then each failure still costs its 251 polls but no print.
- 4i-diag adds the counters. Expected printf about 2 calls and 31 characters per second (the 1 s debug line only), read fails still about 10 %, report_rate about 220 us per report below 4i as 4d-diag was below 4d (roughly 900 to 1000/s).

Change 7, stick read in steps between reports (MOD_STICK_ASYNC, on top of 4i, src/i2c_kth/stick_async.c)

- What limits 4i. Every report waits for one whole stick read. The 4d-diag counts (../docs/device-tests/2026-12-20-ultra-4d-diag.md) give the poll totals of exactly the failed waits, 44 x 251 = 11044 on the left and 39 x 251 = 9789 on the right, so a sensor that acknowledges its address does so at the first look, and one that does not never does within the 251 polls. A good read is therefore about 22000 instructions of bit-banged I2C (pin calls through the bus objects and delay_us loops), not a wait for the sensor. About 10 % of the reads find a sensor that leaves out its address acknowledge (busy, inference, no KTH577X datasheet), poll 251 times and fail. With the 150 us transmit wait and the report this gives the 961 to 965 reports/s of 4i.
- What change 7 does. joystick_process runs one step of the stick read per main loop pass and sends a report whenever the line is free (and frame_rate ms have passed since the last one at a report period above 0). Keys (read_key) and triggers (get_adc_value) are read for every report right before it is sent. The axes in the report are those of the last complete read: the data bytes go to staging buffers, and only the last step of a complete read copies them to axis_data_left/right and runs get_left_stick and get_right_stick, so a report never carries half-updated stick bytes. A failed read changes no axis, as in 4i. The report frame is unchanged (23 bytes, type 2, 14-byte payload), so the driver needs no change.
- The same calls on the wire as 4i, in the same order: START, 0x50, acknowledge wait, 0xB0, acknowledge wait, repeated START, 0x51, acknowledge wait, delay_us(20), four data bytes with ACK, ACK, ACK, NACK, STOP, all with delay_us(5) (the stock iic.c functions), and on a missing acknowledge iic_stop on that bus and iic_stop_dual, with the bus delays set to 5 for the read and back to 8 after it. Steps end only where SCL is low after an acknowledge (after the 0x50 and 0xB0 acknowledges and after each of the first three data bytes). The read address, delay_us(20) and the first data byte stay in one step, so the time before the first data clock is that of 4i. The next read starts no earlier than 185 us after the STOP of the previous one, the shortest STOP to START time of 4i in the model below (the report and the 150 us transmit wait).
- What differs on the wire. At the five step ends SCL stays low longer, by one main loop pass (the report pass is about 760 instructions, about 30 us at the fitted speed). The acknowledge wait of iic_wait_ack_dual (SCL high, SDA released) looks at SDA once per pass instead of every 3.4 us, and gives up when its time is over, 845 us from the first look (the 251 polls of 4i at the fitted speed), then stops as 4i does. A sensor that acknowledged late within that time would be seen up to one pass later (4d-diag never saw a late acknowledge).
- The calibration paths of joystick_process and data_acquire first run an open read to its end and then keep the stock order (data_acquire runs one whole read with the steps). With debounce 0 no stick read runs, as in stock. In the 10 ms timed report mode (frame_rate -1, main calls joystick_process only every 10 ms) each call runs a whole read before the report, as before.
- Diagnostic image. The counters of 4i-diag (section Diagnostic images), the read time now from the first step to the last (reports in between included), the polls per acknowledge wait counted per pass, and every report makes one transmit wait. Patch 1328 (ba612028) already prints window_ms, reads, read_fails and tx_waits in its mcu_status line, so complete stick reads per second are (reads - read_fails) x 1000 / window_ms and reports per second tx_waits x 1000 / window_ms. The reply appends both rates as u32 (bytes 164 to 171 of the counters, 172 instead of 164), which patch 1328 does not decode. Status payload 189 bytes, within the driver's 192-byte reply buffer.
- Prediction at 1000000, report period 0 (inference). The Line model of test/run_tests.py (main loop, DMA and USART1 in real time) with both sensors leaving out about 5 % of their address acknowledges each is fitted to the 4i device rate: 4i gives 963 reports/s at 2.85 cycles per instruction (867 complete stick reads/s). At that speed change 7 gives 2775 reports/s and 783 complete stick reads/s. Range 2400 to 3000 reports/s and 700 to 850 stick reads/s. The diag image about 10 to 20 % lower (4d-diag ran 15 % below 4d). The line allows 4348 frames/s (230 us per 23-byte frame), each report pass adds about 30 us, and a step that is running when the line frees delays the report by up to one step (about 150 us).
- What limits the stick data rate. The CPU time of the bit-banged read itself (about 22000 instructions per read at delay_us(5)), the 185 us gap kept from 4i, the reads that fail on a missing acknowledge (about 10 %, each 845 us of waiting and no data) and the report passes that now run inside each read (about three). The sensors do not hold a good read back. Stick values therefore change about every 1.3 ms, about 10 % less often than in 4i (model 783 against 867 per second), while keys and triggers reach the host about three times as often. A faster stick rate needs a faster bus read (change 4 or 4e, not on the device yet) or a shorter gap, and both change what the sensors see.
- Quiet link switch (MOD_LINK_QUIET, in 4i-q and both change 7 images), ported from cerroverb/thor-mcu-1000hz commit 2c26d3d (link_speed_switching in src/link/link_speed.c, the check in joystick_process). joystick_process sends no report while a switch waits for the host's first frame at the new rate (link_state LINK_COMMIT, at most the 200 ms commit window). On the Thor the 0xF1 reply reached the driver about 340 ms late when reports followed it back to back at 115200 (the Qualcomm GENI UART hands received bytes over only after an idle gap or a full buffer), past the commit window, so the MCU fell back to 115200; with the fix 3 of 3 link requests were answered there (docs/device-tests/2026-12-20-thor-flash-steps.md of that repository). On the Odin 3 the first load of image 6 stayed at 115200 (../docs/device-tests/2026-12-20-ultra-steps5-6.md), possibly the same cause (inference), and patch 1326 since retries the request after 500 ms. Test: in every link image no report between the reply and the host's frame (4i-q, change 7) or reports as before (all older images), reports again after the host's frame and after the fallback.
- Ghost keys of the first change 7 image (e8f99940, 2026-12-20). With nobody touching the Ultra the driver pressed and released D-pad up, down and left, TL, both thumb buttons, MODE and A (../docs/device-tests/2026-12-20-ultra-step7.md). The keys were not read wrong. read_key reads the pins right before every send, no interrupt touches a GPIO register, and the emulated frames carry no key. The cause is on the line. At 3470 reports/s a 23-byte frame (230 us) follows the previous one after about 60 us. The host UART (qcom_geni_serial.c of the Armada kernel 7.2.6, SE DMA mode) ends a receive transfer after 16 idle character times or when its programmed length is full. Correction of 2026-12-20: the Odin 3 device tree carries qcom,rx-dma-len = 4 on serial@89c000 (Armada patch 1303, read on the Ultra and the Portal, ../docs/device-tests/2026-12-20-ultra-step8-crc.md), so the receiver completes a transfer every 4 bytes, not every 2048. The 2048-byte description below and in the model is wrong for the device, and how the bytes were lost there is not established (inference: one of the about 17000 transfer restarts per second). So the driver got the reports in bursts of 89 frames about 38 times per second, and each re-arm of the transfer happened while bytes kept arriving, which loses bytes when the host interrupt comes later than its receive FIFO lasts (inference, FIFO depth and interrupt delay not measured, report_rate dipped to 2090 to 2450 in some seconds). When the three bytes after the length field are lost (keys low, keys high, left trigger low), the driver reads the next 23 bytes as a frame whose XOR checksum still matches whenever the lost bytes XOR to A5 ^ D3 ^ 5A = 2C, independent of the sequence number, which at rest holds when the left trigger reads 0x072C. That frame's key bytes are the left trigger high byte 0x07 (D-pad up, down, left) and the right trigger low byte 0xF1 (TL, THUMBL, THUMBR, MODE, BACK, and with qam_chord the driver turns BACK into the Quick Access chord MODE + A, inference as no BACK event was seen), exactly the set seen on the Ultra (step 2 log at rest 0x0729 and 0x06F5, debounced). 4i-q leaves about 800 us idle after every frame, so each frame ends its own transfer and the re-arm happens on a quiet line.
- Fix (0d190100, diag a0e95fa0). At report period 0 change 7 sends at most one report per ms (REPORT_PERIOD_MIN_MS in src/main/joystick_process.c), the line load of 4i-q (963/s, 0 key events in 60 s idle). The stick read steps are unchanged (same transactions as 4i in the tests). Model at the 4i speed 1000 reports/s and 808 complete stick reads/s (first build 2775 and 783), at the driver one host transfer per frame and no byte lost for interrupt delays up to 1 ms. The first build at its device rate gives the Ultra's ghost key word f107 in the same model. A faster rate needs the driver to refuse spliced frames (change 8 and armada-rsinput patch 1329). The Odin 3 already runs qcom,rx-dma-len = 4.
- Tests (section Tests): the same transactions and data as 4i in every acknowledge case of I2C_CASES, the first reads of a 120 ms stream (with missing acknowledges) identical to those of 4i on both buses, STOP to START never shorter than in 4i, the longest (failed) read as long as in 4i, every report carrying the four axes of one complete read in read order, and every report carrying PB2 (dpad left, toggled every 97 us) as read less than 40 us before its send; for the diag image the counts against the stream and the two rates.

Change 8, report CRC on request (MOD_FRAME_CRC, needs MOD_LINK_SPEED, src/link)

- The link speed request (0xF1, rate) may carry a sixth byte, flags. Bit 0 asks for a report CRC. The reply then carries the flags taken after the rate (0 for 115200 or a refused rate). Older images ignore the byte, the stock firmware never answers 0xF1.
- While the link runs at the rate asked for with bit 0, write_frame puts a CRC-16/XMODEM of seq to the last data byte after the data of every report (length 16, frame 25 bytes) before the XOR byte. Any other frame, 115200, and every fallback keep the stock format.
- With the CRC on, change 7 drops its 1 ms floor at report period 0 (back to back reports as e8f99940), because the host rejects spliced reports. Without it the floor stays, so the image is safe with any driver.
- MOD_CRC_CAP (image crc-cap, 48ab5985) keeps the 1 ms floor with the CRC on. Model at 2.10 cycles per instruction: 1000 reports/s at most one per ms (uncapped about 3270), CRC valid on every report, 60 s idle with frame_check 0 key and 0 axis changes and 0 frames rejected, padded link reply.
- CRC code: crc16_itu_t of zephyrproject-rtos/zephyr subsys/crc/crc16_sw.c (commit 0c5af6f, Apache-2.0, src/link/LICENSE-Zephyr). Host side: crc_itu_t(0, ...), already used by patch 1325, checked by armada-rsinput patch 1329 (frame_check).
- Model (test/run_tests.py, step 7 speed 2.10 cycles per instruction): 3291 reports/s on the line, 0 key and 0 axis changes in 60 s idle through the host UART model with frame_check (781 frames rejected), against key word f107 for e8f99940 with the XOR check. Every loss of 1 to 24 bytes inside a report, with and without an overrun 0 byte, for every sequence number: the XOR check (also with the exact length check) accepts 1207 spliced reports, 556 with keys; with the CRC none.
- The Odin 3 device tree carries qcom,rx-dma-len = 4 (Armada patch 1303), so reports reach the driver without bursts. On the Ultra (../docs/device-tests/2026-12-20-ultra-step8-crc.md) 2724 to 2750 accepted reports/s, about 17000 UART interrupts/s, 0 events in 60 s idle.

Change 9, keys sampled in SysTick, key edges sent at once (MOD_KEY_FAST, needs MOD_STICK_ASYNC and MOD_FRAME_CRC, src/main/key_fast.c)

- Ported from AYNThorOS/thor-gamepad-mcu commit 8b3df3f (BSD-3-Clause, src/recovery/LICENSE-ThorOS): docs/DESIGN.md keys row, tick_hook and read_raw of src/keys.c, debounce_update of src/stickmath.c, the urgent edge report of input_poll in src/input.c. cerroverb/thor-mcu-1000hz has no key change yet (main 5f5a36d), so nothing was taken from it.
- Pins. read_key reads PA7 to PA15 and PB1 to PB5, PB7, PB8 (GPIO input with pull-up, active low). The stick buses use PA0, PA1, PA4, PA5, the ADC PA6 and PB0, USART1 PA2 and PA3, USART0 PB6. PB7 (BACK) is also set up as USART0 RX by uart0_gpio_config before joystick_init makes it a key input, as in stock. The SysTick read is two reads of GPIOA_ISTAT and GPIOB_ISTAT, read-only registers. It writes no GPIO register, so it cannot disturb the bit-banged stick buses (which write through BOP, BC and CTL from the main loop) or the ADC, and the stick read already reads GPIOA_ISTAT for SDA.
- Sampling. SysTick runs at 10 kHz (stock). Every second tick (5 kHz, 200 us) key_fast_sample reads both ports. A key whose pin differs from its debounced state changes at once (no added delay after the sample that first sees it), then that key ignores its pin for 25 samples (5 ms, the ThorOS key_debounce_us default) and counts again from the 26th sample (5.2 ms after the edge). Added delay to the first edge is 0 to 200 us (the sample grid), the same rule as ThorOS at 250 us.
- Reports. read_key now copies the debounced state and clears the edge flag, in every report path. An edge makes joystick_process send a report as soon as the line is free, before the next stick step, with the new keys, the axes of the last complete stick read and the triggers read for it, and the 1 ms period starts again from it. Ordinary reports stay at one per ms. Edge reports go out only while the link runs with the report CRC (link_report_crc, frame_check=1), the only mode where back to back frames are safe at the driver. Without it the keys are still debounced and go out with the next 1 ms report. Same 25-byte frame and CRC, no driver change. The stick read steps are unchanged.
- Bounce. Toggles within 5.2 ms of an edge are ignored, so a bouncing press or release is one press and one release. A press or release of the same key less than 5.2 ms after its last edge goes out when the lock ends (taps up to about 95 per second per key are kept). Stock had no debounce (a pin read at the report).
- Chords. Each key has its own lock. MODE and A pressed in the same 200 us sample go out in one report. Pressed further apart, the driver sees MODE, then MODE+A, each as soon as the line is free. A never shows without MODE when MODE went first.
- Held keys. No edge, no extra report. The held state is in every 1 ms report.
- CPU. With no key moving the sample is about 20 instructions every 200 us. For 5.2 ms after an edge the locked keys go through the debounce loop.
- Model (test/run_tests.py, test_key_fast, SysTick interrupt run at 10 kHz in the Line model, 1000000 baud with the report CRC, 40 presses and 40 releases at random times at least 6 ms apart). Time from the edge to the first byte of the report that carries it, the last byte 250 us later.
  At the step 7 fit (about 2.10 cycles per instruction, full suite): crc-cap median 597 us, 90 % 983 us, most 1102 us. Change 9 median 199 us, 90 % 321 us, most 397 us, least 38 us.
  At 2.85 cycles per instruction (4i fit): crc-cap median 545 us, 90 % 956 us, most 1079 us. Change 9 median 228 us, 90 % 405 us, most 520 us.
  The worst case is one sample period (200 us), a report frame still on the line (250 us) and the stick step that runs when the edge is seen.
  1101 reports/s with 124 edges/s, about 1000 plus the edges. CRC valid on every report, frame_check accepts all, no frame rejected. Three bounce patterns (up to 7 toggles within 5 ms): change 9 one press and one release each at the driver, crc-cap 8 to 14 key changes (bounce passed through). MODE then A after 0, 50, 150, 400 and 900 us: only 0000, 4000 and 4080 at the driver. 60 s idle with frame_check 0 key, 0 axis changes and 0 frames rejected. The first stick reads on both buses are the transactions of crc-cap. Link request, reply tail, request during start-up and three driver reloads at 1000000 (with key edges during the reloads) pass as for crc-cap.

Change 10, ADC interrupt below USART1 (MOD_ADC_IRQ_LOW, needs MOD_LINK_SPEED, src/drivers/adc_config.c)

- Fault (Portal 2026-12-21, keyfast 836a418c, test module 1331, ../docs/device-tests/2026-12-21-ultra-step16-keyfast.md). On load 19 of 20 the link reply came, then no GET_VERSION at 1000000 was answered, and no link request after it for about 17 s (two loads and every retry of patch 1330) while reports came at 115200. A sleep, which power-cycles the MCU, ended it. A reload does not reset the MCU: no "MCU Version" line after any reload, one after each sleep.
- Cause. The stock ADC interrupt runs at priority 0 like USART1. Every 128th call it sums both 128-sample windows (data_filter_adc0 and data_filter_adc1), 1132 instructions, about 33 us at 2.10 cycles per instruction, once per 7 ms. USART1 waits, and at 1000000 baud (10 us per byte, overrun detection off) 2 or 3 received bytes are overwritten. At 115200 (87 us per byte) nothing is lost. The driver's first confirmation is A5 D3 5A 3D 03 01 01 00 02 01 on every load (sequence 3). Without two of bytes 4 to 8 the legacy_rx decoder of the recovery layer and McuProtocolMain both read a length of 256 to 258, below their limit of 280, and take the next 256 to 258 host bytes as its data. A link request is 15 bytes, so every request is lost for many seconds, while the reports go on.
- Fix. The ADC interrupt at priority 2, below USART1 (0), as AYNThorOS/thor-gamepad-mcu (commit 8b3df3f, docs/DESIGN.md, Interrupt priorities) puts its ADC interrupt below its link interrupts. USART1 now interrupts the sums. The two handlers share no data. TIMER2 (18 instructions) stays at 0. The image differs from keyfast in 7 bytes of adc_config.
- Model (test_confirm_against_adc_sums, Line model with the TIMER2 and ADC interrupts every 11 and 55 us and preemption by the NVIC priorities of the image). keyfast with the confirmation 45, 55, 65 or 75 us before the sums: 2 bytes lost, not answered, both parsers in a frame of 257 or 258 bytes. Back at 115200 after the 200 ms commit window, 3 link requests, 0 replies, both parsers still in that frame. Change 10: 0 bytes lost and answered at every lead.
- Rate (inference from the model). The loss hits bytes 4 to 8 in about 20 us of each 7 ms cycle, so about 0.3 % of loads at the model's speed. Seen on the devices: Portal 1 of 20, Ultra 0 of 20 (87ccd52e), Nova 0 of 20.
- Not changed here. Both parsers take any length below 280 and had no timeout between bytes, so a frame broken another way (line noise) could still hold them for up to 279 host bytes. Change 11 closes that.

Change 11, receive gap (MOD_RX_GAP, needs MOD_RECOVERY, src/protocol/usart_it.c)

- No source to port. AYNThorOS/thor-gamepad-mcu (8b3df3f) receives by circular DMA and its decoders (legacy_decode, tgp_decode in src/proto.c) have no timeout. thor-gamepad.c only empties a full receive buffer that does not parse, on the host side. The change is written for this firmware.
- USART1_IRQHandler notes mcu_time_ms of every received byte. When 2 ms or more passed since the last byte, it puts the legacy_rx decoder of the recovery layer (recovery_rx_restart) and McuProtocolMain (cmd_parse_state) back to the frame start before the byte goes in. The driver writes each frame at once, so a whole frame takes at most 1.7 ms at 115200 (20 bytes) and 0.2 ms at 1000000. Its requests are 40 ms or more apart. A 2 ms pause inside a frame therefore means lost bytes, and the next frame is read from its start. With ms steps the pause that resets is 1 to 2 ms.
- Model (test_rx_gap, Line model at 115200 and at 1000000 with the CRC). 12 GET_VERSION frames per rate with 2 random bytes lost (seed 11), each followed 5 ms later by a whole one. adcirq: the loss of bytes 7 and 8 leaves the next request unanswered at both rates (1 of 12 each, length 0x0102 from bytes 9 and the next frame). adcirq-rxgap: all 12 next requests answered at both rates.

Change 4, stick read (MOD_FAST_I2C, needs MOD_RECOVERY, src/i2c_kth/iic_fast.c)

Why the first change 4 failed. The step 4 image of 2026-12-20 (fd11ebf9, SysTick-timed 200 kHz read after ThorOS swi2c.c) read LX 257, LY 1025, RX 257, RY 1025 at rest on the Ultra (../docs/device-tests/2026-12-20-ultra-step4-fasti2c.md). The driver reports the negated MCU value (rsinput.c, no invert property in cq8725s-ayn-common.dtsi), and the MCU value is the big-endian sensor word minus 1024 (get_left_stick). So both sensors returned the bytes 02 FF FF FF (0x02FF - 1024 = -257, 0xFFFF - 1024 = -1025). At rest the first byte of both sensors is 0x04 (step 3 values, 0x0404 and 0x0432 for X). 0x02 is 0x04 shifted right by one bit. So the sensor missed the first data clock after the acknowledge of its read address, shifted its byte out one clock late, took the master's next clock as its own acknowledge slot, saw SDA released (a NACK) and stopped. Everything after that reads 0xFF. The writes (0x50, 0xB0, 0x51 with 2.5 us phases) were all acknowledged, and the bits after the missed clock came out right, so the sensor follows 200 kHz bits. What it did not get is time. Stock leaves 17 to 23 us from the acknowledge of the read address to the first data clock (delay_us(20), two gpio_mode_set calls through the bus objects, delay_us(8)), the step 4 image left 8 to 10 us (delay_us(20) and one half bit).

test/run_tests.py reproduces this with a real-time model (instruction times at 1.74 and 2.29 cycles per instruction, SysTick VAL from the same clock, an SDA rise time of 1 us through the pull-up, and a sensor that needs 12 us after its read address before it counts clocks). It gives exactly 257, 1025, 257, 1025 for the fd11ebf9 image and the step 3 values for the stock image and every new image. Any sensor ready time between the step 4 gap and one clock later (about 8.5 to 13 us or 10.5 to 15 us, depending on the cycles per instruction) gives exactly the device result, longer ones give other values (641, 961), shorter ones the right values. Ruled out in the same model. Slow SDA rise (the step 4 image samples later after the falling edge than stock, so it tolerates more, up to 5.7 us), bit order, acknowledge handling and the transaction itself (identical on the wire to stock), SysTick granularity (half bits of 2.9 to 3.0 us measured on the pins). Not known without a datasheet. Whether the sensor stretches SCL during that time (the push-pull SCL of this board would override it) or simply ignores the clock, and whether it also needs time after each master acknowledge (the step 4 read never got that far).

New change 4 (MOD_FAST_I2C). The stock stick read with the stock waits. iic_send_byte_dual and iic_read_byte_dual are replaced (iic.c keeps the stock ones for every other build), everything else is the stock code (KTH577XReadMeasureData, KTH577XSendCommandIIC, KTH577XReadDataIIC_DUAL, START, STOP, acknowledge, the debug line on a missing acknowledge). Every delay_us(BUS.delay) stays where stock has it, the SDA direction changes stay the stock calls through the bus objects, and the first data bit of every read byte keeps the stock pin calls, so every byte boundary and the gap before the first data clock keep the stock length (17.2/16.9 us against stock 17.3/16.9 us at 1.74 cycles per instruction). Inside a byte the pin calls through function pointers are replaced by one GPIOA BOP or BC write for both buses and one ISTAT read right after SCL rises. Same edges in the same order on each bus as stock (checked edge by edge). This saves 3500 of 26865 instructions per read. Inside a byte the SCL low phase gets shorter (2.3 us instead of 2.8 us at 1.74 cycles per instruction), and with it the time from the sensor's data change to the sample, so the read tolerates an SDA rise time up to 2.3 us instead of 3.3 us (model).

Fallback images (MOD_I2C_DELAY, src/i2c_kth/kth577x_measure.c). The stock stick read with delay_us(7), (6) or (5) instead of delay_us(8) for every wait of the report read (both bus objects get the value for the read and the stock 8 back after it). Initialisation, register access and the calibration mode keep 8. The gap before the first data clock stays above 16 us, the gpio_mode_set calls are not touched.

| image | stick read, instructions | stick read (estimate) | gap before the first data clock | sensor ready time tolerated | SDA rise tolerated |
|---|---|---|---|---|---|
| stock (step 3) | 26865 | 1100 us | 16.9 to 22.2 us | 16.9 to 22.2 us | 3.3 to 4.3 us |
| step 4 fd11ebf9 | | | 8.4 to 10.3 us | 8.4 to 10.3 us | 5.7 to 5.9 us |
| change 4 | 23365 | 957 us | 16.9 to 22.2 us | 16.8 to 22.1 us | 2.3 to 3.1 us |
| delay_us(7) | 25243 | 1034 us | 16.7 to 21.9 us | 16.7 to 21.9 us | 3.0 to 4.0 us |
| delay_us(6) | 23613 | 967 us | 16.4 to 21.6 us | 16.4 to 21.6 us | 2.8 to 3.7 us |
| delay_us(5) | 21983 | 900 us | 16.2 to 21.3 us | 16.2 to 21.3 us | 2.5 to 3.4 us |

Ranges are 1.74 (delay_us(8) = 2.2 us) to 2.29 (calibrated) cycles per instruction, without interrupts, which only lengthen phases. The fallbacks remove more time than change 4 and keep more margin for the SDA rise, so delay_us(5) is the fastest image that the model accepts.

Step 4e, change 4 with delay_us(5) (MOD_FAST_I2C, MOD_I2C_DELAY 5, MOD_I2C_SAMPLE_LATE)

The 4d read (delay_us(5) for every wait of the report read) with the pin calls inside a byte replaced as in change 4. Every byte boundary, the acknowledges, START, STOP, delay_us(20) after the read address and the first data bit of every read byte keep the stock code, so the gap from the read address acknowledge to the first data clock stays 16.1 to 21.2 us (4d 16.2 to 21.3 us, the modelled sensor needs 12 us). Plain change 4 with delay_us(5) samples SDA right after SCL rises like stock, but without the pin calls the low phase before it is shorter, and the model tolerates only 1.64 to 2.15 us of SDA rise (4d 2.54 to 3.36 us). So in this image the bits after the first of each read byte are sampled at the end of the SCL high phase (delay_us(5), then the ISTAT read, then SCL falls). The sensor changes SDA only after a falling edge, so SDA has the low and the high phase to rise, and the model tolerates 3.20 to 4.22 us. Cost, the SCL low phase inside a read byte is 1.60 to 2.10 us (4d 2.05 to 2.70 us, stock 2.78 to 3.66 us), the shortest of any image so far, and the high phase 2.05 to 2.70 us. The stick read takes 18579 instructions (4d 21983). Ranges are 1.74 to 2.29 cycles per instruction.

Step 4f, delay_us(4), not built. The stock read with delay_us(4) tolerates 2.30 us of SDA rise at 1.74 cycles per instruction (3.05 us at 2.29), below the 2.5 us the step needs, so there is no image.

Change 5, ADC trigger at the scan rate (MOD_ADC_TRIGGER_SCAN, needs MOD_RECOVERY)

- TIMER2 period register 54 instead of 10 (src/drivers/timer_config.c), so the update interrupt and with it the software ADC trigger come every 55 us instead of every 11 us. No other register, peripheral or handler changes.
- One scan is 2 channels x 16 oversampled conversions x (7.5 + 12.5) ADC cycles = 640 cycles = 53.3 us at 12 MHz. The GD32E23x user manual gives a conversion as sampling time + 12.5 cycles and an oversampled result as N x (sampling + conversion) time (https://www.gd32mcu.com/data/documents/userManual/GD32E23x_User_Manual_Rev1.6.pdf). So the stock ADC finishes a scan at most every 53.3 us and the four or five triggers in between start nothing new. What the ADC does with a trigger during a scan is not stated there (inference). If it ignores it, stock scans every 55 us, exactly as here. If it keeps it, stock scans every 53.3 us and this image 3 % less often.
- Same samples, same 128-sample block mean, same scale. The block mean changes about every 7.0 ms in both (128 x 55 us). Trigger values are unchanged, which is why this step does not try to update them every 1 ms. A 128-sample mean cannot change every 1 ms at a scan time of 53 us. Faster trigger updates need the mean taken from a sliding window outside the interrupt, which changes when a trigger value moves and is left for a separate step.
- Effect. The TIMER2 interrupt drops from 90909 to 18182 per second, the modelled interrupt load from 19 to 8 % of the CPU. The model gave about 15 % more reports. The device gave 12 % fewer (833 to 837/s against 924 to 960/s for 4d). Analysis in Report rate below.

Change 6, idle time in the report loop (MOD_LOOP_IDLE, needs MOD_LINK_SPEED)

- joystick_process waits until MOD_TX_LEAD_BYTES (8) bytes of the previous frame are left before it reads the sticks (change 2). At 115200 that is 0.69 ms before the end of the frame. At 1000000 a 23-byte frame takes 230 us, so the wait was 150 us of polling per report while the stick read itself takes about 800 us. Now link_set_rate (change 3) sets the lead to 8 byte times at 115200 at every rate (8, 16, 32, 64, 69 bytes for 115200 to 1000000), so above 230400 the stick read starts right after the send and the frame goes out during the read. Keys are still read last, sticks are as old at the send as before.
- The 1 s debug line "E:main(135) ..." on USART0 is not printed. It took about 2.7 ms of polled output once per second, one long report gap per second. The Timer_GetFlag(1000 ms) call stays, because each call also consumes a pending ms of the time base. Nothing reads USART0 on the device (inference, no connection to the SoC is known).
- Other per-report work was checked and left. Keys, triggers, stick filters, frame building and checksum are 760 instructions (about 30 us), the rest of the loop pass 155.

Report rate, model against the device

test/run_tests.py counts the instructions of one report pass with both sensors answering, of the rest of the main loop pass, and of the interrupt handlers (TIMER2 43, ADC end of conversion 70 on average over its 128-sample cycle, SysTick 16), with exception entry and return at 32 cycles. The interrupt rates come from the TIMER2 registers each image sets (ADC at most one scan per 53 us). With DMA the stick read starts when the lead bytes of the previous frame are left (8, or the change 6 value), or when the rest of the loop is done. Images without change 6 lose 2.7 ms per second to the debug line.

Since 2026-12-20 the model is calibrated on the device rates at 115200 (step 3 466/s, the same path as step 2 at 461 to 473/s): 1.78 cycles per instruction, interrupt load 19 % with the stock TIMER2. It then gives 4d 500/s and image 6 501/s at 115200, measured 509/s and 500/s (both at the line limit). run_tests.py checks all three within 3 %. At 1000000 it does not reproduce the device, and no setting of the CPU and interrupt part can.

| image | 1000000, model | 1000000, device | per report outside the model |
|---|---|---|---|
| step 3, stock read | 1009/s | 680 to 710/s (UART interrupt rate) | 448 us |
| 4d delay_us(5) | 1187/s | 924 to 960/s (report_rate) | 214 us |
| 5 (4d + change 5) | 1317/s | 833 to 837/s | 438 us |
| 6 (4d + changes 5 and 6) | 1636/s | 844 to 871/s | 553 us |
| 4g (4d + change 6), not measured | 1439/s | | |

Why 5 and 6 are slower (analysis of 2026-12-20)

- Images 4d and 5 differ in one byte, the TIMER2 period (cmp of the two images). Images 6 and 4g differ in the same byte. Nothing else in the code, the layout or the alignment of the hot loops changes.
- The report path reads no ADC, TIMER2 or DMA channel 0 register (emulator, every peripheral read of one loop pass: GPIOA, GPIOB and the USART1 transmit DMA count only). Nothing in the main loop waits for an ADC conversion or a TIMER2 event. The ADC interrupt does the same work per entry in both images.
- So the TIMER2 period reaches the report rate only through interrupt time or through the timing of the stick bus. Fewer TIMER2 interrupts can only give the CPU more time. For the slowdown to be interrupt time, the ADC end of conversion interrupt would have to cost more in image 5 than the 72727 saved TIMER2 interrupts. With 70 instructions per entry that needs far more than the 18182 scans per second a 55 us trigger allows, or a stock trigger that restarts every 53 us scan, so that stock completes almost none. Then the stock triggers would never get a value. They work in normal use, so this is ruled out (inference, the manual does not say what a trigger during a scan does).
- Step 3 at 115200 and at 1000000 runs the same image. Its report gap shrinks by 0.71 ms between the two rates, the line time alone by 1.15 ms. So 445 us per report appear only at 1000000, whatever the cycles per instruction. At 115200 the sensors are read every 2.1 ms, at 1000000 about every 1 to 1.4 ms.
- Image 6 drops the 150 us idle wait of image 5 and gains 34 us. The idle wait mostly overlapped a wait that the report needs anyway.
- Conclusion. The time is a wall-clock wait in or around the stick read that appears when the sensors are read about every millisecond, and it depends on the bus timing (bus delay and interrupt pauses), not on CPU load. The KTH577X behaviour behind it (a conversion time, a busy acknowledge, a failed read with its debug line at 115200) cannot be told apart off-device: there is no datasheet, and the emulator's sensor model has no time base of its own. Not determined. Step 4g measures whether the idle wait removal helps with the stock trigger, and a counter image (wait-acknowledge polls and failed reads per second in the 0xF0 reply) would show the wait directly.

Predictions at 1000000 from this (inference). 4g (4d + change 6, stock ADC trigger) 800 to 1100/s: the model gives 1439/s, plus 214 us (as 4d) or 553 us (as 6) per report. With the 34 us that change 6 gained on image 5, about 980/s. 4h (4g with the 4e bit loop) is not built: the 4e read keeps less margin than 4d at two points (first data clock 16.1 to 21.2 us against 16.2 to 21.3 us, SCL low inside a read byte 1.60 to 2.10 us against 2.05 to 2.70 us), only its SDA rise tolerance is larger (3.20 to 4.22 us against 2.54 to 3.36 us). With the wall-clock term above, its 3400 fewer instructions would also not be certain to show at 1000000.

What is proven off-device (python3 -I test/run_tests.py, 2026-12-20, armclang 6.18 images of this tree, 1848 checks, 0 failed, about 18 minutes)

- Unit tests (test/unit_tests.c, built with armclang for the MCU and run in the Unicorn emulator, the cases follow ThorOS test/test_proto.c). The decoder accepts the 0xE9 frame, rejects a bad XOR, resyncs after stray A5 and broken headers, keeps data[0] of long frames, accepts 279 and drops 280 bytes like the stock parser. Built a second time with change 3 on, it keeps the 4 rate bytes of a link speed request, nothing past them, and completes no frame with a broken checksum (51 and 57 checks). The boot record escalates on the 6th failed boot for watchdog resets and for resets without flags, never when the host is heard each boot, counts a recorded fault, clears on healthy running and on power-on, and reads a broken seal as empty.
- Reset path of all seven images, instruction by instruction in Unicorn with the peripherals reduced to the bits the code waits on. Watchdog started after 191 instructions, USART1 interrupt enabled after 7892, interrupts on after 9342 or 9343, joystick_init (first sensor code) right after. USART1 starts with BAUD 625 (115200) in every image. No flash write on a normal boot. Time estimate, not measured, under 3 ms of CPU even at 8 MHz, plus the crystal start-up in SystemInit (hardware, bounded by the stock 0x800-loop timeout).
- 0xE9 delivered byte by byte through USART1_IRQHandler. Nothing happens before the checksum byte, the info page erase starts 87 (images with change 3, 111) instructions into the interrupt of the last byte, the reset follows the blank check, the application area is untouched. No entry on a bad checksum, another sub-command or another command byte. Entry also with extra data, after noise, and after a full set_parameter-size frame.
- Escalation across emulated resets (first 4 KB zeroed between boots like the Thor bootloader). The info page is erased on the 6th failed boot after power-on, 154 instructions after reset and before the watchdog and SystemInit. Ten resets with a valid host frame each boot never escalate. Power-on clears five failures. HardFault records PC and LR and resets, and the next boot counts it.
- Main loop part. One watchdog feed per time base step, none from delay_ms without a step. The receive timeout fires at 30 s with bytes and no valid frame, not at 29.999 s, not on a quiet line, not after a valid frame. The 0xF0 reply after power-on reads boot 1, 0 failures, record present, power-on flag.
- Report path. Frames sent by DMA from images 2 to 7 are byte-identical to the frames the polled stock path puts on the wire (23-byte and 35-byte reports, 43-byte version reply), a new frame waits for the one in flight, uart1_tx_wait returns at the requested byte count. One full report pass (set_parameter received, joystick_process with both sensors answering) gives the same 23-byte frame from the stock image, image 3 and the four stick read images.
- Link speed (every image with change 3, with an instruction-count time base). For each of 230400, 460800, 921600, 1000000 the OK reply goes out at the old rate before BAUD is written, BAUD is 313, 156, 78, 72. No frame in 200 ms keeps the rate, at 201 ms it goes back to 625. A valid frame (GET_VERSION) at the new rate keeps it past 1000 ms. 0xE9 enters the bootloader after the commit, during the 200 ms window and after a fallback. 3 line errors keep the rate, the 4th brings back 625, 3 errors, a valid frame and 3 errors keep it, line errors at 115200 change nothing. 57600, 2000000 and 0 are refused with status 1 and no BAUD write, 115200 is accepted and needs no commit, a request without 4 rate bytes is ignored, a reply that never completes (TC stuck) leaves the rate alone.
- Link speed request while reports stream (every image with change 3, real-time model of the USART1 interrupt, the DMA transmit path, the debug UART and the main loop, at the calibrated 2.29 cycles per instruction). The exact request bytes of the device log, alone and right behind the driver's set_parameter, after 10 ms of reports. Before the fix the second case lost 13 host bytes and never answered, as on the Ultra. Now both answer OK and write BAUD 72 about 7 to 8 ms after the first byte, with no host byte lost.
- Request during start-up (every image with change 3). GET_VERSION, set_parameter and the request reach USART1 before the main loop runs. The first link_speed_poll answers OK and writes BAUD 72, without a host frame the MCU is back at 115200 201 ms later and answers the next request.
- Reload while the link runs at 1000000 (change 7 and change 8, Line model at the step 7 speed). Reports stream at 1000000 with the CRC, then the driver's load three times in a row with the CRC flag on, off, on: GET_VERSION at 115200 (unanswered), 20 ms later (100 ms in the driver) set_parameter and the request at 115200, no host byte lost after GET_VERSION, OK reply within 100 ms, the host's GET_VERSION at 1000000 commits the rate, and reports at 1000000 with the CRC only when it was asked for.
- Stick read (change 4 and the three fallbacks against the stock image, with a pin-level model of both sensors on PA0/PA1 and PA4/PA5). Same return value, same transactions seen by both sensors and the same data in axis_data_left and axis_data_right when both answer (50 B0, repeated START, 51, four bytes, STOP on each bus), when the left sensor does not acknowledge its address, when the right one does not acknowledge 0xB0 and when the left one does not acknowledge the read address.
- Stick read in real time (section change 4). data_acquire of the stock image, the step 3 image, the step 4 image fd11ebf9 and the four new images against two sensors that need 12 us after their read address, with a 1 us SDA rise. The step 4 image gives the Ultra's 257, 1025, 257, 1025, all others the step 3 values. Change 4 keeps the stock gap before the first data clock. The fd11ebf9 image is not in git. The test looks for work/step4-fd11ebf9/odin.bin and odin.map and says so when they are missing. They are rebuilt byte-identical with "git -C .. worktree add /tmp/odin3-step4 d55c2ca", "/tmp/odin3-step4/mod/build.sh" and a copy of /tmp/odin3-step4/mod/work/recovery-txdma-link-fasti2c/odin.bin and odin.map.
- Steps 4e, 5 and 6 go through every image test above (reset path, 0xE9, escalation, poll, DMA frames, link speed, the link request while reports stream). Step 4e gives the stock transactions and data in every acknowledge case, the step 3 values in real time, a gap of 16.1 us or more before the first data clock (2 us above the modelled 12 us) and at least the SDA rise tolerance of 4d. Images 5 and 6 have the 4d stick read unchanged.
- Change 5. timer_config sets prescaler 71 and period 54 in images 5 and 6, period 10 in every other image. Change 6. After each link switch the transmit lead is 8 x rate / 115200 bytes (8 back at 115200), and image 6 holds no 1 s debug line format, every other image does.
- Report timing (section Report rate). The model gives the three device rates at 115200 within 3 %, and prints model, device rate and the time outside the model per report at 1000000. Image 4g goes through every image test above, with the 4d stick read and the stock TIMER2 period.
- Diagnostic images. 4d-diag and 4g-diag go through every image test above (the 0xF0 reply is 190 bytes with the stock fields first). In each acknowledge case they give the same return value, transactions and data as 4d and 4g, and count the waits of the stages the case reaches, 251 polls and one fail for a missing acknowledge, one printf call with its 26 characters for the two KTH577XSendCommandIIC lines and none for the read address. Two data_acquire calls at one cycle per instruction count 2 reads, a read time within the instructions of the call, one unchanged read per sensor and one transmit wait, a read of FF FF FF FF counts as all ones, and a status reply starts a new window.
- Idle ghost-input test (every image). Constant inputs (keys released, triggers at 0x072C and 0x06F1, both sensors with the same bytes and about 5 % missing address acknowledges) for 40 ms in the Line model, every report after the first stick read the same with no key, then that stream played for 60 s into a model of the host UART receive path (qcom_geni_serial.c SE DMA mode, 2048-byte transfers, end after 16 idle characters, 64-byte FIFO and interrupt delays of 20 to 1000 us, all assumptions; the device uses 4-byte transfers, qcom,rx-dma-len = 4) and a port of the driver's frame parser (rsinput_rx, handle_cmd_status): no key change and no axis change at the driver. The step 7 image e8f99940 at its device rate (3470/s) gives the Ultra's key word f107 (D-pad up, down, left, TL, THUMBL, THUMBR, MODE, BACK), the fixed change 7 and its diag image at the same speed give none. e8f99940 is not in git. The test looks for work/step7-e8f99940/odin.bin and odin.map and says so when they are missing. They are rebuilt byte-identical from commit 2c11d0d the same way as fd11ebf9 above (work/recovery-txdma-link-i2cdelay5-quieti2c-stickasync).
- Step 4i (MOD_QUIET_I2C). 4i gives the stock return value, transactions and data in every acknowledge case, the same instruction count as 4d when both sensors answer and when the read address is not acknowledged, and about 4800 fewer instructions when KTH577XSendCommandIIC fails (no printf). The image holds none of the "iic error", "wait ack fail" and "KTH577XSendCommandIIC" strings, every other image holds them, and it keeps the 1 s debug line and the stock TIMER2 period. 4i-diag counts no printf call and no debug character in the failure cases. Every older image is byte-identical to its previous build (out/SHA256SUMS).

What only the device can prove

- That the stock bootloader accepts these images (its checks on SP, size or CRC are not known) and starts them.
- That the record at 0x20001200 survives the Odin 3 bootloader, and what the device signature reports (DEVSIG 6 KB was assumed in the emulator). The 0xF0 reply shows both.
- That FWDGT stops at the system reset of enter_bootloader, so the bootloader is not reset during an update (GD32E23x user manual as quoted in ThorOS DESIGN.md section 4, not checked on this device).
- That the stock init finishes well inside the 0.67 s minimum watchdog period, and that the real reset path reaches the receive interrupt within a few milliseconds.
- Everything of change 2 on the real line. DMA timing, the Linux rsinput driver with back-to-back frames, the report rate, the value of MOD_TX_LEAD_BYTES, and button and stick latency.
- Change 3 on the real line. Whether the Odin 3 host UART (Qualcomm GENI serial) and the board run 460800, 921600 or 1000000 cleanly (the driver refuses a host rate more than 1 % off, frame errors show as checksum warnings in the kernel log), whether usart_disable and usart_enable during the switch glitch the TX line, the real reply and switch times, and the fallbacks with a real stock driver.
- Change 4 and the fallbacks on the real sensors. Whether the KTH577X reads the same values (sticks centred, full travel, no stuck or jumping axis) with the shorter phases inside a byte, the real SDA rise time, the real cycles per instruction, and the real report rate and latency.
- A byte-level read-back of the flash. No bootloader read command is known. Read-back here means GET_VERSION (0x02), the 0xF0 reply and a normal report stream.

Flash order (on the Ultra, one image per step, stop and back out at the first surprise)

Before every step. The stock round trip is proven (../docs/device-tests/2026-12-20-ultra-round-trip.md, bootloader B02.01.001.01 reached through 0xE9, resident after an enable-line power cycle, stock image reflashed and verified). The monitor of ../docs/update-interface.md block 3 (sudo dmesg -w into /var/opt/odin3-mcu-update/round-trip.log) runs in a second session and the idle inhibitor of block 4 is held for the whole step. The test module is the 1325 + 1326 build (mcu_update and link_baud, both off unless given). A step is done when its checks pass over a normal play session. Then back out to stock (below) or go on to the next step, always from a working image.

1. Recovery layer, out/odin3-mod-recovery.bin.
   Proves that the stock bootloader accepts and starts a modified image, that the recovery layer's own 0xE9 (in the receive interrupt) brings the bootloader back, and that the watchdog never fires in normal use.
   Check. Flash ends with "0xEE received" and "mcu application answers" with the stock version string and at least 10 reports. All buttons, both sticks, both triggers in evtest. Reports never drop out over a long session (a watchdog reset would stop them). Then the back-out below, which itself proves the mod's 0xE9.

```
echo "=== copy image and test module to the Ultra ==="
scp mod/out/odin3-mod-recovery.bin ultra:/tmp/odin3-mod-recovery.bin
scp armada-rsinput/work/mcu/out/rsinput.ko ultra:/tmp/rsinput-mcu-update.ko
```

```
echo "=== on the Ultra: stage the image (expect 91febbf3b6c6371eb0b7e583cb6215bad7e6879d1ec0bec216416b9763e563c5) ==="
sudo install -m 0644 /tmp/odin3-mod-recovery.bin /var/opt/odin3-mcu-update/rsinput-mcu-update.bin
sha256sum /var/opt/odin3-mcu-update/rsinput-mcu-update.bin
sudo install -m 0644 /tmp/rsinput-mcu-update.ko /var/opt/odin3-mcu-update/rsinput.ko
modinfo -F vermagic /var/opt/odin3-mcu-update/rsinput.ko
uname -r
echo "=== firmware search path and test module ==="
echo -n /var/opt/odin3-mcu-update | sudo tee /sys/module/firmware_class/parameters/path
sudo rmmod rsinput
sudo insmod /var/opt/odin3-mcu-update/rsinput.ko $(cat /var/lib/rsinput-gyro/module.args) mcu_update=1
echo "=== bootloader, flash, probe ==="
echo enter_bootloader | sudo tee /sys/bus/serial/devices/serial1-0/mcu_update
echo flash | sudo tee /sys/bus/serial/devices/serial1-0/mcu_update
echo probe | sudo tee /sys/bus/serial/devices/serial1-0/mcu_update
sudo cat /sys/bus/serial/devices/serial1-0/mcu_update
```

2. TX DMA, out/odin3-mod-recovery-txdma.bin.
   Proves the report path by DMA on the real line, at 115200 still.
   Check as in step 1, plus no "Checksum mismatch" in the log and the report rate (estimate about 410 per second at report period 0, stock 344). Then the back-out.

```
echo "=== copy image and test module to the Ultra ==="
scp mod/out/odin3-mod-recovery-txdma.bin ultra:/tmp/odin3-mod-recovery-txdma.bin
scp armada-rsinput/work/mcu/out/rsinput.ko ultra:/tmp/rsinput-mcu-update.ko
```

```
echo "=== on the Ultra: stage the image (expect df054b1e81f165d09abf01d8900f5674b82c8864b4cd678b8208c197f419f7f9) ==="
sudo install -m 0644 /tmp/odin3-mod-recovery-txdma.bin /var/opt/odin3-mcu-update/rsinput-mcu-update.bin
sha256sum /var/opt/odin3-mcu-update/rsinput-mcu-update.bin
sudo install -m 0644 /tmp/rsinput-mcu-update.ko /var/opt/odin3-mcu-update/rsinput.ko
modinfo -F vermagic /var/opt/odin3-mcu-update/rsinput.ko
uname -r
echo "=== firmware search path and test module ==="
echo -n /var/opt/odin3-mcu-update | sudo tee /sys/module/firmware_class/parameters/path
sudo rmmod rsinput
sudo insmod /var/opt/odin3-mcu-update/rsinput.ko $(cat /var/lib/rsinput-gyro/module.args) mcu_update=1
echo "=== bootloader, flash, probe ==="
echo enter_bootloader | sudo tee /sys/bus/serial/devices/serial1-0/mcu_update
echo flash | sudo tee /sys/bus/serial/devices/serial1-0/mcu_update
echo probe | sudo tee /sys/bus/serial/devices/serial1-0/mcu_update
sudo cat /sys/bus/serial/devices/serial1-0/mcu_update
```

3. Link speed with the driver patch, out/odin3-mod-recovery-txdma-link.bin.
   Proves that the host and the MCU switch to a faster rate and keep it, and that every fallback leads back to 115200.
   Check. Flash and probe as above (probe asks for 115200 first and runs there). Then reload with link_baud and read the log.

```
echo "=== copy image and test module to the Ultra ==="
scp mod/out/odin3-mod-recovery-txdma-link.bin ultra:/tmp/odin3-mod-recovery-txdma-link.bin
scp armada-rsinput/work/mcu/out/rsinput.ko ultra:/tmp/rsinput-mcu-update.ko
```

```
echo "=== on the Ultra: stage the image (expect ad84599e735cc99f48f28e575c70b3e9c2a48d812d79f297ebe1c830ef78c29d) ==="
sudo install -m 0644 /tmp/odin3-mod-recovery-txdma-link.bin /var/opt/odin3-mcu-update/rsinput-mcu-update.bin
sha256sum /var/opt/odin3-mcu-update/rsinput-mcu-update.bin
sudo install -m 0644 /tmp/rsinput-mcu-update.ko /var/opt/odin3-mcu-update/rsinput.ko
modinfo -F vermagic /var/opt/odin3-mcu-update/rsinput.ko
uname -r
echo "=== firmware search path and test module ==="
echo -n /var/opt/odin3-mcu-update | sudo tee /sys/module/firmware_class/parameters/path
sudo rmmod rsinput
sudo insmod /var/opt/odin3-mcu-update/rsinput.ko $(cat /var/lib/rsinput-gyro/module.args) mcu_update=1
echo "=== bootloader, flash, probe ==="
echo enter_bootloader | sudo tee /sys/bus/serial/devices/serial1-0/mcu_update
echo flash | sudo tee /sys/bus/serial/devices/serial1-0/mcu_update
echo probe | sudo tee /sys/bus/serial/devices/serial1-0/mcu_update
sudo cat /sys/bus/serial/devices/serial1-0/mcu_update
```

```
echo "=== on the Ultra: reload with link_baud=1000000 ==="
sudo rmmod rsinput
sudo insmod /var/opt/odin3-mcu-update/rsinput.ko $(cat /var/lib/rsinput-gyro/module.args) mcu_update=1 link_baud=1000000
sleep 2
sudo dmesg | grep -E "mcu link|link speed|link back|baud|Checksum" | tail -n 20
```

   Expect "mcu link at 1000000 baud", no checksum warnings, all inputs in evtest, report rate about 780 per second (estimate, the stick read is now the limit). Fallback check. Reload the normal driver (it talks at 115200), expect reports again within a second. rmmod drives the enable line low, so the MCU most likely restarts at 115200. If it stays powered, it sees line errors and goes back to 115200 by itself. Suspend and resume once with link_baud=1000000, expect "mcu link at 1000000 baud" again. Then the back-out (the mcu_update step asks for 115200 first).
4. Stick read, one image per run, in this order, with link_baud=1000000 and report period 0. 4a out/odin3-mod-recovery-txdma-link-fasti2c.bin (change 4, stock waits), 4b to 4d out/odin3-mod-recovery-txdma-link-i2cdelay7.bin, i2cdelay6.bin, i2cdelay5.bin. Stop the delay series at the first image that reads wrong and keep the fastest image that reads right (estimates at 1000000 delay_us(5) 925/s, change 4 879/s, delay_us(6) 871/s, delay_us(7) 823/s, stock read 780/s).
   Proves that the sensors read right with the shorter phases inside a byte, and the report rate.
   Check. Flash, then reload with link_baud=1000000 as in step 3. Sticks at rest near the step 3 values (LX -4, LY -212, RX -50, RY 227, never 257 or 1025), full travel on every axis, no stuck or jumping values, the report rate, click-test latency. Back to the step 3 image (ad84599e) or the back-out at the first wrong value.

4a, change 4.

```
echo "=== copy image and test module to the Ultra ==="
scp mod/out/odin3-mod-recovery-txdma-link-fasti2c.bin ultra:/tmp/odin3-mod-recovery-txdma-link-fasti2c.bin
scp armada-rsinput/work/mcu/out/rsinput.ko ultra:/tmp/rsinput-mcu-update.ko
```

```
echo "=== on the Ultra: stage the image (expect ed0a7f7c225bf789db7ac21334e6bcf5c51f68561ae785cbd5fc16b48a5606c1) ==="
sudo install -m 0644 /tmp/odin3-mod-recovery-txdma-link-fasti2c.bin /var/opt/odin3-mcu-update/rsinput-mcu-update.bin
sha256sum /var/opt/odin3-mcu-update/rsinput-mcu-update.bin
sudo install -m 0644 /tmp/rsinput-mcu-update.ko /var/opt/odin3-mcu-update/rsinput.ko
modinfo -F vermagic /var/opt/odin3-mcu-update/rsinput.ko
uname -r
echo "=== firmware search path and test module ==="
echo -n /var/opt/odin3-mcu-update | sudo tee /sys/module/firmware_class/parameters/path
sudo rmmod rsinput
sudo insmod /var/opt/odin3-mcu-update/rsinput.ko $(cat /var/lib/rsinput-gyro/module.args) mcu_update=1
echo "=== bootloader, flash, probe ==="
echo enter_bootloader | sudo tee /sys/bus/serial/devices/serial1-0/mcu_update
echo flash | sudo tee /sys/bus/serial/devices/serial1-0/mcu_update
echo probe | sudo tee /sys/bus/serial/devices/serial1-0/mcu_update
sudo cat /sys/bus/serial/devices/serial1-0/mcu_update
```

4b, delay_us(7).

```
echo "=== copy image and test module to the Ultra ==="
scp mod/out/odin3-mod-recovery-txdma-link-i2cdelay7.bin ultra:/tmp/odin3-mod-recovery-txdma-link-i2cdelay7.bin
scp armada-rsinput/work/mcu/out/rsinput.ko ultra:/tmp/rsinput-mcu-update.ko
```

```
echo "=== on the Ultra: stage the image (expect 629a22026fec7d7e630af8bc08fb08e3d21c1cf104ebb7604eeb588414a4ecd2) ==="
sudo install -m 0644 /tmp/odin3-mod-recovery-txdma-link-i2cdelay7.bin /var/opt/odin3-mcu-update/rsinput-mcu-update.bin
sha256sum /var/opt/odin3-mcu-update/rsinput-mcu-update.bin
sudo install -m 0644 /tmp/rsinput-mcu-update.ko /var/opt/odin3-mcu-update/rsinput.ko
modinfo -F vermagic /var/opt/odin3-mcu-update/rsinput.ko
uname -r
echo "=== firmware search path and test module ==="
echo -n /var/opt/odin3-mcu-update | sudo tee /sys/module/firmware_class/parameters/path
sudo rmmod rsinput
sudo insmod /var/opt/odin3-mcu-update/rsinput.ko $(cat /var/lib/rsinput-gyro/module.args) mcu_update=1
echo "=== bootloader, flash, probe ==="
echo enter_bootloader | sudo tee /sys/bus/serial/devices/serial1-0/mcu_update
echo flash | sudo tee /sys/bus/serial/devices/serial1-0/mcu_update
echo probe | sudo tee /sys/bus/serial/devices/serial1-0/mcu_update
sudo cat /sys/bus/serial/devices/serial1-0/mcu_update
```

4c, delay_us(6).

```
echo "=== copy image and test module to the Ultra ==="
scp mod/out/odin3-mod-recovery-txdma-link-i2cdelay6.bin ultra:/tmp/odin3-mod-recovery-txdma-link-i2cdelay6.bin
scp armada-rsinput/work/mcu/out/rsinput.ko ultra:/tmp/rsinput-mcu-update.ko
```

```
echo "=== on the Ultra: stage the image (expect d36f3f6151dcbca978c8015067834dfca80a0f4cd1c70fa6fa08f6a495c3421c) ==="
sudo install -m 0644 /tmp/odin3-mod-recovery-txdma-link-i2cdelay6.bin /var/opt/odin3-mcu-update/rsinput-mcu-update.bin
sha256sum /var/opt/odin3-mcu-update/rsinput-mcu-update.bin
sudo install -m 0644 /tmp/rsinput-mcu-update.ko /var/opt/odin3-mcu-update/rsinput.ko
modinfo -F vermagic /var/opt/odin3-mcu-update/rsinput.ko
uname -r
echo "=== firmware search path and test module ==="
echo -n /var/opt/odin3-mcu-update | sudo tee /sys/module/firmware_class/parameters/path
sudo rmmod rsinput
sudo insmod /var/opt/odin3-mcu-update/rsinput.ko $(cat /var/lib/rsinput-gyro/module.args) mcu_update=1
echo "=== bootloader, flash, probe ==="
echo enter_bootloader | sudo tee /sys/bus/serial/devices/serial1-0/mcu_update
echo flash | sudo tee /sys/bus/serial/devices/serial1-0/mcu_update
echo probe | sudo tee /sys/bus/serial/devices/serial1-0/mcu_update
sudo cat /sys/bus/serial/devices/serial1-0/mcu_update
```

4d, delay_us(5).

```
echo "=== copy image and test module to the Ultra ==="
scp mod/out/odin3-mod-recovery-txdma-link-i2cdelay5.bin ultra:/tmp/odin3-mod-recovery-txdma-link-i2cdelay5.bin
scp armada-rsinput/work/mcu/out/rsinput.ko ultra:/tmp/rsinput-mcu-update.ko
```

```
echo "=== on the Ultra: stage the image (expect 040ccbcf99e7194836c7869de3b6d51dce45cd7da68c94d02f66289bac5ad208) ==="
sudo install -m 0644 /tmp/odin3-mod-recovery-txdma-link-i2cdelay5.bin /var/opt/odin3-mcu-update/rsinput-mcu-update.bin
sha256sum /var/opt/odin3-mcu-update/rsinput-mcu-update.bin
sudo install -m 0644 /tmp/rsinput-mcu-update.ko /var/opt/odin3-mcu-update/rsinput.ko
modinfo -F vermagic /var/opt/odin3-mcu-update/rsinput.ko
uname -r
echo "=== firmware search path and test module ==="
echo -n /var/opt/odin3-mcu-update | sudo tee /sys/module/firmware_class/parameters/path
sudo rmmod rsinput
sudo insmod /var/opt/odin3-mcu-update/rsinput.ko $(cat /var/lib/rsinput-gyro/module.args) mcu_update=1
echo "=== bootloader, flash, probe ==="
echo enter_bootloader | sudo tee /sys/bus/serial/devices/serial1-0/mcu_update
echo flash | sudo tee /sys/bus/serial/devices/serial1-0/mcu_update
echo probe | sudo tee /sys/bus/serial/devices/serial1-0/mcu_update
sudo cat /sys/bus/serial/devices/serial1-0/mcu_update
```

Steps 5 to 7 come after 4d, which runs on the Ultra. They are ordered by the safety the model gives them. Steps 5 and 6 keep the 4d stick read unchanged (the bus timing proven on the Ultra), step 7 (4e) changes the bus timing again. Each block flashes, reloads at 1000000 and reads report_rate five times (patch 1327, the real report rate instead of the interrupt estimate). Back to 040ccbcf (4d) or the back-out at the first wrong value.

5. Change 5, out/odin3-mod-recovery-txdma-link-i2cdelay5-adcscan.bin (the 4d stick read, ADC trigger every 55 us). Estimate 966 to 1059/s at 1000000, measured 833 to 837/s (section Report rate). Check as in step 4, plus both triggers over their full travel in evtest with the same range as on 4d.

```
echo "=== copy image and test module to the Ultra ==="
scp mod/out/odin3-mod-recovery-txdma-link-i2cdelay5-adcscan.bin ultra:/tmp/odin3-mod-recovery-txdma-link-i2cdelay5-adcscan.bin
scp armada-rsinput/work/mcu/out/rsinput.ko ultra:/tmp/rsinput-mcu-update.ko
```

```
echo "=== on the Ultra: stage the image (expect 523382381cebb13f892df5f0447c5310a79cd972af9a7416e36d179be324ee6b) ==="
sudo install -m 0644 /tmp/odin3-mod-recovery-txdma-link-i2cdelay5-adcscan.bin /var/opt/odin3-mcu-update/rsinput-mcu-update.bin
sha256sum /var/opt/odin3-mcu-update/rsinput-mcu-update.bin
sudo install -m 0644 /tmp/rsinput-mcu-update.ko /var/opt/odin3-mcu-update/rsinput.ko
modinfo -F vermagic /var/opt/odin3-mcu-update/rsinput.ko
sha256sum /var/opt/odin3-mcu-update/rsinput.ko
uname -r
echo "=== firmware search path and test module ==="
echo -n /var/opt/odin3-mcu-update | sudo tee /sys/module/firmware_class/parameters/path
sudo rmmod rsinput
sudo insmod /var/opt/odin3-mcu-update/rsinput.ko $(cat /var/lib/rsinput-gyro/module.args) mcu_update=1
echo "=== bootloader, flash, probe ==="
echo enter_bootloader | sudo tee /sys/bus/serial/devices/serial1-0/mcu_update
echo flash | sudo tee /sys/bus/serial/devices/serial1-0/mcu_update
echo probe | sudo tee /sys/bus/serial/devices/serial1-0/mcu_update
sudo cat /sys/bus/serial/devices/serial1-0/mcu_update
echo "=== reload with link_baud=1000000 and measure the report rate (each read takes 1 s) ==="
sudo rmmod rsinput
sudo insmod /var/opt/odin3-mcu-update/rsinput.ko $(cat /var/lib/rsinput-gyro/module.args) mcu_update=1 link_baud=1000000
sleep 2
sudo dmesg | grep -E "mcu link|link speed|link back|baud|Checksum" | tail -n 20
for i in 1 2 3 4 5; do cat /sys/bus/serial/devices/serial1-0/report_rate; done
```

6. Change 6, out/odin3-mod-recovery-txdma-link-i2cdelay5-adcscan-loopidle.bin (image 5 without the idle wait before the stick read and without the 1 s debug line). Estimate 1126 to 1254/s at 1000000, measured 844 to 871/s (section Report rate). Check as in step 5.

```
echo "=== copy image and test module to the Ultra ==="
scp mod/out/odin3-mod-recovery-txdma-link-i2cdelay5-adcscan-loopidle.bin ultra:/tmp/odin3-mod-recovery-txdma-link-i2cdelay5-adcscan-loopidle.bin
scp armada-rsinput/work/mcu/out/rsinput.ko ultra:/tmp/rsinput-mcu-update.ko
```

```
echo "=== on the Ultra: stage the image (expect 3d0cefbd6598894a36171e9a9651bc7dac6a491e7eff17f592e64f9cc9559142) ==="
sudo install -m 0644 /tmp/odin3-mod-recovery-txdma-link-i2cdelay5-adcscan-loopidle.bin /var/opt/odin3-mcu-update/rsinput-mcu-update.bin
sha256sum /var/opt/odin3-mcu-update/rsinput-mcu-update.bin
sudo install -m 0644 /tmp/rsinput-mcu-update.ko /var/opt/odin3-mcu-update/rsinput.ko
modinfo -F vermagic /var/opt/odin3-mcu-update/rsinput.ko
sha256sum /var/opt/odin3-mcu-update/rsinput.ko
uname -r
echo "=== firmware search path and test module ==="
echo -n /var/opt/odin3-mcu-update | sudo tee /sys/module/firmware_class/parameters/path
sudo rmmod rsinput
sudo insmod /var/opt/odin3-mcu-update/rsinput.ko $(cat /var/lib/rsinput-gyro/module.args) mcu_update=1
echo "=== bootloader, flash, probe ==="
echo enter_bootloader | sudo tee /sys/bus/serial/devices/serial1-0/mcu_update
echo flash | sudo tee /sys/bus/serial/devices/serial1-0/mcu_update
echo probe | sudo tee /sys/bus/serial/devices/serial1-0/mcu_update
sudo cat /sys/bus/serial/devices/serial1-0/mcu_update
echo "=== reload with link_baud=1000000 and measure the report rate (each read takes 1 s) ==="
sudo rmmod rsinput
sudo insmod /var/opt/odin3-mcu-update/rsinput.ko $(cat /var/lib/rsinput-gyro/module.args) mcu_update=1 link_baud=1000000
sleep 2
sudo dmesg | grep -E "mcu link|link speed|link back|baud|Checksum" | tail -n 20
for i in 1 2 3 4 5; do cat /sys/bus/serial/devices/serial1-0/report_rate; done
```

7. Step 4e, out/odin3-mod-recovery-txdma-link-fasti2c-i2cdelay5.bin (changes 1 to 4 with delay_us(5) and the late sample, without changes 5 and 6). Old estimate 957 to 1062/s at 1000000 (the model of before step 5, see Report rate). Its SCL low phase is the shortest of any image, so it comes after the two steps that keep the 4d bus timing. Check as in step 4 (sticks at rest, full travel, no jumps). If it reads right, an image with 4e and changes 5 and 6 together is the next build.

```
echo "=== copy image and test module to the Ultra ==="
scp mod/out/odin3-mod-recovery-txdma-link-fasti2c-i2cdelay5.bin ultra:/tmp/odin3-mod-recovery-txdma-link-fasti2c-i2cdelay5.bin
scp armada-rsinput/work/mcu/out/rsinput.ko ultra:/tmp/rsinput-mcu-update.ko
```

```
echo "=== on the Ultra: stage the image (expect ce11e888ab9f6d436117828ba5749d84843f28020c363e03c18e504b47e7b9e7) ==="
sudo install -m 0644 /tmp/odin3-mod-recovery-txdma-link-fasti2c-i2cdelay5.bin /var/opt/odin3-mcu-update/rsinput-mcu-update.bin
sha256sum /var/opt/odin3-mcu-update/rsinput-mcu-update.bin
sudo install -m 0644 /tmp/rsinput-mcu-update.ko /var/opt/odin3-mcu-update/rsinput.ko
modinfo -F vermagic /var/opt/odin3-mcu-update/rsinput.ko
sha256sum /var/opt/odin3-mcu-update/rsinput.ko
uname -r
echo "=== firmware search path and test module ==="
echo -n /var/opt/odin3-mcu-update | sudo tee /sys/module/firmware_class/parameters/path
sudo rmmod rsinput
sudo insmod /var/opt/odin3-mcu-update/rsinput.ko $(cat /var/lib/rsinput-gyro/module.args) mcu_update=1
echo "=== bootloader, flash, probe ==="
echo enter_bootloader | sudo tee /sys/bus/serial/devices/serial1-0/mcu_update
echo flash | sudo tee /sys/bus/serial/devices/serial1-0/mcu_update
echo probe | sudo tee /sys/bus/serial/devices/serial1-0/mcu_update
sudo cat /sys/bus/serial/devices/serial1-0/mcu_update
echo "=== reload with link_baud=1000000 and measure the report rate (each read takes 1 s) ==="
sudo rmmod rsinput
sudo insmod /var/opt/odin3-mcu-update/rsinput.ko $(cat /var/lib/rsinput-gyro/module.args) mcu_update=1 link_baud=1000000
sleep 2
sudo dmesg | grep -E "mcu link|link speed|link back|baud|Checksum" | tail -n 20
for i in 1 2 3 4 5; do cat /sys/bus/serial/devices/serial1-0/report_rate; done
```

8. Step 4g, out/odin3-mod-recovery-txdma-link-i2cdelay5-loopidle.bin (the 4d image with change 6, stock ADC trigger), before step 7. Prediction 800 to 1100/s at 1000000, about 980/s (section Report rate). Above 960/s the idle wait removal helps with the stock trigger, about 950/s means the wait of the stick read absorbs it as on image 6. Uses the module with the second link request (ac73c0ab). Check as in step 5. The dmesg lines show whether the first link request was answered or the second one was needed.

```
echo "=== copy image and test module to the Ultra ==="
scp mod/out/odin3-mod-recovery-txdma-link-i2cdelay5-loopidle.bin ultra:/tmp/odin3-mod-recovery-txdma-link-i2cdelay5-loopidle.bin
scp armada-rsinput/work/mcu/out/rsinput.ko ultra:/tmp/rsinput-mcu-update.ko
```

```
echo "=== on the Ultra: stage the image (expect 5da3392ad22e6f2c0094eb44e4c5781a06f52c9fc9b30317cd36664272f6ea42) and the module (expect ac73c0ab86fdb8cf32d76e3a6acc262a8871b31bcf6ab4b329c4c3adc12d9cca) ==="
sudo install -m 0644 /tmp/odin3-mod-recovery-txdma-link-i2cdelay5-loopidle.bin /var/opt/odin3-mcu-update/rsinput-mcu-update.bin
sha256sum /var/opt/odin3-mcu-update/rsinput-mcu-update.bin
sudo install -m 0644 /tmp/rsinput-mcu-update.ko /var/opt/odin3-mcu-update/rsinput.ko
modinfo -F vermagic /var/opt/odin3-mcu-update/rsinput.ko
sha256sum /var/opt/odin3-mcu-update/rsinput.ko
uname -r
echo "=== firmware search path and test module ==="
echo -n /var/opt/odin3-mcu-update | sudo tee /sys/module/firmware_class/parameters/path
sudo rmmod rsinput
sudo insmod /var/opt/odin3-mcu-update/rsinput.ko $(cat /var/lib/rsinput-gyro/module.args) mcu_update=1
echo "=== bootloader, flash, probe ==="
echo enter_bootloader | sudo tee /sys/bus/serial/devices/serial1-0/mcu_update
echo flash | sudo tee /sys/bus/serial/devices/serial1-0/mcu_update
echo probe | sudo tee /sys/bus/serial/devices/serial1-0/mcu_update
sudo cat /sys/bus/serial/devices/serial1-0/mcu_update
echo "=== reload with link_baud=1000000 and measure the report rate (each read takes 1 s) ==="
sudo rmmod rsinput
sudo insmod /var/opt/odin3-mcu-update/rsinput.ko $(cat /var/lib/rsinput-gyro/module.args) mcu_update=1 link_baud=1000000
sleep 3
sudo dmesg | grep -E "mcu link|link speed|link back|baud|Checksum" | tail -n 20
for i in 1 2 3 4 5; do cat /sys/bus/serial/devices/serial1-0/report_rate; done
```

9. Diagnostic images (section Diagnostic images), 4d-diag, then 4g-diag, then back to 4d, all at link_baud=1000000 with the module of patch 1328 (ba612028). Each image gives 3 report_rate reads and 3 mcu_status lines 1 s apart (the first mcu_status only opens the window, its line covers the time since boot). The counters show where the time per report goes, read_us (stick read), tx_wait_us (idle waits), the polls per acknowledge stage (if a sensor that is not ready leaves its acknowledge out, the stock loop polls up to 250 times, inference) and debug_chars (each about 87 us at 115200). report_rate of the diag images should be within a few per second of 4d (924 to 960/s) and 4g (623 to 625/s). Check the sticks at rest in evtest as in step 4 on each image. The logs are ~/odin3-diag-4d.txt, ~/odin3-diag-4g.txt and ~/odin3-diag-4d-back.txt.

```
echo "=== copy the images and the test module to the Ultra ==="
scp mod/out/odin3-mod-recovery-txdma-link-i2cdelay5-diag.bin ultra:/tmp/odin3-mod-recovery-txdma-link-i2cdelay5-diag.bin
scp mod/out/odin3-mod-recovery-txdma-link-i2cdelay5-loopidle-diag.bin ultra:/tmp/odin3-mod-recovery-txdma-link-i2cdelay5-loopidle-diag.bin
scp mod/out/odin3-mod-recovery-txdma-link-i2cdelay5.bin ultra:/tmp/odin3-mod-recovery-txdma-link-i2cdelay5.bin
scp armada-rsinput/work/mcu/out/rsinput.ko ultra:/tmp/rsinput-mcu-update.ko
```

```
echo "=== on the Ultra: stage the module (expect ba612028ddd04c855f635f0c962529eb557eb5c08b470a23dca99ca0e95ccc0b) ==="
sudo install -m 0644 /tmp/rsinput-mcu-update.ko /var/opt/odin3-mcu-update/rsinput.ko
modinfo -F vermagic /var/opt/odin3-mcu-update/rsinput.ko
sha256sum /var/opt/odin3-mcu-update/rsinput.ko
uname -r
echo "=== firmware search path and test module ==="
echo -n /var/opt/odin3-mcu-update | sudo tee /sys/module/firmware_class/parameters/path
sudo rmmod rsinput
sudo insmod /var/opt/odin3-mcu-update/rsinput.ko $(cat /var/lib/rsinput-gyro/module.args) mcu_update=1
```

```
echo "=== on the Ultra: stage 4d (expect dcd2fbc47eb0025bf5827296768aef3108018946572da65c8ff22d7f75aa12da) ==="
sudo install -m 0644 /tmp/odin3-mod-recovery-txdma-link-i2cdelay5-diag.bin /var/opt/odin3-mcu-update/rsinput-mcu-update.bin
sha256sum /var/opt/odin3-mcu-update/rsinput-mcu-update.bin
echo "=== bootloader, flash, probe ==="
echo enter_bootloader | sudo tee /sys/bus/serial/devices/serial1-0/mcu_update
echo flash | sudo tee /sys/bus/serial/devices/serial1-0/mcu_update
echo probe | sudo tee /sys/bus/serial/devices/serial1-0/mcu_update
sudo cat /sys/bus/serial/devices/serial1-0/mcu_update
echo "=== reload with link_baud=1000000 ==="
sudo rmmod rsinput
sudo insmod /var/opt/odin3-mcu-update/rsinput.ko $(cat /var/lib/rsinput-gyro/module.args) mcu_update=1 link_baud=1000000
sleep 3
sudo dmesg | grep -E "mcu link|link speed|link back|baud|Checksum" | tail -n 20 | tee ~/odin3-diag-4d.txt
echo "=== report rate 3 times (each read takes 1 s) ==="
for i in 1 2 3; do cat /sys/bus/serial/devices/serial1-0/report_rate; done | tee -a ~/odin3-diag-4d.txt
echo "=== mcu_status: one read to open the window, then 3 reads 1 s apart ==="
echo mcu_status | sudo tee /sys/bus/serial/devices/serial1-0/mcu_update
for i in 1 2 3; do sleep 1; echo mcu_status | sudo tee /sys/bus/serial/devices/serial1-0/mcu_update; done
sudo dmesg | grep "mcu_status:" | tail -n 4 | tee -a ~/odin3-diag-4d.txt
```

```
echo "=== on the Ultra: stage 4g (expect 6503803f1a1b1d5e7db54d5429cdd55ee5c21fa0d5ccf86ecee9fd4c84035e19) ==="
sudo install -m 0644 /tmp/odin3-mod-recovery-txdma-link-i2cdelay5-loopidle-diag.bin /var/opt/odin3-mcu-update/rsinput-mcu-update.bin
sha256sum /var/opt/odin3-mcu-update/rsinput-mcu-update.bin
echo "=== bootloader, flash, probe ==="
echo enter_bootloader | sudo tee /sys/bus/serial/devices/serial1-0/mcu_update
echo flash | sudo tee /sys/bus/serial/devices/serial1-0/mcu_update
echo probe | sudo tee /sys/bus/serial/devices/serial1-0/mcu_update
sudo cat /sys/bus/serial/devices/serial1-0/mcu_update
echo "=== reload with link_baud=1000000 ==="
sudo rmmod rsinput
sudo insmod /var/opt/odin3-mcu-update/rsinput.ko $(cat /var/lib/rsinput-gyro/module.args) mcu_update=1 link_baud=1000000
sleep 3
sudo dmesg | grep -E "mcu link|link speed|link back|baud|Checksum" | tail -n 20 | tee ~/odin3-diag-4g.txt
echo "=== report rate 3 times (each read takes 1 s) ==="
for i in 1 2 3; do cat /sys/bus/serial/devices/serial1-0/report_rate; done | tee -a ~/odin3-diag-4g.txt
echo "=== mcu_status: one read to open the window, then 3 reads 1 s apart ==="
echo mcu_status | sudo tee /sys/bus/serial/devices/serial1-0/mcu_update
for i in 1 2 3; do sleep 1; echo mcu_status | sudo tee /sys/bus/serial/devices/serial1-0/mcu_update; done
sudo dmesg | grep "mcu_status:" | tail -n 4 | tee -a ~/odin3-diag-4g.txt
```

```
echo "=== on the Ultra: stage 4d-back (expect 040ccbcf99e7194836c7869de3b6d51dce45cd7da68c94d02f66289bac5ad208) ==="
sudo install -m 0644 /tmp/odin3-mod-recovery-txdma-link-i2cdelay5.bin /var/opt/odin3-mcu-update/rsinput-mcu-update.bin
sha256sum /var/opt/odin3-mcu-update/rsinput-mcu-update.bin
echo "=== bootloader, flash, probe ==="
echo enter_bootloader | sudo tee /sys/bus/serial/devices/serial1-0/mcu_update
echo flash | sudo tee /sys/bus/serial/devices/serial1-0/mcu_update
echo probe | sudo tee /sys/bus/serial/devices/serial1-0/mcu_update
sudo cat /sys/bus/serial/devices/serial1-0/mcu_update
echo "=== reload with link_baud=1000000 ==="
sudo rmmod rsinput
sudo insmod /var/opt/odin3-mcu-update/rsinput.ko $(cat /var/lib/rsinput-gyro/module.args) mcu_update=1 link_baud=1000000
sleep 3
sudo dmesg | grep -E "mcu link|link speed|link back|baud|Checksum" | tail -n 20 | tee ~/odin3-diag-4d-back.txt
echo "=== report rate 3 times (each read takes 1 s) ==="
for i in 1 2 3; do cat /sys/bus/serial/devices/serial1-0/report_rate; done | tee -a ~/odin3-diag-4d-back.txt
echo "=== mcu_status: one read to open the window, then 3 reads 1 s apart ==="
echo mcu_status | sudo tee /sys/bus/serial/devices/serial1-0/mcu_update
for i in 1 2 3; do sleep 1; echo mcu_status | sudo tee /sys/bus/serial/devices/serial1-0/mcu_update; done
sudo dmesg | grep "mcu_status:" | tail -n 4 | tee -a ~/odin3-diag-4d-back.txt
```

The last block puts 4d back (040ccbcf). Its mcu_status lines have no counters, and its report_rate reads compare the new module with the earlier 4d run.

10. Step 4i (section Step 4i), then 4i-diag, then back to 4i, all at link_baud=1000000 with the module of patch 1328 (ba612028, staged in step 9). Prediction for 4i about 1190/s (1160 to 1210/s), 4i-diag roughly 900 to 1000/s with printf about 2 and debug_chars about 31 per second and read_fails still about 10 %. Check the sticks at rest in evtest as in step 4 on each image (same values as 4d). The logs are ~/odin3-4i.txt, ~/odin3-4i-diag.txt and ~/odin3-4i-back.txt.

```
echo "=== copy the images to the Ultra ==="
scp mod/out/odin3-mod-recovery-txdma-link-i2cdelay5-quieti2c.bin ultra:/tmp/odin3-mod-recovery-txdma-link-i2cdelay5-quieti2c.bin
scp mod/out/odin3-mod-recovery-txdma-link-i2cdelay5-quieti2c-diag.bin ultra:/tmp/odin3-mod-recovery-txdma-link-i2cdelay5-quieti2c-diag.bin
```

```
echo "=== on the Ultra: test module of step 9 (expect ba612028ddd04c855f635f0c962529eb557eb5c08b470a23dca99ca0e95ccc0b) ==="
sha256sum /var/opt/odin3-mcu-update/rsinput.ko
echo -n /var/opt/odin3-mcu-update | sudo tee /sys/module/firmware_class/parameters/path
sudo rmmod rsinput
sudo insmod /var/opt/odin3-mcu-update/rsinput.ko $(cat /var/lib/rsinput-gyro/module.args) mcu_update=1
```

```
echo "=== on the Ultra: stage 4i (expect 123d31bf232b0b0b0f3e0f5f937a130f01e578a30562309a086f48fc2eda6ea9) ==="
sudo install -m 0644 /tmp/odin3-mod-recovery-txdma-link-i2cdelay5-quieti2c.bin /var/opt/odin3-mcu-update/rsinput-mcu-update.bin
sha256sum /var/opt/odin3-mcu-update/rsinput-mcu-update.bin
echo "=== bootloader, flash, probe ==="
echo enter_bootloader | sudo tee /sys/bus/serial/devices/serial1-0/mcu_update
echo flash | sudo tee /sys/bus/serial/devices/serial1-0/mcu_update
echo probe | sudo tee /sys/bus/serial/devices/serial1-0/mcu_update
sudo cat /sys/bus/serial/devices/serial1-0/mcu_update
echo "=== reload with link_baud=1000000 ==="
sudo rmmod rsinput
sudo insmod /var/opt/odin3-mcu-update/rsinput.ko $(cat /var/lib/rsinput-gyro/module.args) mcu_update=1 link_baud=1000000
sleep 3
sudo dmesg | grep -E "mcu link|link speed|link back|baud|Checksum" | tail -n 20 | tee ~/odin3-4i.txt
echo "=== report rate 3 times (each read takes 1 s) ==="
for i in 1 2 3; do cat /sys/bus/serial/devices/serial1-0/report_rate; done | tee -a ~/odin3-4i.txt
```

```
echo "=== on the Ultra: stage 4i-diag (expect 3a9cda0133c88be63a9cf453bc340c5eb75ebbfa3f018cd855bb20e18cd19b37) ==="
sudo install -m 0644 /tmp/odin3-mod-recovery-txdma-link-i2cdelay5-quieti2c-diag.bin /var/opt/odin3-mcu-update/rsinput-mcu-update.bin
sha256sum /var/opt/odin3-mcu-update/rsinput-mcu-update.bin
echo "=== bootloader, flash, probe ==="
echo enter_bootloader | sudo tee /sys/bus/serial/devices/serial1-0/mcu_update
echo flash | sudo tee /sys/bus/serial/devices/serial1-0/mcu_update
echo probe | sudo tee /sys/bus/serial/devices/serial1-0/mcu_update
sudo cat /sys/bus/serial/devices/serial1-0/mcu_update
echo "=== reload with link_baud=1000000 ==="
sudo rmmod rsinput
sudo insmod /var/opt/odin3-mcu-update/rsinput.ko $(cat /var/lib/rsinput-gyro/module.args) mcu_update=1 link_baud=1000000
sleep 3
sudo dmesg | grep -E "mcu link|link speed|link back|baud|Checksum" | tail -n 20 | tee ~/odin3-4i-diag.txt
echo "=== report rate 3 times (each read takes 1 s) ==="
for i in 1 2 3; do cat /sys/bus/serial/devices/serial1-0/report_rate; done | tee -a ~/odin3-4i-diag.txt
echo "=== mcu_status: one read to open the window, then 3 reads 1 s apart ==="
echo mcu_status | sudo tee /sys/bus/serial/devices/serial1-0/mcu_update
for i in 1 2 3; do sleep 1; echo mcu_status | sudo tee /sys/bus/serial/devices/serial1-0/mcu_update; done
sudo dmesg | grep "mcu_status:" | tail -n 4 | tee -a ~/odin3-4i-diag.txt
```

```
echo "=== on the Ultra: stage 4i-back (expect 123d31bf232b0b0b0f3e0f5f937a130f01e578a30562309a086f48fc2eda6ea9) ==="
sudo install -m 0644 /tmp/odin3-mod-recovery-txdma-link-i2cdelay5-quieti2c.bin /var/opt/odin3-mcu-update/rsinput-mcu-update.bin
sha256sum /var/opt/odin3-mcu-update/rsinput-mcu-update.bin
echo "=== bootloader, flash, probe ==="
echo enter_bootloader | sudo tee /sys/bus/serial/devices/serial1-0/mcu_update
echo flash | sudo tee /sys/bus/serial/devices/serial1-0/mcu_update
echo probe | sudo tee /sys/bus/serial/devices/serial1-0/mcu_update
sudo cat /sys/bus/serial/devices/serial1-0/mcu_update
echo "=== reload with link_baud=1000000 ==="
sudo rmmod rsinput
sudo insmod /var/opt/odin3-mcu-update/rsinput.ko $(cat /var/lib/rsinput-gyro/module.args) mcu_update=1 link_baud=1000000
sleep 3
sudo dmesg | grep -E "mcu link|link speed|link back|baud|Checksum" | tail -n 20 | tee ~/odin3-4i-back.txt
echo "=== report rate 3 times (each read takes 1 s) ==="
for i in 1 2 3; do cat /sys/bus/serial/devices/serial1-0/report_rate; done | tee -a ~/odin3-4i-back.txt
```

The last block leaves 4i on the Ultra. If any image reads wrong sticks, put 4d back as in the last block of step 9.

11. Change 7 (section Change 7), then its diag image, then back to change 7, all at link_baud=1000000 with the module of patch 1328 (ba612028, staged in step 9). Prediction 2400 to 3000 reports/s (about 2775), the diag image about 10 to 20 % lower, its mcu_status about 783 complete reads per second ((reads - read_fails) / window) and tx_waits equal to the reports. Check the sticks at rest in evtest on each image (near the 4i values LX -11, LY -219, RX -50, RY 217, never 257 or 1025), full travel, no jumps. If a stick reads wrong, put 4i back as in the last block of step 10. The logs are ~/odin3-7.txt, ~/odin3-7-diag.txt and ~/odin3-7-back.txt.

```
echo "=== copy the images to the Ultra ==="
scp mod/out/odin3-mod-recovery-txdma-link-i2cdelay5-quieti2c-stickasync.bin ultra:/tmp/odin3-mod-recovery-txdma-link-i2cdelay5-quieti2c-stickasync.bin
scp mod/out/odin3-mod-recovery-txdma-link-i2cdelay5-quieti2c-stickasync-diag.bin ultra:/tmp/odin3-mod-recovery-txdma-link-i2cdelay5-quieti2c-stickasync-diag.bin
```

```
echo "=== on the Ultra: test module of step 9 (expect ba612028ddd04c855f635f0c962529eb557eb5c08b470a23dca99ca0e95ccc0b) ==="
sha256sum /var/opt/odin3-mcu-update/rsinput.ko
echo -n /var/opt/odin3-mcu-update | sudo tee /sys/module/firmware_class/parameters/path
sudo rmmod rsinput
sudo insmod /var/opt/odin3-mcu-update/rsinput.ko $(cat /var/lib/rsinput-gyro/module.args) mcu_update=1
```

```
echo "=== on the Ultra: stage change 7 (expect e8f99940e37f5ff3a9fe7a8a51e18d0c37c5b827660f72edf981b087769d7261) ==="
sudo install -m 0644 /tmp/odin3-mod-recovery-txdma-link-i2cdelay5-quieti2c-stickasync.bin /var/opt/odin3-mcu-update/rsinput-mcu-update.bin
sha256sum /var/opt/odin3-mcu-update/rsinput-mcu-update.bin
echo "=== bootloader, flash, probe ==="
echo enter_bootloader | sudo tee /sys/bus/serial/devices/serial1-0/mcu_update
echo flash | sudo tee /sys/bus/serial/devices/serial1-0/mcu_update
echo probe | sudo tee /sys/bus/serial/devices/serial1-0/mcu_update
sudo cat /sys/bus/serial/devices/serial1-0/mcu_update
echo "=== reload with link_baud=1000000 ==="
sudo rmmod rsinput
sudo insmod /var/opt/odin3-mcu-update/rsinput.ko $(cat /var/lib/rsinput-gyro/module.args) mcu_update=1 link_baud=1000000
sleep 3
sudo dmesg | grep -E "mcu link|link speed|link back|baud|Checksum" | tail -n 20 | tee ~/odin3-7.txt
echo "=== report rate 3 times (each read takes 1 s) ==="
for i in 1 2 3; do cat /sys/bus/serial/devices/serial1-0/report_rate; done | tee -a ~/odin3-7.txt
```

```
echo "=== on the Ultra: stage change 7 diag (expect 420bf4801a75621d3dfcff708fac042917e0a5a80c5dd1e4f583abf4615ac38f) ==="
sudo install -m 0644 /tmp/odin3-mod-recovery-txdma-link-i2cdelay5-quieti2c-stickasync-diag.bin /var/opt/odin3-mcu-update/rsinput-mcu-update.bin
sha256sum /var/opt/odin3-mcu-update/rsinput-mcu-update.bin
echo "=== bootloader, flash, probe ==="
echo enter_bootloader | sudo tee /sys/bus/serial/devices/serial1-0/mcu_update
echo flash | sudo tee /sys/bus/serial/devices/serial1-0/mcu_update
echo probe | sudo tee /sys/bus/serial/devices/serial1-0/mcu_update
sudo cat /sys/bus/serial/devices/serial1-0/mcu_update
echo "=== reload with link_baud=1000000 ==="
sudo rmmod rsinput
sudo insmod /var/opt/odin3-mcu-update/rsinput.ko $(cat /var/lib/rsinput-gyro/module.args) mcu_update=1 link_baud=1000000
sleep 3
sudo dmesg | grep -E "mcu link|link speed|link back|baud|Checksum" | tail -n 20 | tee ~/odin3-7-diag.txt
echo "=== report rate 3 times (each read takes 1 s) ==="
for i in 1 2 3; do cat /sys/bus/serial/devices/serial1-0/report_rate; done | tee -a ~/odin3-7-diag.txt
echo "=== mcu_status: one read to open the window, then 3 reads 1 s apart ==="
echo mcu_status | sudo tee /sys/bus/serial/devices/serial1-0/mcu_update
for i in 1 2 3; do sleep 1; echo mcu_status | sudo tee /sys/bus/serial/devices/serial1-0/mcu_update; done
sudo dmesg | grep "mcu_status:" | tail -n 4 | tee -a ~/odin3-7-diag.txt
```

```
echo "=== on the Ultra: stage change 7 back (expect e8f99940e37f5ff3a9fe7a8a51e18d0c37c5b827660f72edf981b087769d7261) ==="
sudo install -m 0644 /tmp/odin3-mod-recovery-txdma-link-i2cdelay5-quieti2c-stickasync.bin /var/opt/odin3-mcu-update/rsinput-mcu-update.bin
sha256sum /var/opt/odin3-mcu-update/rsinput-mcu-update.bin
echo "=== bootloader, flash, probe ==="
echo enter_bootloader | sudo tee /sys/bus/serial/devices/serial1-0/mcu_update
echo flash | sudo tee /sys/bus/serial/devices/serial1-0/mcu_update
echo probe | sudo tee /sys/bus/serial/devices/serial1-0/mcu_update
sudo cat /sys/bus/serial/devices/serial1-0/mcu_update
echo "=== reload with link_baud=1000000 ==="
sudo rmmod rsinput
sudo insmod /var/opt/odin3-mcu-update/rsinput.ko $(cat /var/lib/rsinput-gyro/module.args) mcu_update=1 link_baud=1000000
sleep 3
sudo dmesg | grep -E "mcu link|link speed|link back|baud|Checksum" | tail -n 20 | tee ~/odin3-7-back.txt
echo "=== report rate 3 times (each read takes 1 s) ==="
for i in 1 2 3; do cat /sys/bus/serial/devices/serial1-0/report_rate; done | tee -a ~/odin3-7-back.txt
```

The last block leaves change 7 on the Ultra.

Step 11 sent ghost keys and was reverted to 4i-q (section Change 7, Ghost keys).

12. Fixed change 7 (0d190100, at most one report per ms), with the release module that has mcu_update, link_baud and report_rate (module.args already holds link_baud=1000000). Prediction about 1000 reports/s, 0 key and 0 axis events in 60 s idle, sticks at rest as on 4i-q. At the first key event put 4i-q (2995ca1d) back the same way. The log is ~/odin3-7b.txt.

```
echo "=== copy the image to the Ultra ==="
scp mod/out/odin3-mod-recovery-txdma-link-i2cdelay5-quieti2c-stickasync.bin ultra:/tmp/odin3-mod-recovery-txdma-link-i2cdelay5-quieti2c-stickasync.bin
```

```
echo "=== on the Ultra: stage fixed change 7 (expect 0d190100c78b96c744b4f67371beebf39678009ab070a8f420f6ceb7e8ea4f31) ==="
sudo install -m 0644 /tmp/odin3-mod-recovery-txdma-link-i2cdelay5-quieti2c-stickasync.bin /var/opt/odin3-mcu-update/rsinput-mcu-update.bin
sha256sum /var/opt/odin3-mcu-update/rsinput-mcu-update.bin
echo -n /var/opt/odin3-mcu-update | sudo tee /sys/module/firmware_class/parameters/path
sudo rmmod rsinput
sudo insmod /var/lib/rsinput-gyro/rsinput.ko $(cat /var/lib/rsinput-gyro/module.args) mcu_update=1
echo "=== bootloader, flash, probe ==="
echo enter_bootloader | sudo tee /sys/bus/serial/devices/serial1-0/mcu_update
echo flash | sudo tee /sys/bus/serial/devices/serial1-0/mcu_update
echo probe | sudo tee /sys/bus/serial/devices/serial1-0/mcu_update
sudo cat /sys/bus/serial/devices/serial1-0/mcu_update
echo "=== reload, link at 1000000 from module.args, calibration ==="
sudo rmmod rsinput
sudo insmod /var/lib/rsinput-gyro/rsinput.ko $(cat /var/lib/rsinput-gyro/module.args) mcu_update=1
sudo systemctl restart armada-input-calibration.service
sleep 3
sudo dmesg | grep -E "mcu link at|link back to|Checksum" | tail -n 5 | tee ~/odin3-7b.txt
echo "=== 60 s idle, nobody touches the device: key events, then axis events ==="
DEV=/dev/input/$(grep -l "rsinput-gamepad/input0" /sys/class/input/event*/device/phys | head -n 1 | cut -d/ -f5)
sudo timeout 60 evtest $DEV > /tmp/odin3-7b-idle.txt
grep -c "type 1 (EV_KEY)" /tmp/odin3-7b-idle.txt | tee -a ~/odin3-7b.txt
grep -c "type 3 (EV_ABS)" /tmp/odin3-7b-idle.txt | tee -a ~/odin3-7b.txt
echo "=== report rate 3 times (each read takes 1 s) ==="
for i in 1 2 3; do cat /sys/bus/serial/devices/serial1-0/report_rate; done | tee -a ~/odin3-7b.txt
echo "=== sticks at rest ==="
sudo timeout 2 evtest $DEV | grep -A1 -E "\((ABS_X|ABS_Y|ABS_RX|ABS_RY)\)" | grep Value | tee -a ~/odin3-7b.txt
```

13. Change 8 uncapped with the report CRC (fcd85fdb), with the test module of armada-rsinput patch 1329 (frame_check=1, sha256 782a12c06702dd0a106b33df0205bc5dbd6291dd216bb293f77fe70cbe897baa, Armada f5af3abd). Prediction about 3300 reports/s, the dmesg line "mcu link at 1000000 baud, reports with CRC", 0 key and 0 axis events in 60 s idle, a rising "frame rejected" count, sticks at rest as on 4i-q. At the first key event flash 4i-q (2995ca1d) with the last block. Without frame_check the image stays at one report per ms. The log is ~/odin3-8.txt.

```
echo "=== copy the module and both images to the Ultra ==="
scp armada-rsinput/work/mcu/out/rsinput-1329.ko ultra:/tmp/rsinput-1329.ko
scp mod/out/odin3-mod-recovery-txdma-link-i2cdelay5-quieti2c-stickasync-crc.bin ultra:/tmp/odin3-mod-crc.bin
scp mod/out/odin3-mod-recovery-txdma-link-i2cdelay5-quieti2c-linkquiet.bin ultra:/tmp/odin3-mod-4iq.bin
```

```
echo "=== on the Ultra: stage (expect 782a12c0..., fcd85fdb..., 2995ca1d...) ==="
mkdir -p ~/odin3-stage
install -m 0644 /tmp/rsinput-1329.ko ~/odin3-stage/rsinput-1329.ko
sha256sum ~/odin3-stage/rsinput-1329.ko /tmp/odin3-mod-crc.bin /tmp/odin3-mod-4iq.bin
modinfo -F vermagic ~/odin3-stage/rsinput-1329.ko
uname -r
sudo install -m 0644 /tmp/odin3-mod-crc.bin /var/opt/odin3-mcu-update/rsinput-mcu-update.bin
echo -n /var/opt/odin3-mcu-update | sudo tee /sys/module/firmware_class/parameters/path
sudo rmmod rsinput
sudo insmod ~/odin3-stage/rsinput-1329.ko $(cat /var/lib/rsinput-gyro/module.args) mcu_update=1 frame_check=1
echo "=== bootloader, flash, probe ==="
echo enter_bootloader | sudo tee /sys/bus/serial/devices/serial1-0/mcu_update
echo flash | sudo tee /sys/bus/serial/devices/serial1-0/mcu_update
echo probe | sudo tee /sys/bus/serial/devices/serial1-0/mcu_update
sudo cat /sys/bus/serial/devices/serial1-0/mcu_update
echo "=== reload with frame_check, link at 1000000 from module.args, calibration ==="
sudo rmmod rsinput
sudo insmod ~/odin3-stage/rsinput-1329.ko $(cat /var/lib/rsinput-gyro/module.args) mcu_update=1 frame_check=1
sudo systemctl restart armada-input-calibration.service
sleep 3
sudo dmesg | grep -E "mcu link at|link back to|frame rejected|Checksum" | tail -n 5 | tee ~/odin3-8.txt
echo "=== 60 s idle, nobody touches the device: key events, then axis events ==="
DEV=/dev/input/$(grep -l "rsinput-gamepad/input0" /sys/class/input/event*/device/phys | head -n 1 | cut -d/ -f5)
sudo timeout 60 evtest $DEV > /tmp/odin3-8-idle.txt
grep -c "type 1 (EV_KEY)" /tmp/odin3-8-idle.txt | tee -a ~/odin3-8.txt
grep -c "type 3 (EV_ABS)" /tmp/odin3-8-idle.txt | tee -a ~/odin3-8.txt
echo "=== report rate 3 times (each read takes 1 s) ==="
for i in 1 2 3; do cat /sys/bus/serial/devices/serial1-0/report_rate; done | tee -a ~/odin3-8.txt
echo "=== sticks at rest ==="
sudo timeout 2 evtest $DEV | grep -A1 -E "\((ABS_X|ABS_Y|ABS_RX|ABS_RY)\)" | grep Value | tee -a ~/odin3-8.txt
echo "=== frame reject counter ==="
sudo dmesg | grep "frame rejected" | tail -n 1 | tee -a ~/odin3-8.txt
```

```
echo "=== on the Ultra, fallback: 4i-q back (expect 2995ca1dfdb258cc9828e03ce9c5a085f7c4eeda0ebfcb0ac673c887ae19818b) ==="
sudo install -m 0644 /tmp/odin3-mod-4iq.bin /var/opt/odin3-mcu-update/rsinput-mcu-update.bin
sha256sum /var/opt/odin3-mcu-update/rsinput-mcu-update.bin
echo enter_bootloader | sudo tee /sys/bus/serial/devices/serial1-0/mcu_update
echo flash | sudo tee /sys/bus/serial/devices/serial1-0/mcu_update
echo probe | sudo tee /sys/bus/serial/devices/serial1-0/mcu_update
sudo cat /sys/bus/serial/devices/serial1-0/mcu_update
sudo rmmod rsinput
sudo insmod /var/lib/rsinput-gyro/rsinput.ko $(cat /var/lib/rsinput-gyro/module.args) mcu_update=1
```

14. Link speed reliability over reloads, with the test module of armada-rsinput patch 1330 (sha256 d9ca08f3d44fe73504ff65b160f3315e5c39556ed756168d47b701af6c0cc8af, Armada f5af3abd, patches 1325 to 1330) on the step 8 image (fcd85fdb, no flash). module.args holds link_baud=1000000 frame_check=1. Ten back-to-back reloads, each waits up to 40 s for "mcu link at" or "link stays at". Prediction: every load ends on the fast link (10 of 10), most on the first request. Per load the line in ~/odin3-reload.txt gives the unanswered requests, the GET_VERSION replies at 115200 (0: the MCU was still at 1000000, 1: at 115200), the late replies and the result. The full kernel log of each load (with the byte log of the link step through dyndbg) is ~/odin3-reload-N.log, boot_count before and after is in ~/odin3-reload.txt (a rise means the MCU reset during the reloads). Then 60 s idle, 0 key and 0 axis events.

```
echo "=== copy the module to the Ultra ==="
scp armada-rsinput/work/mcu/out/rsinput-1330.ko ultra:/tmp/rsinput-1330.ko
```

```
echo "=== on the Ultra: stage (expect d9ca08f3...) ==="
mkdir -p ~/odin3-stage
install -m 0644 /tmp/rsinput-1330.ko ~/odin3-stage/rsinput-1330.ko
sha256sum ~/odin3-stage/rsinput-1330.ko
modinfo -F vermagic ~/odin3-stage/rsinput-1330.ko
uname -r
grep -oE "link_baud=[0-9]+|frame_check=[0-9YN]+" /var/lib/rsinput-gyro/module.args
echo "=== boot_count before ==="
sudo rmmod rsinput
sudo insmod ~/odin3-stage/rsinput-1330.ko $(cat /var/lib/rsinput-gyro/module.args) mcu_update=1
sleep 40
echo mcu_status | sudo tee /sys/bus/serial/devices/serial1-0/mcu_update
sudo cat /sys/bus/serial/devices/serial1-0/mcu_update | grep boot_count | tee ~/odin3-reload.txt
echo "=== 10 back-to-back reloads ==="
for i in $(seq 1 10); do
  sudo rmmod rsinput
  echo "odin3-reload $i" | sudo tee /dev/kmsg > /dev/null
  sudo insmod ~/odin3-stage/rsinput-1330.ko $(cat /var/lib/rsinput-gyro/module.args) mcu_update=1 dyndbg=+p
  for s in $(seq 1 40); do
    sudo dmesg | sed -n "/odin3-reload $i\$/,\$p" | grep -qE "mcu link at|link stays at" && break
    sleep 1
  done
  sudo dmesg | sed -n "/odin3-reload $i\$/,\$p" > ~/odin3-reload-$i.log
  echo "load $i after $s s: $(grep -c 'does not answer' ~/odin3-reload-$i.log) unanswered, $(grep -c 'MCU Version' ~/odin3-reload-$i.log) GET_VERSION replies, $(grep -c 'sub-command: 0xf1' ~/odin3-reload-$i.log) late replies, $(grep -oE 'mcu link at .*|link stays at .*|no answer at .*' ~/odin3-reload-$i.log | tail -n 1), $(cat /sys/bus/serial/devices/serial1-0/report_rate) reports/s" | tee -a ~/odin3-reload.txt
done
echo "=== boot_count after, fast-link loads ==="
echo mcu_status | sudo tee /sys/bus/serial/devices/serial1-0/mcu_update
sudo cat /sys/bus/serial/devices/serial1-0/mcu_update | grep boot_count | tee -a ~/odin3-reload.txt
grep -c "mcu link at 1000000" ~/odin3-reload.txt | tee -a ~/odin3-reload.txt
echo "=== 60 s idle, nobody touches the device: key events, then axis events ==="
DEV=/dev/input/$(grep -l "rsinput-gamepad/input0" /sys/class/input/event*/device/phys | head -n 1 | cut -d/ -f5)
sudo timeout 60 evtest $DEV > /tmp/odin3-reload-idle.txt
grep -c "type 1 (EV_KEY)" /tmp/odin3-reload-idle.txt | tee -a ~/odin3-reload.txt
grep -c "type 3 (EV_ABS)" /tmp/odin3-reload-idle.txt | tee -a ~/odin3-reload.txt
```

```
echo "=== on the Ultra: the release module back ==="
sudo rmmod rsinput
sudo modprobe rsinput
sudo rm -f /run/rsinput-gyro.loaded
sudo /var/lib/rsinput-gyro/swap.sh test
sudo systemctl start rsinput-gyro-retry.timer
```

15. Change 8 with the 1 ms floor kept (crc-cap, 48ab5985), with the test module of armada-rsinput patch 1331 (sha256 5f39d49c18d45b2c22b9db14ecde7ddc743dc9400478c6a0912d29b7f66b96be, Armada f5af3abd, patches 1325 to 1331). Flash with the module loaded without link_baud and frame_check, then reload with link_baud=1000000 frame_check=1. Prediction the dmesg line "mcu link at 1000000 baud, reports with CRC", about 1000 reports/s, 0 key and 0 axis events in 60 s idle, no "frame rejected" line, sticks at rest as on 4i-q. At the first key event flash 4i-q (2995ca1d) with the last block of step 13. The log is ~/odin3-crc-cap.txt.

```
echo "=== copy the module and the image to the Ultra ==="
scp armada-rsinput/work/mcu/out/rsinput-1331.ko ultra:/tmp/rsinput-1331.ko
scp mod/out/odin3-mod-recovery-txdma-link-i2cdelay5-quieti2c-stickasync-crc-cap.bin ultra:/tmp/odin3-mod-crc-cap.bin
```

```
echo "=== on the Ultra: stage (expect 5f39d49c..., 48ab5985...) ==="
mkdir -p ~/odin3-stage
install -m 0644 /tmp/rsinput-1331.ko ~/odin3-stage/rsinput-1331.ko
sha256sum ~/odin3-stage/rsinput-1331.ko /tmp/odin3-mod-crc-cap.bin
modinfo -F vermagic ~/odin3-stage/rsinput-1331.ko
uname -r
sudo install -m 0644 /tmp/odin3-mod-crc-cap.bin /var/opt/odin3-mcu-update/rsinput-mcu-update.bin
echo -n /var/opt/odin3-mcu-update | sudo tee /sys/module/firmware_class/parameters/path
echo "=== load without link_baud and frame_check ==="
ARGS=$(sed -E 's/(link_baud|frame_check)=[^ ]*//g' /var/lib/rsinput-gyro/module.args)
sudo rmmod rsinput
sudo insmod ~/odin3-stage/rsinput-1331.ko $ARGS mcu_update=1
echo "=== bootloader, flash, probe ==="
echo enter_bootloader | sudo tee /sys/bus/serial/devices/serial1-0/mcu_update
echo flash | sudo tee /sys/bus/serial/devices/serial1-0/mcu_update
echo probe | sudo tee /sys/bus/serial/devices/serial1-0/mcu_update
sudo cat /sys/bus/serial/devices/serial1-0/mcu_update
echo "=== reload with link_baud=1000000 frame_check=1, calibration ==="
sudo rmmod rsinput
sudo insmod ~/odin3-stage/rsinput-1331.ko $ARGS mcu_update=1 link_baud=1000000 frame_check=1
sudo systemctl restart armada-input-calibration.service
sleep 3
sudo dmesg | grep -E "mcu link at|link back to|frame rejected|Checksum" | tail -n 5 | tee ~/odin3-crc-cap.txt
echo "=== report rate 3 times (each read takes 1 s) ==="
for i in 1 2 3; do cat /sys/bus/serial/devices/serial1-0/report_rate; done | tee -a ~/odin3-crc-cap.txt
echo "=== 60 s idle, nobody touches the device: key events, then axis events ==="
DEV=/dev/input/$(grep -l "rsinput-gamepad/input0" /sys/class/input/event*/device/phys | head -n 1 | cut -d/ -f5)
sudo timeout 60 evtest $DEV > /tmp/odin3-crc-cap-idle.txt
grep -c "type 1 (EV_KEY)" /tmp/odin3-crc-cap-idle.txt | tee -a ~/odin3-crc-cap.txt
grep -c "type 3 (EV_ABS)" /tmp/odin3-crc-cap-idle.txt | tee -a ~/odin3-crc-cap.txt
echo "=== sticks at rest, frame reject counter ==="
sudo timeout 2 evtest $DEV | grep -A1 -E "\((ABS_X|ABS_Y|ABS_RX|ABS_RY)\)" | grep Value | tee -a ~/odin3-crc-cap.txt
sudo dmesg | grep "frame rejected" | tail -n 1 | tee -a ~/odin3-crc-cap.txt
```

16. Change 9 on crc-cap (keyfast, 836a418c), with the test module of armada-rsinput patch 1331 (5f39d49c, staged in step 15). Flash with the module loaded without link_baud and frame_check, then reload with link_baud=1000000 frame_check=1. Prediction the dmesg line "mcu link at 1000000 baud, reports with CRC", about 1000 reports/s at rest (each key press and release adds one report), 0 key and 0 axis events in 60 s idle, no "frame rejected" line, sticks at rest as on 4i-q. Then a button test of 30 s. Press A 10 times and D-pad left 10 times, slow and fast taps mixed, nothing else. Expected in the count lines two keys, BTN_DPAD_LEFT and the A code (BTN_SOUTH, or BTN_EAST with a face button swap in the driver), each with 10 presses and 10 releases, no other key. More than 10 means a bounce passed, fewer a lost tap. At the first key event in the idle check flash crc-cap (48ab5985) with the block of step 15 or 4i-q (2995ca1d) with the last block of step 13. The log is ~/odin3-keyfast.txt.

```
echo "=== copy the image to the Ultra ==="
scp mod/out/odin3-mod-recovery-txdma-link-i2cdelay5-quieti2c-stickasync-crc-cap-keyfast.bin ultra:/tmp/odin3-mod-keyfast.bin
```

```
echo "=== on the Ultra: stage (expect 5f39d49c..., 836a418c...) ==="
sha256sum ~/odin3-stage/rsinput-1331.ko /tmp/odin3-mod-keyfast.bin
sudo install -m 0644 /tmp/odin3-mod-keyfast.bin /var/opt/odin3-mcu-update/rsinput-mcu-update.bin
echo -n /var/opt/odin3-mcu-update | sudo tee /sys/module/firmware_class/parameters/path
echo "=== load without link_baud and frame_check ==="
ARGS=$(sed -E 's/(link_baud|frame_check)=[^ ]*//g' /var/lib/rsinput-gyro/module.args)
sudo rmmod rsinput
sudo insmod ~/odin3-stage/rsinput-1331.ko $ARGS mcu_update=1
echo "=== bootloader, flash, probe ==="
echo enter_bootloader | sudo tee /sys/bus/serial/devices/serial1-0/mcu_update
echo flash | sudo tee /sys/bus/serial/devices/serial1-0/mcu_update
echo probe | sudo tee /sys/bus/serial/devices/serial1-0/mcu_update
sudo cat /sys/bus/serial/devices/serial1-0/mcu_update
echo "=== reload with link_baud=1000000 frame_check=1, calibration ==="
sudo rmmod rsinput
sudo insmod ~/odin3-stage/rsinput-1331.ko $ARGS mcu_update=1 link_baud=1000000 frame_check=1
sudo systemctl restart armada-input-calibration.service
sleep 3
sudo dmesg | grep -E "mcu link at|link back to|frame rejected|Checksum" | tail -n 5 | tee ~/odin3-keyfast.txt
echo "=== report rate 3 times (each read takes 1 s) ==="
for i in 1 2 3; do cat /sys/bus/serial/devices/serial1-0/report_rate; done | tee -a ~/odin3-keyfast.txt
echo "=== 60 s idle, nobody touches the device: key events, then axis events ==="
DEV=/dev/input/$(grep -l "rsinput-gamepad/input0" /sys/class/input/event*/device/phys | head -n 1 | cut -d/ -f5)
sudo timeout 60 evtest $DEV > /tmp/odin3-keyfast-idle.txt
grep -c "type 1 (EV_KEY)" /tmp/odin3-keyfast-idle.txt | tee -a ~/odin3-keyfast.txt
grep -c "type 3 (EV_ABS)" /tmp/odin3-keyfast-idle.txt | tee -a ~/odin3-keyfast.txt
echo "=== sticks at rest, frame reject counter ==="
sudo timeout 2 evtest $DEV | grep -A1 -E "\((ABS_X|ABS_Y|ABS_RX|ABS_RY)\)" | grep Value | tee -a ~/odin3-keyfast.txt
sudo dmesg | grep "frame rejected" | tail -n 1 | tee -a ~/odin3-keyfast.txt
echo "=== button test, 30 s from now: A 10 times, D-pad left 10 times, slow and fast ==="
sudo timeout 30 evtest $DEV > /tmp/odin3-keyfast-buttons.txt
echo "presses" | tee -a ~/odin3-keyfast.txt
grep "type 1 (EV_KEY)" /tmp/odin3-keyfast-buttons.txt | grep "value 1$" | sed -E 's/.*\((BTN_[A-Z_]+)\).*/\1/' | sort | uniq -c | tee -a ~/odin3-keyfast.txt
echo "releases" | tee -a ~/odin3-keyfast.txt
grep "type 1 (EV_KEY)" /tmp/odin3-keyfast-buttons.txt | grep "value 0$" | sed -E 's/.*\((BTN_[A-Z_]+)\).*/\1/' | sort | uniq -c | tee -a ~/odin3-keyfast.txt
sudo dmesg | grep "frame rejected" | tail -n 1 | tee -a ~/odin3-keyfast.txt
```

17. Change 10 on keyfast (adcirq, 15750978) on the Portal, where the fault was seen, with the test module of armada-rsinput patch 1331 (5f39d49c). Flash as in step 16, then 40 back-to-back reloads 6 s apart with link_baud=1000000 frame_check=1. Prediction "fast link on 40 of 40 loads", 0 "no answer" and 0 "does not answer" lines, about 1000 reports/s after each load. The fault came on 1 of 20 Portal loads with keyfast and about 0.3 % of loads in the model, so 40 clean loads are weak evidence on their own, the model result is the main evidence. At the first surprise flash keyfast (836a418c) with the block of step 16 or the factory image with the back-out. The log is ~/odin3-adcirq-reloads.txt.

```
echo "=== copy the image to the Portal ==="
scp mod/out/odin3-mod-recovery-txdma-link-i2cdelay5-quieti2c-stickasync-crc-cap-keyfast-adcirq.bin portal:/tmp/odin3-mod-adcirq.bin
```

```
echo "=== on the Portal: stage (expect 5f39d49c..., 15750978...) ==="
sha256sum ~/odin3-stage/rsinput-1331.ko /tmp/odin3-mod-adcirq.bin
sudo install -m 0644 /tmp/odin3-mod-adcirq.bin /var/opt/odin3-mcu-update/rsinput-mcu-update.bin
echo -n /var/opt/odin3-mcu-update | sudo tee /sys/module/firmware_class/parameters/path
echo "=== load without link_baud and frame_check ==="
ARGS=$(sed -E 's/(link_baud|frame_check)=[^ ]*//g' /var/lib/rsinput-gyro/module.args)
sudo rmmod rsinput
sudo insmod ~/odin3-stage/rsinput-1331.ko $ARGS mcu_update=1
echo "=== bootloader, flash, probe ==="
echo enter_bootloader | sudo tee /sys/bus/serial/devices/serial1-0/mcu_update
echo flash | sudo tee /sys/bus/serial/devices/serial1-0/mcu_update
echo probe | sudo tee /sys/bus/serial/devices/serial1-0/mcu_update
sudo cat /sys/bus/serial/devices/serial1-0/mcu_update
echo "=== 40 reloads with link_baud=1000000 frame_check=1, 6 s apart ==="
LOG=~/odin3-adcirq-reloads.txt
: > $LOG
FAST=0
for i in $(seq 1 40); do
  BEFORE=$(sudo dmesg | grep -c "mcu link at 1000000")
  sudo rmmod rsinput
  sudo insmod ~/odin3-stage/rsinput-1331.ko $ARGS mcu_update=1 link_baud=1000000 frame_check=1
  sleep 6
  NEW=$(( $(sudo dmesg | grep -c "mcu link at 1000000") - BEFORE ))
  [ "$NEW" -gt 0 ] && FAST=$((FAST + 1))
  echo "load $i fast_link_lines=$NEW rate=$(cat /sys/bus/serial/devices/serial1-0/report_rate)" | tee -a $LOG
done
echo "fast link on $FAST of 40 loads" | tee -a $LOG
echo "=== unanswered link lines and frame rejects since boot ==="
sudo dmesg | grep -E "no answer at|does not answer|frame rejected" | tail -n 20 | tee -a $LOG
echo "=== normal driver back ==="
echo -n "" | sudo tee /sys/module/firmware_class/parameters/path
sudo rmmod rsinput
sudo modprobe rsinput
sudo rm -f /run/rsinput-gyro.loaded
sudo /var/lib/rsinput-gyro/swap.sh test
sudo systemctl start rsinput-gyro-retry.timer
```

18. Changes 10 and 11 on keyfast (adcirq-rxgap, 2fae09cd) on the Portal, with the test module of armada-rsinput patch 1331 (5f39d49c). Flash as in step 17, then 100 back-to-back reloads 6 s apart with link_baud=1000000 frame_check=1, then a 60 s idle check and the rate. Prediction "fast link on 100 of 100 loads", 0 "no answer" and 0 "does not answer" lines, about 1000 reports/s, 0 key and 0 axis events in 60 s idle. At the first surprise flash keyfast (836a418c) with the block of step 16 or the factory image with the back-out. The log is ~/odin3-rxgap.txt.

```
echo "=== copy the image to the Portal ==="
scp mod/out/odin3-mod-recovery-txdma-link-i2cdelay5-quieti2c-stickasync-crc-cap-keyfast-adcirq-rxgap.bin portal:/tmp/odin3-mod-rxgap.bin
```

```
echo "=== on the Portal: stage (expect 5f39d49c..., 2fae09cd...) ==="
sha256sum ~/odin3-stage/rsinput-1331.ko /tmp/odin3-mod-rxgap.bin
sudo install -m 0644 /tmp/odin3-mod-rxgap.bin /var/opt/odin3-mcu-update/rsinput-mcu-update.bin
echo -n /var/opt/odin3-mcu-update | sudo tee /sys/module/firmware_class/parameters/path
echo "=== load without link_baud and frame_check ==="
ARGS=$(sed -E 's/(link_baud|frame_check)=[^ ]*//g' /var/lib/rsinput-gyro/module.args)
sudo rmmod rsinput
sudo insmod ~/odin3-stage/rsinput-1331.ko $ARGS mcu_update=1
echo "=== bootloader, flash, probe ==="
echo enter_bootloader | sudo tee /sys/bus/serial/devices/serial1-0/mcu_update
echo flash | sudo tee /sys/bus/serial/devices/serial1-0/mcu_update
echo probe | sudo tee /sys/bus/serial/devices/serial1-0/mcu_update
sudo cat /sys/bus/serial/devices/serial1-0/mcu_update
echo "=== 100 reloads with link_baud=1000000 frame_check=1, 6 s apart ==="
LOG=~/odin3-rxgap.txt
: > $LOG
FAST=0
for i in $(seq 1 100); do
  BEFORE=$(sudo dmesg | grep -c "mcu link at 1000000")
  sudo rmmod rsinput
  sudo insmod ~/odin3-stage/rsinput-1331.ko $ARGS mcu_update=1 link_baud=1000000 frame_check=1
  sleep 6
  NEW=$(( $(sudo dmesg | grep -c "mcu link at 1000000") - BEFORE ))
  [ "$NEW" -gt 0 ] && FAST=$((FAST + 1))
  echo "load $i fast_link_lines=$NEW rate=$(cat /sys/bus/serial/devices/serial1-0/report_rate)" | tee -a $LOG
done
echo "fast link on $FAST of 100 loads" | tee -a $LOG
echo "=== unanswered link lines and frame rejects since boot ==="
sudo dmesg | grep -E "no answer at|does not answer|frame rejected" | tail -n 20 | tee -a $LOG
echo "=== report rate 3 times (each read takes 1 s) ==="
for i in 1 2 3; do cat /sys/bus/serial/devices/serial1-0/report_rate; done | tee -a $LOG
echo "=== 60 s idle, nobody touches the device: key events, then axis events ==="
DEV=/dev/input/$(grep -l "rsinput-gamepad/input0" /sys/class/input/event*/device/phys | head -n 1 | cut -d/ -f5)
sudo timeout 60 evtest $DEV > /tmp/odin3-rxgap-idle.txt
grep -c "type 1 (EV_KEY)" /tmp/odin3-rxgap-idle.txt | tee -a $LOG
grep -c "type 3 (EV_ABS)" /tmp/odin3-rxgap-idle.txt | tee -a $LOG
echo "=== normal driver back ==="
echo -n "" | sudo tee /sys/module/firmware_class/parameters/path
sudo rmmod rsinput
sudo modprobe rsinput
sudo rm -f /run/rsinput-gyro.loaded
sudo /var/lib/rsinput-gyro/swap.sh test
sudo systemctl start rsinput-gyro-retry.timer
```

Back-out, after every step and at the first surprise. Reflash the factory image through the proven bootloader path. 0xE9 is handled by the recovery layer in the receive interrupt at every link rate, and the driver asks for 115200 before the step. If the modified application does not answer at all, its watchdog and failed-boot escalation put the bootloader in charge after 6 failed boots, enter_bootloader then reports that the bootloader already answers, and flash works the same way.

```
echo "=== on the Ultra: stage the factory image (expect fbc935ba775f642a2fde16d452793a0c5bc0fdc8b696127735df2ee3824bfc5f) ==="
sudo install -m 0644 /var/opt/odin3-mcu-answer-key/mcuapp_firmware.bin /var/opt/odin3-mcu-update/rsinput-mcu-update.bin
sha256sum /var/opt/odin3-mcu-update/rsinput-mcu-update.bin
echo "=== bootloader, flash, probe ==="
echo enter_bootloader | sudo tee /sys/bus/serial/devices/serial1-0/mcu_update
echo flash | sudo tee /sys/bus/serial/devices/serial1-0/mcu_update
echo probe | sudo tee /sys/bus/serial/devices/serial1-0/mcu_update
sudo cat /sys/bus/serial/devices/serial1-0/mcu_update
echo "=== normal driver back ==="
echo -n "" | sudo tee /sys/module/firmware_class/parameters/path
sudo rmmod rsinput
sudo modprobe rsinput
sudo rm -f /run/rsinput-gyro.loaded
sudo /var/lib/rsinput-gyro/swap.sh test
sudo systemctl start rsinput-gyro-retry.timer
```

Expect "mcu application answers" with "V02.10.001.01 (2025-12-12)" and at least 10 reports. If flash ends with EAGAIN, run power_cycle and probe ("echo power_cycle" and "echo probe" into the same attribute), as in the round trip.

Open risks

- The escalation needs the record to survive the Odin 3 bootloader. If it does not, a build that crashes before USART1 is up resets forever and only BOOT0 or a service could help (no BOOT0 control from Linux on this device). The images are tested to reach USART1 in a few thousand instructions with no new code in that stretch except recovery_reset_entry.
- A host that sends bytes at the wrong baud or a protocol the decoder does not know for 30 s puts the controller into the bootloader. It then needs a reflash.
- The watchdog period and the 30 s and 10 s limits are estimates for this firmware, not measurements.
- Change 3. If the host UART cannot run the rate cleanly, the confirmation fails and both sides stay at 115200 (tested in the emulator, not on the device). If the line works for frames but corrupts some, reports with a bad checksum are dropped by the driver. A host that sends at a faster rate to an MCU that just reset (115200) for 30 s without one valid frame would trigger the recovery receive timeout. The driver's 500 ms silence fallback prevents that with patch 1326, an unknown host would not.
- Change 4 and the fallbacks. The KTH577X timing needs are known only from one failed image (no datasheet). The new images keep the gap that failed at stock length, but shorten the SCL phases inside a byte and the time from the sensor's data change to the sample. If the real SDA rise is slower than the model's limits, or the sensor needs time after each bit, sticks read wrong (then go back to the step 3 image).
- The 0xF0 status reply is read with the mcu_update word mcu_status of patch 1325 (docs/update-interface.md).
- At 1000000 the report rate depends on a wait outside the CPU work that is not understood (section Report rate). Rates there are predicted only as ranges from the measured images.
- Change 5 assumes the ADC needs 53 us per scan (user manual formula, not measured). If the scan were shorter than 11 us, stock would update the trigger mean every 1.4 ms and change 5 would make it every 7 ms. The trigger values would keep their scale but react later. Pressing a trigger slowly in evtest on image 5 against 4d would show it.
- Step 4e has the shortest SCL low phase of any image (1.6 to 2.1 us inside a read byte). If the sensor needs more, sticks read wrong (then back to 4d or image 6).
- Change 7 lengthens five SCL low phases of every read by up to one main loop pass and polls a missing acknowledge less often. The sensors have read correctly with longer phases (stock delay_us(8)) and the interrupts already stretch the bus at random points, but no KTH577X timeout is known. More failed reads would show in the diag image as read_fails above about 10 %, wrong values as jumps in evtest (then back to 4i). With back to back frames (3470 reports/s) the host UART receive path lost bytes and the driver's 8-bit XOR check let spliced frames through (section Change 7, Ghost keys). Change 7 now stays at one report per ms, the line load of 4i-q. Rates between that and back to back are untested.
