Names of the RAM objects, fields and constants in src/, with the evidence for each. State 2026-12-19, image 10.001.01.

Order rule. armlink places RAM objects by the ASCII order of their section names (.data.NAME, .bss.NAME), separately for initialised (RW) and zeroed (ZI) data. Every name below was chosen so that its order within its group equals its address order, so the image stays byte-identical (build/link.sh, cmp with the answer key). A rename must keep that order.

Sources for names other than the code itself
- Log strings of the image: debounce and frame_rate (the log line of set_parameter prints both), original (the success log line of restore_sensor_data), the bus names kth57cc_iic_00_left and kth57cc_iic_01_right.
- Linux rsinput driver (drivers/input/joystick/rsinput.c, Teguh Sobirin), the host side of this link: frame head FRAME_HEAD_1 to FRAME_HEAD_4, frame commands CMD_COMMOD (0x01) and CMD_STATUS (0x02), sub-commands DATA_COMMOD_VERSION (0x02) and DATA_COMMOD_SET_PAR (0x05), and keymap[], which names the 16 key bits (bit 0 BTN_DPAD_UP to bit 15 BTN_BACK) and the two triggers (ABS_Z left, ABS_RZ right).
- ThorOS docs/PROTOCOL.md, section "Legacy subset" (github.com/AYNThorOS/thor-gamepad-mcu): stock sub-commands 0x01 NOP, 0x06 GET_APP_SIZE (reply 06 16 = 22 KB), 0x09 SET_TRANSMIT_STATE, 0xE9 UPGRADE_START.
- GigaDevice GD32E23x firmware library gd32e23x_fmc.h (github.com/KemGong/GD32_TIMER2_PWM_DMA, commit b22398c): FMC_KEY, FMC_STAT, FMC_CTL, FMC_ADDR, their bits, UNLOCK_KEY0/1, FMC_TIMEOUT_COUNT, fmc_state_enum (FMC_READY 0, FMC_PGERR 2, FMC_WPERR 4, FMC_TOERR 5) and FMC_FLAG_END | FMC_FLAG_WPERR | FMC_FLAG_PGERR = 0x34. Since the final cleanup src/drivers holds gd32e23x_fmc.c and gd32e23x_fmc.h verbatim, so the four FMC functions carry the library names fmc_unlock, fmc_lock, fmc_flag_clear and fmc_page_erase, and flash_erase.c uses the library flag names.
- CMSIS SysTick_Config for the SysTick constants.
The KTH577X register names (KTH577X_REG_*) and the sensor command names (KTH577X_CMD_*) come from how the code uses them; no datasheet was available.

RW data (initialised)

| address | name | type | evidence |
|---|---|---|---|
| 20000004 | KTH577XAddress | uint8_t, 0x50 | I2C address byte sent first by every KTH577X*IIC function (with I2C_READ for reads) |
| 20000008 | SystemCoreClock | uint32_t, 72000000 | CMSIS name; read by systick_init |
| 2000000c | kth57cc_iic_00_left | iic_bus_t | name string in the object; PA0/PA1 pin functions; iic_*_dual |
| 20000034 | kth57cc_iic_01_right | iic_bus_t | name string in the object; PA4/PA5 pin functions; iic_*_dual |
| 2000005c | kth57cc_iic_current | iic_bus_t * | written by iic_bus_select, read by the single-bus iic_* functions |
| 20000060 | mcu_work_mode | uint8_t, 1 | written by processData (sub-command 0x07); main and joystick_process test for WORK_MODE_UPGRADE_WAIT (2) |
| 20000061 | uart_frame_mute | uint8_t, 2 | written by processData (sub-command 0x09); write_frame sends nothing while it is FRAME_MUTED (1) |

ZI data (zeroed)

