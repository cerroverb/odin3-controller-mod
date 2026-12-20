Step 3 again with the fixes (image ad84599e..., driver 7384e0f7...), Ultra, 2026-12-20.
1. enter_bootloader, flash: first try, application runs, 466 reports in 1000 ms at 115200 (the driver's detection and quiet-line fixes worked).
2. Reload with link_baud=1000000: "mcu link at 1000000 baud", no checksum mismatch.
3. Report rate estimate from the UART interrupt rate (qcom_geni_serial_uart2): 115200 2651/s with 462 reports/s probed; 1000000 baud 3911-4067/s, so about 680-710 reports/s (inference from the ratio, not a direct count; the stick read is now the limit, estimate was ~780).
