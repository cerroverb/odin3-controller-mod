Recovery rules and techniques for the Odin 3 controller MCU, written before the first flash and followed for every flash since.

The only software way into the stock bootloader is sub-command 0xE9 inside the application, which erases the bootloader info page at 0x08002400 (the application valid marker) and resets. The bootloader then stays resident and runs its update protocol (0xEA ready, 0xEB file info, data frames of 256 bytes, 0xED finish). A hung or crashing application closes that door, so every modified image carries a recovery layer before anything new runs (0xE9 decoded in the receive interrupt, a watchdog, a failed-boot count that erases the info page after 6 failed boots, and a receive timeout). The Linux host can only switch the MCU's enable line and supply, there is no reset or boot-select line in the Odin 3 device tree.

On 2026-12-20 the stock round trip was shown on the Ultra (device-tests/2026-12-20-ultra-round-trip.md). After 0xE9 the bootloader answered GET_VERSION with B02.01.001.01 2023-10-07, it still answered after an enable-line power cycle with the marker erased, and the stock image was flashed back through it. The Portal did the same round trip with 4i-q (device-tests/2026-12-20-portal-round-trip-4iq.md).

What is known
- Flash layout: stock bootloader 0x08000000 to 0x080023FF (not in mcuapp_firmware.bin, never read), bootloader info page 0x08002400 (the "application valid" marker), application from 0x08002800.
- The only documented way into the bootloader is in the application: sub-command 0xE9 (processWaitingData 0x080055d8) erases the info page with flash_erase(0x08002400) and resets (drv_system_upgrade 0x08004210, drv_system_reset). The bootloader then finds no valid marker and stays resident for the update protocol (0xEA ready, 0xEB file info, data frames cmd 0x03 of 256 bytes, 0xED finish; from the stock updater, portare-ch/portareos#447 and the ThorOS docs). So a dead or hung application closes this door.
- The 0xE9 path in the stock image runs from the main loop (McuProtocolMain from the USART1 interrupt fills a buffer, the main loop processes it), so a hang in the main loop also blocks it. Inference from the decompile.
- Host control of the MCU (Odin 3 Ultra device tree, node soc@0/geniqup@8c0000/serial@89c000/gamepad): only enable-gpios (one TLMM GPIO) and vdd-supply. So Linux can power-cycle the MCU. There is no reset or boot-select GPIO in this node. The AYN Thor's tree names a boot-gpio (TLMM GPIO1) whose wiring to BOOT0 is unverified (AYNThorOS/thor-gamepad-mcu docs/DESIGN.md); the Odin 3 tree has no such property.
- The stock application never starts a watchdog (no FWDGT code in the image; inference from the decompile, to double-check), and its fault handlers loop forever.

Open before the first flash
1. Whether the stock bootloader has any entry that works with a valid-but-dead application: a listen window after power-on, a key chord, a UART break, a timeout. The bootloader is not in any file we have; reading it from the MCU would need its own read command, if one exists.
2. Whether BOOT0 is reachable from the SoC on the Odin 3 (schematic or a hidden GPIO). Not to be experimented with.
3. Whether the GD32 ROM ISP on USART0/USART1 is reachable from the SoC.

Consequence, as seen before the first flash
- There was no proven recovery path for a modified image that hangs. A stock-image round trip (0xE9, bootloader, rewrite stock, verify) only proves the path that a dead image would lose.
- Any modified image must therefore make itself recoverable before anything new runs, as the ThorOS firmware does (AYNThorOS/thor-gamepad-mcu, BSD-3-Clause, human author): 0xE9 decoded in the receive interrupt within milliseconds of reset, an independent watchdog, a boot-failure counter in reset-surviving RAM that erases the info page after repeated failed boots, and a fallback into the bootloader when no valid frame is received. Each of these must be proven on the device with the stock path still intact, one change at a time, with read-back and backups.

Rules for any reflash of this MCU (2026-12-19)
1. First try every official recovery and reset procedure for the device.
2. Do not flash until a software recovery path that survives a crashing image has been tested on this device.
3. Change only code that runs late, after the recovery window; never boot, init or interrupt code unless the change is the recovery layer itself.
4. Use only instructions, registers and peripherals that the stock firmware already uses.
5. One change per build.
6. Before modifying any routine, fully decompile it and everything around it.
7. Before every flash, stage the stock image and the recovery tools on the device and check that the bootloader is still reachable.
8. Read back and verify after every flash, against the intended image's hash.
9. Do timing-critical host sequences (power cycling, racing a boot window) in the kernel driver, not in user-space polling loops.
10. Monitor the device continuously whenever it is powered or reset during this work.

Techniques that apply here
- A host-side kernel driver that owns the MCU's power control (here the gamepad node's enable-gpios and vdd-supply) can power-cycle the MCU and send the update entry within the first milliseconds after power-on, if the firmware or bootloader listens then. Timing must be done in the kernel (msleep, serdev), not from user space.
- A vendor bootloader may keep request state across a power cut. After a recovery, clear any pending request so the stock image does not fall back into the bootloader on the next start.
- Stock A/B or checksum fallbacks do not catch an image that has a valid checksum and crashes; only a watchdog that ends in the bootloader, or an update entry that runs before any new code, does.

Order before the first flash (2026-12-20)
- The gating unknown is whether the AYN bootloader stays resident and answers after a power cycle when the info page marker is absent. The stock update flow depends on exactly that (0xE9 erases the marker, resets, and the updater then talks to the resident bootloader), which is strong evidence but not proof on this device. Until it is shown on the Ultra, the mod's marker-erase escalation is defense in depth, not the recovery proof.
- The stock bootloader entry is only the in-app 0xE9 (stock updater flow, portare-ch/portareos#447 and the ThorOS docs). There is no other known software entry.
- First device step, non-destructive: confirm that the bootloader identifies itself (GET_VERSION reply starting with B) after the stock 0xE9 entry and after a power cycle in that state, then let the stock updater flow re-validate the image without changing it.
- SWD (SWDIO/SWCLK) on the board is unknown. The device is not opened, so the software path must stand on its own.
- The stock-image round trip is the recovery proof: 0xE9 (marker erased, reset), confirm the bootloader answers (0xEA), then, before writing anything, cut the MCU power and re-power it and confirm the bootloader still answers cold (the real dead-app case), then flash the byte-identical stock image back, 0xEE, reset, confirm the app boots and reports. If the bootloader does not answer cold, software alone cannot guarantee recovery and nothing modified is flashed.
