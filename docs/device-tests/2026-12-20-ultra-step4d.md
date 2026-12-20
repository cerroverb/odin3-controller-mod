Step 4d (stock stick read with delay_us(8) -> 5, image 040ccbcf...) on the Ultra, 2026-12-20.
1. First flash attempt: no answer at the first try (driver loaded without link_baud this time); power_cycle, 3 s, flash: done. 509 reports in 1000 ms at 115200.
2. link_baud=1000000: "mcu link at 1000000 baud".
3. Sticks at rest (EVIOCGABS): LX -7, LY -211, RX -55, RY 224 (step 3: -4, -212, -50, 227): reads correctly.
4. UART interrupt rate 5407/s (step 3 at 1 Mbaud: 3911-4067/s; 115200 with 462 reports/s: 2651/s): about 900-950 reports/s estimated from the ratio (inference, not a direct count).
5. Left running: step 4d image, test module with link_baud=1000000; rsinput-motion and odin3-paddles restarted.
