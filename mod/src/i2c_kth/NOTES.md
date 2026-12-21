Group i2c_kth: KTH577X Hall stick sensors, GPIO driver, bit-banged I2C, delays, ADC averages.

Ledger result (2026-12-19, round 2): 54 of 55 functions of src/i2c_kth/ledger.tsv match (iic_send_byte line on ac6/6.22, the rest on ac6/6.21).

Files
- gpio.c: GD32F1x0 firmware library GPIO functions (register map CTL/OMODE/OSPD/PUD/ISTAT/BOP/AFSEL0/AFSEL1/BC matches GigaDevice, not ST).
- iic_pins.c: pin operations called through function pointers, plus the two bus structs (RW data).
- iic.c: bit-banged I2C core, single bus (through kth57cc_iic_current) and _dual (both buses in step).
- delay.c: delay_ms, delay_us.
- kth577x.c: KTH577X sensor protocol. kth577x_measure.c: KTH577XReadMeasureData (separate file: the firmware does not know that KTH577XReadDataIIC_DUAL returns 0 or 1).
- data.c: data_acquire, the two 128-sample ADC averages, data_reset_all, data_set_mode. restore.c: restore_sensor_data.
- In kth577x.c iic_read_byte is seen as returning int (uxtb in KTH577XWriteRegIIC_SIGNAL shows the caller truncates); probably an implicit declaration in the vendor file.

