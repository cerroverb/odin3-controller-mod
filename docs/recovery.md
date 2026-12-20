Recovery rules and techniques for the Odin 3 controller MCU, written before the first flash and followed for every flash since.

The only software way into the stock bootloader is sub-command 0xE9 inside the application, which erases the bootloader info page at 0x08002400 (the application valid marker) and resets. The bootloader then stays resident and runs its update protocol (0xEA ready, 0xEB file info, data frames of 256 bytes, 0xED finish). A hung or crashing application closes that door, so every modified image carries a recovery layer before anything new runs (0xE9 decoded in the receive interrupt, a watchdog, a failed-boot count that erases the info page after 6 failed boots, and a receive timeout). The Linux host can only switch the MCU's enable line and supply, there is no reset or boot-select line in the Odin 3 device tree.

On 2026-12-20 the stock round trip was shown on the Ultra (device-tests/2026-12-20-ultra-round-trip.md). After 0xE9 the bootloader answered GET_VERSION with B02.01.001.01 2023-10-07, it still answered after an enable-line power cycle with the marker erased, and the stock image was flashed back through it. The Portal did the same round trip with 4i-q (device-tests/2026-12-20-portal-round-trip-4iq.md).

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
