Input path of the Odin 3 controller MCU firmware (image 10.001.01, 2025-12-12), from the matching decompile (not published). Addresses are in the image linked at 0x08002800. Timings marked "estimate" come from instruction counts, not from hardware. docs/firmware-overview.md has the full description and the evidence.

Chip and build
- GigaDevice GD32E23x (Cortex-M23 class part run as Cortex-M0 code), 12 MHz crystal, PLL x6 = 72 MHz, AHB and APB at 72 MHz.
- Peripheral code is the GigaDevice GD32E23x firmware library V1.0.0 (BSD-3-Clause), taken from github.com/KemGong/GD32_TIMER2_PWM_DMA. Vendor code follows the GD32 examples.
- Arm Compiler 6.18, armclang -Os -fshort-enums -fshort-wchar -g, armlink with microlib. The decompile rebuilds the image byte for byte.

Report loop (main 0x08004fd8, joystick_process 0x08004e0c)
- After Android sends set_parameter (sub-command 0x05 with debounce and frame_rate as big-endian 32-bit values), reports are on (send_report_enable = 1). Sub-command 0x07 sets mcu_work_mode (2 stops reports), 0x09 = 1 mutes every frame (uart_frame_mute), 0xA0/0xA1 switch the left/right stick into calibration mode (data_cal_active).
- frame_rate is a delay. 0 sends one report on every main loop pass, N >= 1 waits N ms after each report, -1 paces reports by the 10 ms time flag.
- debounce is a stick and trigger deadband in raw counts. 0 skips the analog reads.
- One report is sendCmdBuf(FRAME_CMD_STATUS, joystick_report, length), 9 bytes of header and checksum plus the payload, sent by write_frame (0x080067dc) byte by byte on USART1 (0x40004400, PA2/PA3, 115200 8N1, BRR 625, exact), polling TBE before each byte. The CPU waits for the whole frame.
- The Linux rsinput driver never sends 0xA0/0xA1, so data_cal_active stays 0 and every report is 23 bytes (14-byte payload), keys (2 bytes), triggers ADC channel 6 and 8, left x, left y, right x, right y (16-bit LE, stick = sensor value - 1024 after the deadband). With a stick enabled by 0xA0/0xA1 it is 35 bytes (12 raw sensor bytes more, and a slower per-stick read).

Inputs
- Buttons. 16 GPIO inputs, active low with pull-ups, read once per report by read_key (0x08005cd4). No debounce.
  Byte 0 is PA9 PA10 PB2 PA8 PA15 PB3 PA11 PA12. Byte 1 is PA7 PB1 PB5 PB8 PA13 PA14 PB4 PB7.
- Sticks. Two KTH577X Hall sensors on two GPIO bit-banged I2C buses (kth57cc_iic_00_left PA0 SCL / PA1 SDA, kth57cc_iic_01_right PA4 / PA5, address 0x50). In the 23-byte mode one transaction drives both buses in step (data_acquire 0x08003e48 -> KTH577XReadMeasureData 0x08002da8), command 0xB0, delay_us(20), then 4 bytes read. Half-bit delay delay_us(8), the delay field of both bus objects.
- Triggers. PA6 and PB0 on the ADC, started by TIMER2 (prescaler 71, period 10, so a trigger every 11 us, 90.9 kHz) with DMA. ADC_CMP_IRQHandler feeds data_filter_adc0 and data_filter_adc1, which replace their output with the mean of 128 samples once per 128 conversions. One oversampled scan of both channels takes about 53 us, so a trigger value changes about every 7 ms (estimate, conversion time from the datasheet formula).

Time per report, 23-byte mode (estimate)
- UART. 230 bits = 2.0 ms on the line, about 1.8 ms of CPU waiting.
- Stick I2C. About 0.6 to 0.9 ms (dual bus), longer under interrupt load.
- Interrupts (TIMER2 at 90.9 kHz, ADC at about 18 kHz, SysTick at 10 kHz). About 10 to 15 percent of the CPU.
- Total about 2.6 to 3.0 ms, 330 to 385 reports/s. Measured on the device 344/s, median gap 2.98 ms (armada#808).

Levers for a higher report rate
1. Overlap. Send the frame by DMA so the I2C read of the next report runs while the line is busy (removes about 0.6 to 0.9 ms per report from the critical path). Built as change 2 in mod/ (MOD_TX_DMA), not flashed, not measured.
2. Baud rate. 115200 is the hard floor of 2.0 ms per 23-byte frame. Built as change 3 in mod/ (MOD_LINK_SPEED, host request 0xF1, fallback to 115200) with the driver side in cerroverb/armada-rsinput patch 1326 (link_baud), not flashed.
3. Faster I2C. Built as change 4 in mod/ (MOD_FAST_I2C), the per-report stick read at a SysTick-timed 200 kHz (the ThorOS speed), not flashed. The sensor's maximum clock is not known.
4. Interrupt load. The 90.9 kHz ADC trigger costs CPU time for trigger values that change only every few ms.

Calibrated estimate (mod/test/run_tests.py, mod/README.md): 2.29 cycles per instruction and 22 % interrupt load reproduce the measured 2.98 ms stock gap, the stock stick read is then about 1.1 ms. With all four changes of mod/ at 1000000 baud and report period 0 a report takes about 0.69 ms (about 1440 per second), at 921600 about 1420 per second, at 460800 about 1150 per second. Estimates, not measurements.
