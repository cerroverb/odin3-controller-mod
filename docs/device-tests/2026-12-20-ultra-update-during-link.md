Odin 3 Ultra, 2026-12-20. Update steps right after a load with link_baud=1000000 frame_check=1, test module 5f39d49c (patches 1325 to 1331), image 87ccd52e reflashed.

- Round 1, enter_bootloader 0.3 s after insmod (link request in progress): enter_bootloader and flash succeeded, link back at 1000000 with CRC, 2731 reports/s.
- Round 2, 2 s after insmod (link up): both succeeded, link back at 1000000 with CRC, 2738 reports/s.
- Not reproduced: the Portal case of 2026-12-20 (firmware 7b whose link reply the host did not see), since no device runs 7b now.
- Back to the normal setup through swap.sh.