| address | name | type | evidence |
|---|---|---|---|
| 20000068 | adc_count_start | uint32_t | ADC_CMP_IRQHandler stores mcu_time_ms here when more than 1000 ms passed and restarts both counts |
| 2000006c | adc_eoc_count | uint32_t | incremented by ADC_CMP_IRQHandler per end of conversion, cleared with the restart; never read |
| 20000070 | axis_data_left | uint8_t[5] | x and y (big endian) of the left sensor, written by KTH577XReadDataIIC_DUAL, KTH577XReadMeasureDataIIC_SINGLE(0), KTH577XReadRaweDataIIC(0); read by get_left_stick, transform_stick_data |
| 20000075 | axis_data_right | uint8_t[5] | same for the right sensor; read by get_right_stick, transform_stick_data |
| 2000007a | axis_raw_left | uint8_t[7] | 6 raw bytes of command 0xB1 (KTH577XReadRaweDataIIC(0), KTH577XReadDataIIC_DUAL length 13); copied to report left_raw by transform_stick_data |
| 20000081 | axis_raw_right | uint8_t[7] | same for the right sensor, report right_raw |
| 20000088 | cmd_parse_state | uint8_t | state of the McuProtocolMain byte parser (PARSE_HEAD_1 to PARSE_DATA) |
| 2000008a | cnt_ms | uint16_t | Timer_GetFlag counts consumed ms, wraps at 1000 |
| 2000008c | cnt_time_flags | uint8_t | Timer_GetFlag sets TIME_FLAG_* bits and clears the requested ones |
| 20000090 | comm_rx | struct mcu_rx | McuProtocolMain fills seq, cmd, length, payload, checksum, status; processCMD, processTestData, sendUartTest read it |
| 200002c8 | data_adc6_mean | uint32_t | ADC_CMP_IRQHandler stores data_filter_adc0 (channel 6, PA6, left trigger); read by get_adc_value |
| 200002cc | data_adc8_mean | uint32_t | same with data_filter_adc1 (channel 8, PB0, right trigger) |
| 200002d0 | data_adc_dma_buffer | uint16_t[2] | DMA channel 0 destination set by dma_config; read by ADC_CMP_IRQHandler |
| 200002d4 | data_cal_active | uint8_t | processData sets CAL_LEFT (0xA0, start of the calibration of the left stick) or CAL_RIGHT (0xA1); processWriteCalibration clears; joystick_process selects the 26-byte report |
| 200002d5 | data_cal_setup | sensor_flags | joystick_process sets a bit after data_reset_all (and data_set_mode) of that sensor and calls restore_sensor_data when the calibration ends; processWriteCalibration clears |
| 200002d8 | data_filter_adc0_index | int | next sample slot of data_filter_adc0, wraps at 128 |
| 200002dc | data_filter_adc0_result | int | output of data_filter_adc0 |
| 200002e0 | data_filter_adc0_slot | int | slot of data_filter_adc0_window_means, always 0 here |
| 200002e4 | data_filter_adc0_window | int[128] | the samples of data_filter_adc0 |
| 200004e4 | data_filter_adc0_window_means | int[1] | mean of the 128 samples, copied to the result |
| 200004e8 | data_filter_adc1_index | int | as above, data_filter_adc1 |
| 200004ec | data_filter_adc1_result | int | as above |
| 200004f0 | data_filter_adc1_slot | int | as above |
| 200004f4 | data_filter_adc1_window | int[128] | as above |
| 200006f4 | data_filter_adc1_window_means | int[1] | as above |
| 200006f8 | debounce | int | log string of set_parameter, which writes it; get_adc_value, get_left_stick, get_right_stick use it as deadband, joystick_process skips the analog reads at 0 |
| 200006fc | delay_us_counter | uint32_t, volatile | decremented by delay_us while nonzero, written nowhere else |
| 20000700 | frame_rate | int | log string of set_parameter, which writes it; joystick_process delays frame_rate ms after a report, main paces by the 10 ms flag at FRAME_RATE_TIMED (-1) |
| 20000704 | hold_adc_ch6 | uint32_t | get_adc_value(6): last returned value, replaced only beyond debounce |
| 20000708 | hold_adc_ch8 | uint32_t | get_adc_value(8): same |
| 2000070c | hold_left_x | int16_t | get_left_stick: last reported x |
| 2000070e | hold_left_y | int16_t | get_left_stick: last reported y |
| 20000710 | hold_left_y_updates | int16_t | get_left_stick: incremented on each y update up to 20; below 20 every read is reported |
| 20000712 | hold_right_x | int16_t | get_right_stick: last reported x |
| 20000714 | hold_right_y | int16_t | get_right_stick: last reported y |
| 20000716 | hold_right_y_updates | int16_t | get_right_stick: as for the left stick |
| 20000718 | joystick_report | joystick_report_t | set up by joystick_init, keys by read_key, triggers and axes by joystick_process, data_acquire, transform_stick_data; sent by sendCmdBuf(FRAME_CMD_STATUS, ...) |
| 20000734 | left_cal | struct calibration | processCalibrationData stores 0xA2 (center) and 0xA3 (points); processWriteCalibration writes it to the left sensor |
| 20000772 | left_cal_request | uint8_t | processCalibrationData sets CAL_REQUEST_CENTER and CAL_REQUEST_POINTS; processWriteCalibration acts on it and clears it |
| 20000773 | left_cal_written | uint8_t | processWriteCalibration copies the request into it once written |
| 20000774 | mcu_frame_seq | int | write_frame and sendUartTest count it 1 to 255 into frame byte 4 |
| 20000778 | mcu_fw_version | char[48] | main writes the version string with sprintf; processWaitingData sends it for COMMOD_VERSION |
| 200007a8 | mcu_ticks | uint32_t, volatile | SysTick_Handler counts 100 us ticks, wraps at 60000; never read |
| 200007ac | mcu_time_ms | uint32_t, volatile | SysTick_Handler counts ms; read by delay_ms, ADC_CMP_IRQHandler, main; cleared by timer_config |
| 200007b0 | mcu_time_subticks | uint8_t, volatile | SysTick_Handler ticks within the current ms (0 to 9) |
| 200007b1 | original_left | stick_cal_saved | KTH577XReadRegAll reads the registers of the left sensor at boot; restore_sensor_data(0) writes them back (its success log line); processWriteCalibration updates it |
| 200007f7 | original_right | stick_cal_saved | same for the right sensor |
| 20000840 | right_cal | struct calibration | processCalibrationData stores 0xA5 and 0xA6; processWriteCalibration writes it to the right sensor |
| 2000087e | right_cal_request | uint8_t | as left_cal_request |
| 2000087f | right_cal_written | uint8_t | as left_cal_written |
| 20000880 | rx_debug_byte | uint8_t | USART0_IRQHandler stores the received debug UART byte (& 0x7f) and echoes it |
| 20000884 | send_frame | struct uart_frame, volatile | filled by sendCmdBuf, sendCmdData0, sendCmdData0Buf, processWaitingData; sent by write_frame |
| 200008c4 | send_queue | struct waiting_queue | processData, processTestData, set_parameter push sub-commands; waiting_queue_process pops one per main loop pass for processWaitingData |
| 200008d6 | send_report_enable | uint8_t | set to 1 by set_parameter; joystick_process sends nothing and main sends COMMOD_NOP every 500 ms while it is 0 |
| 200008d7 | sensor_reg_value | uint8_t[2] | processWriteCalibration builds register words in it for KTH577XWriteRegIIC_SIGNAL |
| 200008da | tick_ms_pending | uint16_t | SysTick_Handler adds one per ms, Timer_GetFlag consumes one per call |
| 200008dc | timer2_update_count | uint32_t | TIMER2_IRQHandler counts updates; ADC_CMP_IRQHandler clears it with the 1 s restart; never read otherwise |
| 200008e0 | usart1_dma_rx_buffer | uint8_t[32] | DMA_Config: DMA channel 4 memory address (USART1 receive) |
| 20000900 | usart1_dma_tx_buffer | uint8_t[32] | DMA_Config: DMA channel 3 memory address (USART1 transmit) |

