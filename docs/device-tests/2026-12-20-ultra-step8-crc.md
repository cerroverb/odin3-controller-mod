Odin 3 Ultra, 2026-12-20. Step 8, change 7 uncapped with the report CRC (change 8, sha256 fcd85fdb...), driver patch 1329 (frame_check).

1. Device tree check. The Odin 3 and the Portal already carry qcom,rx-dma-len = 4 on serial@89c000 (Armada patch 1303), so the GENI receiver completes a DMA transfer every 4 bytes and delivers reports without bursts.
2. Flash first try with test module rsinput-1329.ko (782a12c0...). Reload with link_baud=1000000 frame_check=1 mcu_update=1, "mcu link at 1000000 baud, reports with CRC".
3. 2724 to 2750 accepted reports/s (998 to 999 with step 7b). Rejected frames 863 in the first 54 s, then the log line was rate limited. UART interrupts about 17000/s. The GENI driver logs "serial engine reports 0 RX bytes in!" (rate limited) at this rate.
4. Sticks at rest LX -7 LY -210 RX -56 RY 235 before calibration, calibration 188 and -247 restored.
5. 60 s idle check, 0 key events, 0 axis events.
6. Permanent setup. module.args gained frame_check=1, release module 67c77a59796b8e73 (Armada f5af3ab, patches 1325 to 1329) loaded by swap.sh, CRC link up, calibration applied, 60 s idle check 0 key events, 0 axis events. A driver without 1329 never asks for the CRC, so the firmware keeps its one report per ms cap with it.
