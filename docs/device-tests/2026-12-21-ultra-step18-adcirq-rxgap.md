Odin 3 Ultra, 2026-12-21. Step 18, changes 10 (ADC interrupt below USART1) and 11 (2 ms receive gap restarts the request parsers) on the key-edge image, sha256 2fae09cd...

- Flash first try, link at 1000000 with CRC, 997-999 reports/s.
- 100 back-to-back loads of the test module 1331 with link_baud=1000000 frame_check=1, 5 s apart: fast link on 100 of 100, 0 unanswered link requests in the kernel log, 998 reports/s at the end. Before the fix the Portal had one load in 20 that left the link requests unanswered until a power cycle.
- Normal setup, release module, link at 1000000 with CRC, 60 s idle check 0 key events, 0 axis events, gyro service active, no test leftovers.

Portal, 2026-12-21: flash first try, 998-999 reports/s. 100 back-to-back loads: the script counted 0 because its dmesg time filter used /proc/uptime, which on the Portal runs about 4650 s ahead of the printk clock after earlier suspends. The kernel journal of the run window holds 106 "mcu link at 1000000 baud, reports with CRC" lines (the 100 loads plus the flash steps) and 0 "does not answer" or "link back to" lines, 998 reports/s at the end. Normal setup afterwards, 60 s idle check 0 key and 0 axis events, no test leftovers.
