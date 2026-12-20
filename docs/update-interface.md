Kernel update interface for the Odin 3 controller MCU in the rsinput driver of Armada (cerroverb/armada-rsinput patches 1325 to 1331). Written on 2026-12-20 and used for every flash on the Ultra and the Portal since.

Where it lives
- Patch 1325-input-rsinput-optional-update-path-for-the-stock-mcu-bootloader.patch of cerroverb/armada-rsinput, on top of the rsinput patches 1319 to 1324. Patches 1326 (link_baud), 1327 (report_rate), 1328 (diagnostic counters), 1329 (frame_check), 1330 (later link requests) and 1331 (steps while a link request is pending) follow. The main workflow of cerroverb/armada-rsinput builds them into every module of its "modules" release, all off by default.
- The flow, frames and timeouts are those of mod/tools/mcuflash.py (both ported from thor-gamepad.c in AYNThorOS/android_kernel_ayn_common-modules 8bb8fe8). The kernel owns the enable line, the supply and the UART, so power cycles and the probe right after power-on are timed in the kernel (recovery rule 9).

What is inert
- Module parameter mcu_update, default 0. Without it the module behaves as the normal test driver, with no attribute and no new code path in use.
- With mcu_update=1 the driver creates /sys/bus/serial/devices/serial1-0/mcu_update (mode 0600, root only). serial1-0 is the serdev client of the gamepad node on the Ultra, find /sys/bus/serial/devices/ -name mcu_update shows the path on other units. Nothing runs at load, at resume or after an error. A step runs only when a word is written to the attribute.
- Words probe, power_cycle, enter_bootloader, flash, mcu_status, abort, status. Reading the attribute prints the state.
- While a step runs, the gamepad releases every key and axis and stops reporting, the step takes the MCU frames, and the normal input path is restored when the step ends. The write returns when the step ends. Its exit status is the step result, the summary is in the kernel log.
- A running step refuses system sleep. rmmod waits for a running step.
- Every byte sent and received is logged with dev_dbg (enabled with dynamic debug below), every step with dev_info.

What each word does
- probe. GET_VERSION for 2 s, one at a time: each waits up to 500 ms for its answer before the next is sent (the resident bootloader answers late, 2026-12-20). The application answers with its version, the bootloader with a text starting with B. The bootloader counts only if the application never answers in the window. When the application answers, the driver sends set_parameter as at load and counts the reports in 1 s (at least 10 expected). When an image was flashed since the module loaded, the version must match the image. Changes nothing in the MCU.
- power_cycle. Closes the UART, drives the enable line low, releases the supply, waits 1000 ms, reopens the UART, powers the MCU as at load (supply, 100 ms, enable line) and runs probe at once. Changes nothing in flash. On the Ultra the supply vdd_mcu_3v3 is shared with the I2C devices 0-003c and 1-003c (mod/tools/README.md), so it most likely stays on and the cut depends on the enable line (TLMM GPIO 85) alone. The status line vdd_still_on_at_power_off shows it. Whether the enable line removes the MCU's power or only holds it in reset is not known.
- enter_bootloader. Runs the probe detection. Only when the application answers, sends 0xE9 once and waits 3 s for 0xEA. The stock application then erases its info page at 0x08002400 (the valid marker) and resets into the bootloader. From then on the gamepad has no application until a flash succeeds. When the bootloader already answers, nothing is sent.
- flash. Loads rsinput-mcu-update.bin through the kernel firmware loader, refuses an image whose size is not a multiple of 4 from 204 to 22528 bytes, whose initial SP is not 8-byte aligned inside the first 6 KB of SRAM, or whose reset vector is even or outside the image, and logs size, CRC-16/XMODEM, sha256 and version. Runs only while the bootloader answers (after an application answer it refuses and sends nothing). Then 0xE9 and 3 s for 0xEA, a wait until 2 s after the last power_cycle or enter_bootloader, a wait until the line has been quiet for 300 ms (at most 3 s) with what arrived dropped, 0xEB with size and CRC, the image in 256-byte data frames each acknowledged within 2 s, 0xED and 3 s for 0xEE, a NOP, and probe. Each frame is sent once. During a step a frame with a bad checksum ("Checksum mismatch") makes the parser resync on the next a5 d3 5a 3d. When the bootloader sends no 0xEA and no power_cycle ran since the last transfer, flash stops before 0xEB, because the bootloader may hold a partial transfer. When a try fails with the bootloader resident before the whole image was sent (no answer to the file info, a frame not acknowledged, or the 0xEA stop above), flash runs power_cycle by itself, waits 3 s and tries once more, only if power_cycle shows the bootloader again. Never more than one automatic retry per write. abort is not retried, and after a complete transfer the next steps stay power_cycle and probe. Every step except mcu_status first takes the link back to 115200 (patch 1326, sub-command 0xF1 at the current rate, the host goes to 115200 even without an answer since patch 1331), and flash only sends while the bootloader answers GET_VERSION at 115200, so a module loaded with link_baud flashes at 115200 too. The first flash failures on 2026-12-20 happened with and without link_baud (steps 4 and 4d), in both cases power_cycle, 3 s and flash worked, which is what the retry does.
- mcu_status. Sends the status request 0xF0 of the modified firmware (mod/README.md change 1) at the current link rate and waits 500 ms. The decoded reply goes to the log and to the line "mcu_status boot_count N boot_failures N record 0|1 reset_flags 0xXXXXXXXX (por,pin,...) fault_pc 0xXXXXXXXX fault_lr 0xXXXXXXXX" of the attribute. The stock firmware does not answer, the line then reads "no status reply (stock firmware)" and nothing changes.
- abort. Stops a running step at the next check (between frames in flash, between requests in the detection). The bootloader stays resident.
- status. Writes the state line to the kernel log.

