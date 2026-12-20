4d-diag (dcd2fbc4..., 4d with counters only) on the Ultra, 2026-12-20, driver ba612028 (patch 1328). Raw status lines in 2026-12-20-4d-diag-status.txt.
- report_rate at 1000000 baud 778-790/s (the counters themselves cost about 15 % against 4d's 924-960).
- Per second: about 850 stick reads, 81-83 failed (about 10 %), read time min 853 us, average 1080-1090 us, max 3230 us.
- I2C address stage per second: left 846 waits with 11044 polls, 44 fails, up to 251 polls in one wait; right 802 waits, 9789 polls, 39 fails. Command and read-address stages never wait. So the sensors often do not acknowledge their address yet (still converting, inference), and the read polls until they do.
- Debug printf 83-85 calls and 2135-2187 characters per second on USART0 at 115200 (about 190 ms of every second if the sends block, inference from 87 us per character).
- About 69 % of reads return unchanged bytes (sticks at rest).
Conclusion: the failure prints on the slow debug UART are the hidden time; removing the 150 us wait (4g) made more address polls fail and print, so it got slower. Next image: 4d without the debug prints on the I2C retry and failure paths, nothing else changed. Back on 4d.
