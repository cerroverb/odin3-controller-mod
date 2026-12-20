Odin 3 Ultra, 2026-12-20, battery draw with step 8 (fcd85fdb), release module 67c77a59 with patch 1329. On battery, Steam idle, screen on, 51 to 49 %. Four cycles, each mode 20 s settle and 100 s of current_now times voltage_now at 1 s.

| cycle | frame_check=1 mW | UART irq/s | frame_check=0 mW | UART irq/s |
|---|---|---|---|---|
| 1 | 2205 | 17255 | 2013 | 6040 |
| 2 | 1999 | 2893 (link stayed at 115200) | 1987 | 6039 |
| 3 | 2143 | 17282 | 1975 | 5785 |
| 4 | 2166 | 17284 | 1969 | 2891 (link stayed at 115200) |

Fast link with CRC (cycles 1, 3, 4) 2171 mW mean, 1000 reports/s (cycles 1 to 3) 1992 mW mean, 115200 (two runs) 1984 mW. The fast mode costs about 180 mW at idle. Battery 7.707 Ah, about 29.6 Wh at 3.85 V (inference), so about 14.9 h idle at 1000 reports/s against 13.6 h with the fast mode.

In 2 of 8 driver loads the MCU did not answer the link speed request (both requests, -110), so the link stayed at 115200 until the next load.