Fields and constants changed in this pass
- struct stick_record key bytes: keys_low (dpad_up, dpad_down, dpad_left, dpad_right, north, west, east, south) and keys_high (tl, tr, select, start, thumbl, thumbr, mode, back), bit order of rsinput keymap[]. read_key fills them from PA9, PA10, PB2, PA8, PA15, PB3, PA11, PA12 and PA7, PB1, PB5, PB8, PA13, PA14, PB4, PB7.
- sensor_flags: bit 0 is left, bit 7 right (the old field names had them swapped). Bit 0 is set by sub-command 0xA0 (start of the calibration of the left stick), leads to iic_bus_select(0) (kth57cc_iic_00_left) and restore_sensor_data(0) (original_left).
- stick_cal_saved.regs_01_04: the 8 bytes of registers 0x01 to 0x04 read by KTH577XReadRegAll.
- Sub-commands COMMOD_* (odin3_mcu.h), frame head and offsets FRAME_* (odin3_mcu.h, shared by protocol.c and uart1_frame.c) and parser states PARSE_* (protocol.c), KTH577X commands KTH577X_CMD_* and status values (i2c_kth.h), KTH577X registers KTH577X_REG_* and calibration control values CAL_CTRL_AFTER_* (odin3_mcu.h; CAL_CTRL_AFTER_* named by the step after which processWriteCalibration and restore_sensor_data write them).