Result codes of a step (exit status of the write, number in the result line)
- 0 done.
- EAGAIN (-11). flash stopped because a power_cycle is needed and the automatic retry also failed, or the image is written and marked valid but the bootloader still answers. Run power_cycle, then probe.
- ENODEV (-19). No answer to GET_VERSION.
- EPERM (-1). flash while the application answers. Nothing was sent.
- EIO (-5). Version mismatch, fewer than 10 reports, or no 0xEA while the application still answers (nothing changed).
- ETIMEDOUT (-110). A reply did not arrive. In flash the bootloader stays resident.
- ECANCELED (-125). abort.
- EINVAL (-22). Unknown word or an image that fails the checks.
- EBUSY (-16). Another step runs.

Fast link after every boot
- After a reboot swap.sh loads /var/lib/rsinput-gyro/rsinput.ko with /var/lib/rsinput-gyro/module.args. It drops every parameter the module does not declare, and the fetched modules had no link_baud until 2026-12-20, so the link came back at 115200. Now the fetched module has link_baud, and module.args needs link_baud=1000000.
- link_baud with the stock firmware (rsinput.c of patch 1326). The host UART changes only after an accepted 0xF1 reply. Without an answer the driver asks once more after 500 ms, then again after 1, 2, 4, 8 and 16 s (patch 1330), then sets link_failed and sends no further request until the module is reloaded. The link stays at 115200 with nothing else changed. The cost is about 0.7 s at load in which reports go to the request instead of the gamepad (once, since later power ons skip the request). The stock firmware not answering 0xF1 was seen on the Ultra on 2026-12-20 (device-tests/2026-12-20-ultra-step3-link.md). On the Portal (stock firmware) link_baud therefore changes nothing.
- link_failed also holds after a request that is not answered right after a flash, until the next reload or reboot.
- Steps while link requests are pending (patch 1331, 2026-12-20). A step and the later requests of patch 1330 never overlap: both hold the same lock, and the step cancels a pending request before it starts. After an unanswered request for a faster rate the step waits until 300 ms after it, past the MCU's 200 ms commit window, before its first frame. When the step ends at 115200 with the application answering (probe, power_cycle, flash), the driver asks for link_baud again as at power on, unless the MCU refused it or missed every request. mcu_status puts a cancelled request back. On the Portal on 2026-12-20 (device-tests/2026-12-20-portal-step9.md) enter_bootloader and flash ended with ENODEV (no GET_VERSION answer in 2 s, rsinput_mcu_detect) and flash after power_cycle with EPERM (the application answers, because enter_bootloader had not run). Why that MCU stayed silent for 2 s is not established, the kernel log of such a load shows it. Module for Armada f5af3abd with patches 1325 to 1331, sha256 5f39d49c18d45b2c22b9db14ecde7ddc743dc9400478c6a0912d29b7f66b96be, vermagic 7.2.6 SMP preempt mod_unload aarch64, W=1 clean, not loaded.
- Commands, the same on the Ultra and the Portal, after the "modules" release has a build for the running image (the workflow run after the 2026-12-20 push). fetch-module.py only runs by itself when Armada changes rsinput, so the block fetches by hand.

```
echo "=== module.args with link_baud=1000000 ==="
sudo sed -i -E 's/ ?link_baud=[0-9]+//g; s/$/ link_baud=1000000/' /var/lib/rsinput-gyro/module.args
cat /var/lib/rsinput-gyro/module.args
echo "=== fetch the build for this image (must say installed) ==="
sudo python3 -I /var/lib/rsinput-gyro/fetch-module.py /usr/lib/modules/$(uname -r)/kernel/drivers/input/joystick/rsinput.ko /var/lib/rsinput-gyro/rsinput.ko
echo "=== the build must list link_baud ==="
modinfo -F parm /var/lib/rsinput-gyro/rsinput.ko | grep link_baud
echo "=== load it with the new arguments ==="
sudo /var/lib/rsinput-gyro/swap.sh test
cat /var/lib/rsinput-gyro/status
cat /sys/module/rsinput/parameters/link_baud
echo "=== link result (Ultra: at 1000000 baud, Portal: stays at 115200) ==="
sudo dmesg | grep -E "mcu link at|link speed request|refused|link back to" | tail -3
```

Stick calibration after a load
- armada-input-calibration.service (Armada system_files) is a oneshot that writes /etc/armada/input-calibration.json into /sys/module/rsinput/parameters and sets update_params. It runs once at boot (WantedBy=multi-user.target) and has no trigger of its own. Every insmod or modprobe brings the module's own defaults back (axis centres 0 or the device tree values), so the sticks drift until the service runs again.
- swap.sh already runs systemctl restart armada-input-calibration.service 2 s after each load it does itself. It needs no change. Loads outside swap.sh (a manual insmod) need the restart by hand.
- The kernel sends the module add uevent after the module init, so after the probe (kernel/module/main.c, do_init_module). A udev rule can start the service on every rsinput load, the way systemd's own 99-systemd.rules starts sys-kernel-config.mount when configfs loads. Not tried on a device. With it, swap.sh's restart runs the service a second time, which is harmless.

```
echo "=== re-apply the stick calibration after every rsinput load ==="
echo 'SUBSYSTEM=="module", KERNEL=="rsinput", TAG+="systemd", ENV{SYSTEMD_WANTS}+="armada-input-calibration.service"' | sudo tee /etc/udev/rules.d/90-rsinput-calibration.rules
sudo udevadm control --reload
```
