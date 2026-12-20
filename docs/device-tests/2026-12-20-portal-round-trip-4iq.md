Odin 3 Portal, 2026-12-20. Image Armada 20261216.a3e3e42, kernel 7.2.6, release module 2bee3f8e5daf8a31 (patches 1325 to 1328, fetched by fetch-module.py) loaded with mcu_update=1 from /var/opt/odin3-mcu-update. Idle inhibited, dmesg logged.

1. Stock round trip. enter_bootloader then flash of the stock image (sha256 fbc935ba...), first try, application started, 350 reports in 1000 ms. With link_baud=1000000 the stock firmware does not answer 0xF1 (-110) and the link stays at 115200, 343 to 344 reports/s. Sticks at rest LX -2 LY -52 RX -5 RY -3. The recovery path is proven on the Portal as on the Ultra.
2. 4i-q (sha256 2995ca1d..., the image the Ultra runs). Flash first try. Link at 1000000 baud, 965 to 966 reports/s. Sticks at rest LX -1 LY -51 RX -6 RY -1.
3. Normal setup. module.args has link_baud=1000000, swap.sh test loaded the release module after modprobe of the stock one (swap.sh needs a loaded rsinput to swap). Link at 1000000 baud after the load. Retry timer started again.
4. 60 s idle check on the normal setup. 0 key events, 0 axis events. Same check on the Ultra after its switch to the release module with link_baud in module.args: 0 key events, 0 axis events, calibration centres 188 and -247 applied.

The Portal has no /etc/armada/input-calibration.json, so the driver defaults are its calibration as before.