Functions (address, name, what, status)
- 08002cb2 KTH577XInit: reads reg 4 of both sensors, sets bits (left 0xc0, right clears 0xc0, both 0x03 in byte 1), writes back. MATCH
- 08002d00 KTH577XReadDataIIC_DUAL(mode, wait): repeated start, address|1 to both buses, delay_us(wait), mode 4 reads 4 bytes per sensor into axis_data_left/axis_data_right, mode 0x0d reads 13 bytes. MATCH
- 08002da8 KTH577XReadMeasureData: SendCommand 0xb0 to both, then ReadDataIIC_DUAL(4, 20). MATCH
- 08002dd4 KTH577XReadMeasureDataIIC_SINGLE(sensor): same on one bus, logs lines 111/118/126. MATCH (round 2): the byte is read into an int local before the i == 3 branch; reading inside each branch put movs r5,#0 after the first call.
- 08002e84 KTH577XReadRaweDataIIC(sensor): command 0xb1, 3 discarded bytes, 6 raw bytes into axis_raw_left/axis_raw_right, 4 bytes into axis_data_left/75. Vendor logs 0xa1 on the 0xb1 failure (copy bug). MATCH (round 2), same read-into-local fix.
- 08002f94 KTH577XReadReg(reg, left, right, len): ReadRegIIC_SINGAL on bus 0 and 1, delay_ms(5). MATCH
- 08002fd0 KTH577XReadRegAll: reads calibration regs 0x01/0x20/0x27/0x42 of both sensors into original_left/original_right (70 bytes each), prints them, compares left bytes 23..69 (only when byte 22 is 0x80) and right bytes 22..69 with the table at 0x08006d58. Prints left, else right, else data is new; returns 1 when an update is needed. MATCH (round 2): _Bool left_update (gives the bne polarity), early returns after the right loop instead of prints inside it, and a left loop whose latch is the compare (copy of i, then i++, restore on mismatch) so LoopRotate leaves the i == 47 test at the top.
- 0800314c KTH577XReadRegIIC_SINGAL(reg, buf, len): command 0xa1, reg, len/2, one discarded byte, then len bytes. DIFF: loop now matches (int i). Left: the shared printf tail (lines 210/224/231) is placed after line 210, the firmware places it after 231. The IR has no sinking, the merge is done by BranchFolding, so the cause is machine block placement. Tried goto/fail labels, do-while(0) with ret, nested else, ack variable, condition forms; no change.
- 08003234 KTH577XSendCommandIIC(cmd, len): both buses, no stop. MATCH
- 080032a8 KTH577XWriteReg(reg, left, right, len). MATCH
- 08003320 KTH577XWriteRegIIC_SIGNAL(reg, buf, len): command 0xa0, reg, len/2, data, then reads a status byte (0 ok, 2 fail). MATCH
- 0800348c KTH577XWriteToEEPROM: command 0xa2, waits 25 ms, status 0x10 success, 0x11 fail. MATCH
- 08003e48 data_acquire: KTH577XReadMeasureData then the left and right stick filters (get_left_stick, get_right_stick) on joystick_report[3..6]. MATCH
- 08003e6c data_filter_adc0 / 08003edc data_filter_adc1: 128-sample running average for two ADC channels (called from ADC_CMP_IRQHandler); second stage length is 0, so each 128-sample average is used directly. MATCH (slot counter written as a clamp, see data.c comment).
- 08003f4c data_reset_all: clears sensor regs 0x20..0x24, 0x27..0x34, 0x42..0x4d, sets reg 4 to 0x0300. MATCH. data.c keeps an unused second user of "clean all data success" (data_clean_report, not in the image, removed by armlink) so clang keeps the string in .rodata as the firmware does.
- 08003fcc data_set_mode: reg 4 |= 0xc0 on the selected bus. MATCH
- 08003ffc delay_ms(ms): busy wait on tick mcu_time_ms, adds 60000 when the tick is below the start (the tick itself wraps at 0xffffffff, so this looks like a vendor bug). DIFF: register allocation only (firmware r4/r5 for the compare pair and r2/r3 for the subtraction, ours r3/r4 and r2/r5), same under 6.21 to 6.24. Round 2 tried about 50 more forms (wrap variable, subtract first, if/else assignments, four compare directions, do/while(1), _Bool and int flags, split diff local).
- 0800402c delay_us(count): volatile uint16 loop, decrements delay_us_counter when nonzero. MATCH
- 08004504 gpio_af_set, 0800455a gpio_bit_reset, 0800455e gpio_bit_set, 08004562 gpio_input_bit_get, 0800456c gpio_mode_set, 080045aa gpio_output_options_set. MATCH
- 080045e2..080046a8 iic00_* / iic01_* (scl_high, scl_low, sda_high, sda_in, sda_low, sda_out, sda_read). Bus 00 left: PA0 SCL, PA1 SDA. Bus 01 right: PA4 SCL, PA5 SDA. All 14 MATCH
- 080046b8..08004b2c iic_ack, iic_ack_dual, iic_bus_select, iic_nack, iic_nack_dual, iic_read_byte, iic_read_byte_dual, iic_send_byte, iic_send_byte_dual, iic_start, iic_start_dual, iic_stop, iic_stop_dual, iic_wait_ack, iic_wait_ack_dual: all 15 MATCH. iic_send_byte matches with ac6/6.22, 6.23 and 6.24 and not with 6.21 (6.21 swaps the two movs #0x10/#0x14 blocks; about 12 condition forms tried); its ledger line uses ac6/6.22. All of iic.c matches with 6.22.
- 08005e80 restore_sensor_data(sensor): writes saved calibration back. MATCH

Checker limitation found earlier (fixed by the 03:41 update of tools/matchcheck.py, all three now match): in pc_loads (tools/matchcheck.py) a merged-away pool word that our code loads more than once is compared as raw zero bytes on the second load, because the first load pops its relocation. It reports "loads X at Y, ours 00000000" (or a section addend such as 12000000).

Symbols outside this group used here: 08006d39 puts (clang turns printf("...\r\n") into puts("...\r"); 0x08006d38 is microlib puts). Added to src/i2c_kth/symbols.txt.

Stick read cost (bounds the report rate)
- Bus timing: iic_bus_t.delay = 8, so every half-bit wait is delay_us(8): 8 iterations of a volatile-counter loop, about 18 to 21 cycles each, plus call overhead. SystemCoreClock in RW data is 72000000 (0x044aa200). Inference: about 2.3 us per delay_us(8) at 72 MHz with no flash wait states; flash wait states make it longer. Not measured.
- One sample of both sticks (data_acquire -> KTH577XReadMeasureData) runs both buses in step: start, address, command 0xb0 (no stop), repeated start, address|1, delay_us(20), 4 data bytes, stop. That is 4 bytes written and 4 bytes read per sensor (8 bytes per bus including the two address bytes), about 163 calls of delay_us(8) in total: 3 per sent bit, 2 per read bit, 6 per start, 6 per stop, 1 per ack wait.
- Each bit also costs about 6 indirect pin calls (two buses), each a GD32 GPIO register write; every sda_in or sda_out switch runs gpio_mode_set, a 16-pin loop (about 160 cycles), once per byte per bus.
- Inference: one stick sample takes roughly 0.4 to 0.6 ms, so the sensor read alone caps the loop near 2 kHz. Lowering iic_bus_t.delay (RW data at 0x2000002c/0x20000054) or the 6-delay start/stop would shorten it; whether the KTH577X tolerates a faster clock is unverified.
- The 0xb0 command and the read are issued back to back with only delay_us(20), so each read likely returns the previous conversion (inference from the KTH577X command flow, datasheet not checked).
- Called from 08004e0c (main loop helper, main group); its call rate is set there, not here.

Other facts
- KTH577X I2C address byte 0x50 (7-bit 0x28) at KTH577XAddress. Commands seen: 0xb0 measure, 0xb1 raw read, 0xa0 write reg, 0xa1 read reg, 0xa2 save to EEPROM.
- ADC: ADC_CMP_IRQHandler feeds data_filter_adc0/1, 128 samples per average.
- Tick mcu_time_ms used by delay_ms wraps at 60000; TIMER2_IRQHandler (other group) is the likely source.

Round 4 (ac6/6.21, rodata order and types)
- kth577x.c now also holds data_reset_all with its second string user data_clean_report (from data.c) and processCalibrationData with the calibration blocks left_cal, right_cal and their request and done bytes (from protocol/protocol_calibration.c). Reason is the string pool. In the image the strings from "\r\n\t" and "recive length" over the KTH577X messages, "clean all data success" and "%02x " to the KTH577X function names form one run sorted by reversed text, which armlink produces per object section. All functions of kth577x.c still match, processCalibrationData keeps its DIFF.
- The sensor bytes axis_data_left, axis_data_right, axis_raw_left, axis_raw_right are declared in src/include/odin3_mcu.h now, and the saved calibration registers original_left and original_right are the union stick_cal_saved (bytes view used here).

2026-12-19: the six gpio_* functions now come from the verbatim GigaDevice GD32E23x V1.0.0 src/drivers/gd32e23x_gpio.c (https://github.com/KemGong/GD32_TIMER2_PWM_DMA, Firmware/GD32E23x_standard_peripheral/Source/gd32e23x_gpio.c); the hand-written gpio.c is removed. All six still MATCH.

Round 6 (2026-12-19, ac6/6.18)
- delay_ms MATCH. The plain wait loop with a nested if per branch gives the firmware registers (tick and start for the compare in r4/r5, for the subtraction in r2/r3): for (;;) { if (tick >= start) { if (tick - start >= ms) break; } else { if (tick - start + 60000 >= ms) break; } }. Every form with one elapsed variable (about 100 tried under 6.18) keeps r3/r4 and r2/r5.
- KTH577XReadRegAll MATCH again. Under 6.18 the left loop needs its own counter (uint8_t k, j declared at the top of the if block) instead of reusing i; declaring j inside the while body gives a different block layout. The plain for/while loops (about 560 forms, index types, compare order, offsets) are all rotated into another shape, so the copy-and-restore loop stays.
