Odin 3 controller MCU application firmware, how it works (state 2026-12-19)

This describes the stock application image mcuapp_firmware.bin (18440 bytes, linked at 0x08002800, version 10.001.01 of 2025-12-12, sha256 fbc935ba775f642a2fde16d452793a0c5bc0fdc8b696127735df2ee3824bfc5f) as reconstructed in a matching decompile, which is not published. build/link.sh rebuilds a byte-identical image from that source. Addresses are image addresses. Every statement comes from the code unless it ends with "(inference)". Nothing here was measured on hardware.

Chip and image

- GigaDevice GD32E230 class Cortex-M0, GD32E23x firmware library V1.0.0 for the peripherals (ADC, DMA, FMC, GPIO, RCU, TIMER, USART, misc), GD32E23x startup file V1.0.0.
- Built with Arm Compiler 6.18 (armclang -Os -fshort-enums -fshort-wchar -g, the Keil MDK defaults), armlink --library_type=microlib --strict with default literal pool merging, startup assembled by armasm with __MICROLIB.
- Flash layout. A bootloader below 0x08002400 (not part of this image), a 1 KB marker page at 0x08002400 whose word at 0x08002404 holds the application version, and this application from 0x08002800 (inference for the bootloader part, from the erase in the upgrade path and the Retroid Pocket Nova analysis in portare-ch/portareos issue 447).
- RAM. 0x68 bytes of initialised data at 0x20000000, 0x10b8 bytes of zeroed data from 0x20000068 including a 0x800 byte stack, initial stack pointer 0x20001120.

Boot and clocks

- Reset_Handler 0x080028e0 calls SystemInit 0x08003810, then the microlib entry, which copies the initialised data and clears the rest (__scatterload 0x08002b34), then main 0x08004fd8.
- SystemInit resets the RCU, starts IRC8M, starts the 12 MHz crystal (HXTAL, startup timeout 0x800 polls), sets 2 flash wait states, AHB, APB1 and APB2 dividers 1, PLL = HXTAL x 6 = 72 MHz as system clock, and sets VTOR to 0x08000000. SystemCoreClock is 72000000.
- main sets VTOR to 0x08002800, enables the GPIOA and GPIOB clocks, starts SysTick at 10 kHz (systick_init 0x080061bc), sets up the debug UART (uart0_config 0x080064a4) and the Android UART (uart1_config 0x08006570, which also runs DMA_Config 0x08002c00), clears PRIMASK (interrupts on), sets up the key pins and the report buffer (joystick_init 0x08004bdc), writes the version string into mcu_fw_version with sprintf, starts the trigger ADC (adc_init 0x08003c88), drives both sensor I2C buses idle high (kth_iic_gpio_init 0x08004f68, then 10 ms), waits for the 25 ms flag, prints "E:main(96) <version>", reads and prints the calibration data registers of both sensors (joystick_calibration 0x08004ba8), waits for the 10 ms flag and enters the main loop.
- The interrupts used are ADC_CMP (IRQ 12), TIMER2 (IRQ 16), USART1 (IRQ 28) and SysTick. nvic_irq_enable 0x0800511c gives all of them priority 0, SysTick ends at priority 0 too, so none of them preempts another. The DMA channel 3/4 interrupt is enabled in the NVIC but has only the default handler, and no DMA channel interrupt is switched on (inference that it never fires). USART0 has an interrupt handler but the application never enables its NVIC line, so it runs only if the bootloader left that line enabled (inference).

Main loop (main, loop from 0x08005044)

1. If frame_rate >= 0, joystick_process 0x08004e0c builds and sends one report.
2. waiting_queue_process 0x080067b4 answers at most one queued Android command (processWaitingData 0x080055d8).
3. If the 10 ms flag is set and frame_rate == -1, joystick_process runs. So frame_rate -1 gives one report every 10 ms, frame_rate >= 0 gives free running reports, and frame_rate <= -2 gives no reports at all.
4. Every 500 ms, sendCmdData0(1, 7) while mcu_work_mode == 2, and sendCmdData0(1, 1) while reports are not enabled (send_report_enable == 0). These are 10-byte status frames.
5. Every 1000 ms a debug line on USART0 with the ms since boot, report enable, debounce and work mode.

joystick_process returns at once while send_report_enable == 0 (no set_parameter received since boot) or mcu_work_mode == 2.

Time base, timers and delays

- SysTick_Handler 0x080037bc runs at 10 kHz (reload SystemCoreClock / 10000). mcu_ticks counts 100 us ticks and wraps at 60000 (nothing reads it). Every 10th tick it increments mcu_time_ms (ms since boot) and tick_ms_pending (ms not yet consumed).
- Timer_GetFlag 0x08003934 consumes one pending ms per call and keeps a ms counter cnt_ms that wraps at 1000. It sets flag bits in cnt_time_flags, 0x01 every ms, 0x02 every 5, 0x04 every 10, 0x08 every 25, 0x10 every 50, 0x20 every 100, 0x40 every 500, 0x80 every 1000 ms. It returns 1 and clears the bits when one of the requested bits is set. Because it consumes only one ms per call and the loop calls it three times per pass, the 10, 500 and 1000 ms flags fall behind real time whenever a loop pass takes longer than about 3 ms (inference from the code, the backlog is kept in tick_ms_pending).
- delay_ms 0x08003ffc busy waits on mcu_time_ms, so delay_ms(N) waits between N-1 and N ms. Its wrap correction adds 60000 when the counter is below the start, which only happens at the 32-bit wrap (vendor bug, harmless).
- delay_us 0x0800402c is a counted loop with a volatile 16-bit index, no time base. The I2C buses call it with 8 per half bit.
- TIMER2 0x40000400 runs at 72 MHz / 72 / 11 = 90.9 kHz (prescaler 71, period 10, timer_config 0x08006208). TIMER2_IRQHandler 0x08003900 clears the update flag, starts an ADC conversion by software trigger and counts in timer2_update_count. TIMER2 only paces the ADC.

Keys

- read_key 0x08005cd4 reads 16 GPIO inputs with pull-up, active low, once at the start of every report, with no debounce and no filter. Report byte 0, bit 0 first, is PA9, PA10, PB2, PA8, PA15, PB3, PA11, PA12. Byte 1 is PA7, PB1, PB5, PB8, PA13, PA14, PB4, PB7. PA13 and PA14 are the SWD pins.
- joystick_init 0x08004bdc sets 18 pins as inputs with pull-up (the 16 keys plus PA6 and PB0, which adc_init then switches to analog), clears keys and triggers and sets the four axes to 1500.

Triggers (ADC, TIMER2, DMA, averaging)

- PA6 (ADC channel 6) and PB0 (channel 8), set up by adc_init, rcu_config 0x08005c70 (ADC clock APB2 / 6 = 12 MHz), dma_config 0x080040a0 and adc_config 0x08003b64. Scan mode over the two channels, sample time 7.5 cycles, hardware oversampling x16 with a 4-bit shift, software trigger, results moved by DMA channel 0 in circular mode into data_adc_dma_buffer[2], end of conversion interrupt.
- ADC_CMP_IRQHandler 0x08002b9c passes data_adc_dma_buffer[0] through data_filter_adc0 0x08003e6c into data_adc6_mean and data_adc_dma_buffer[1] through data_filter_adc1 0x08003edc into data_adc8_mean, and counts conversions per second in adc_eoc_count (nothing reads the count).
- Each filter stores 128 samples and, every 128th call, replaces its output with the mean of those 128 samples. The output is a block mean that changes once per 128 conversions.
- One scan is 2 channels x 16 oversampled conversions x (7.5 + 12.5) ADC cycles = 640 cycles = 53 us at 12 MHz, so the ADC cannot follow the 11 us TIMER2 triggers and completes a scan about every 53 to 55 us (inference, conversion time from the GD32E23x datasheet formula sampling time + 12.5 cycles, not measured). Then a trigger value updates only about every 7 ms (128 x 55 us), and a step on the trigger shows partly in the next block mean and fully one block later, 7 to 14 ms after the step (inference).
- get_adc_value 0x08004314 returns the new value of channel 6 or 8 only when it differs from the last returned value by more than debounce, else the last returned value.

Sticks (KTH577X Hall sensors)

- Two KTH577X sensors at I2C address 0x50 (KTH577XAddress, 7-bit 0x28), each on its own bit-banged bus. Bus 0 (kth57cc_iic_00_left, PA0 SCL, PA1 SDA) and bus 1 (kth57cc_iic_01_right, PA4 SCL, PA5 SDA). The bus objects hold pin functions and the half-bit delay 8. kth57cc_iic_current selects the bus for the single-bus functions (iic_bus_select 0x08004720). The _dual functions (iic_start_dual 0x080049a8, iic_send_byte_dual 0x080048d4, iic_read_byte_dual 0x080047fc and the others from 0x080046b8 to 0x08004b2c) drive both buses in the same step. Every SDA direction change runs gpio_mode_set, a 16-pin loop.
- Sensor commands. 0xB0 start a measurement and read 4 bytes (x high, x low, y high, y low). 0xB1 read raw data (3 skipped bytes, 6 raw bytes, the 4 measurement bytes), read after delay_us(80). 0xA0 write registers (register, word count, data, then a status byte after 10 ms, 0 ok, 2 fail, 15 ms for register 4). 0xA1 read registers (register, word count, then after 3 ms one skipped byte and the data, then 5 ms). 0xA2 save the registers to the sensor EEPROM (status after 25 ms, 0x10 success, 0x11 fail).
- Functions. KTH577XSendCommandIIC 0x08003234 (both buses, no stop), KTH577XReadDataIIC_DUAL 0x08002d00 (repeated start, delay_us(wait), 4 or 13 bytes per sensor), KTH577XReadMeasureData 0x08002da8 (0xB0 on both buses then 4 bytes after delay_us(20)), KTH577XReadMeasureDataIIC_SINGLE 0x08002dd4 and KTH577XReadRaweDataIIC 0x08002e84 (one bus), KTH577XReadRegIIC_SINGAL 0x0800314c, KTH577XWriteRegIIC_SIGNAL 0x08003320, KTH577XReadReg 0x08002f94 and KTH577XWriteReg 0x080032a8 (both sensors one after the other, plus 5 ms), KTH577XWriteToEEPROM 0x0800348c, KTH577XInit 0x08002cb2 (register 4 of sensor 0 gets bits 0xC0 set, sensor 1 gets them cleared, both get 0x03 in the second byte, meaning of the bits unknown).
- Measurement bytes land in axis_data_left (sensor 0) and axis_data_right (sensor 1), raw bytes in axis_raw_left and axis_raw_right. The 0xB0 command and the read are only delay_us(20) apart, so each read probably returns the previous conversion (inference, no datasheet checked).
- get_left_stick 0x080043ac and get_right_stick 0x08004454 turn the big endian x and y of sensor 0 and 1 into value - 1024 and update a report axis only when it moved more than debounce, or during the first 20 reads after boot.
- transform_stick_data 0x080063c0 (26-byte reports only) copies the three raw words of one sensor and scales its axes as (value - 1024) x 6.8.

Report building (joystick_process 0x08004e0c)

- Normal path, used while data_cal_active == 0. The Linux rsinput driver never sends 0xA0 or 0xA1, so this is the path in use. read_key, then when debounce != 0 both triggers through get_adc_value and data_acquire 0x08003e48, which reads both sensors in one dual-bus transaction (0xB0 then 4 bytes) and runs both stick filters. Then sendCmdBuf(2, report, 14). With debounce == 0 the analog values are not read and stay stale.
- Calibration path, used while data_cal_active has bit 0 or bit 7 set. Payload 26 bytes. Sets up the sensor once (data_reset_all, plus data_set_mode for bit 0), runs processWriteCalibration, then per set bit a raw read of one sensor, transform_stick_data, a single-bus measurement read and a stick filter. For bit 0 it reads raw data of sensor 0 but the measurement of sensor 1 into the right axes, for bit 7 the reverse.
- After the send, if frame_rate >= 1, delay_ms(frame_rate).
- Report payload (little endian halfwords). [0..1] keys, [2..3] trigger PA6, [4..5] trigger PB0, [6..9] left x and y, [10..13] right x and y, in 26-byte reports then [14..19] left raw words and [20..25] right raw words.

Android protocol (USART1)

- USART1 0x40004400 on PA2 TX and PA3 RX, 115200 baud 8N1, receive interrupt. USART1_IRQHandler 0x08003a6c passes each byte to McuProtocolMain 0x08003530, so frame parsing and command handling run inside the interrupt, including the blocking debug prints of the handlers.
- Frame in both directions. A5 D3 5A 3D, sequence, command, length low, length high, payload, checksum. The checksum is the XOR of sequence, command, both length bytes and the payload.
- Receive. McuProtocolMain is a byte state machine (cmd_parse_state) that fills comm_rx. Payloads of 280 bytes or more are dropped with a log line. A checksum error logs the frame as hex. A frame with length 0 is accepted only when sequence XOR command is 0, because its length high byte (0) also serves as its checksum, and processCMD then only logs it. The received sequence number is not checked. processCMD 0x080051a8 handles only frame command 0x01 and passes the payload to processData 0x08005364, payload[0] is the sub-command.
- Send. sendCmdBuf 0x08005f60, sendCmdData0 0x08005fb8 and sendCmdData0Buf 0x08005fd4 fill the frame buffer send_frame and call write_frame 0x080067dc, which sets the sequence byte (mcu_frame_seq, 1 to 255, shared by all frames), computes the checksum and sends every byte with uart1_send_byte 0x08006600, which polls TBE. Nothing is sent while uart_frame_mute == 1. DMA_Config prepares USART1 DMA channels 3 (transmit) and 4 (receive) and enables the USART transmit DMA request, but leaves both channels disabled, so all sending is polled by the CPU.

Sub-commands from Android (frame command 0x01, payload[0])

- 0x01. Queued, reply cmd 1 payload [01].
- 0x02. Queued, reply cmd 1 payload [02, version string] (sendCmdData0Buf, 33 characters and a 43-byte frame for a two-digit version).
- 0x05. set_parameter 0x080060e4 when the payload length is not 2 to 9. payload[1] must be 1, then debounce = big endian payload[2..5], frame_rate = big endian payload[6..9], send_report_enable = 1, log both values, queued reply cmd 1 payload [05]. Other payload[1] values log "unknown data1".
- 0x06. Queued, reply cmd 1 payload [06 16].
- 0x07. mcu_work_mode = payload[1] (initial 1, 2 stops reports and sends status 7 every 500 ms), no reply.
- 0x08. processTestData 0x08005524 copies the payload into the test frame, queued reply sendUartTest 0x08006038, which echoes the payload as cmd 1 and sends with uart1_send_byte directly, so the mute does not apply to it. The receive status written at test byte 1 is overwritten by the frame header before sending.
- 0x09. uart_frame_mute = payload[1] (initial 2, 1 mutes write_frame), no reply.
- 0xA0 and 0xA1. Start (payload[1] != 0) or end the calibration mode of bit 0 (0xA0, logged as left) or bit 7 (0xA1, logged as right) in data_cal_active. Ending 0xA0 clears bits 0 and 7 and the four calibration request and done bytes, ending 0xA1 clears bit 7 only.
- 0xA2 and 0xA5 (center, 4 bytes) and 0xA3 and 0xA6 (points, 58 bytes), only while data_cal_active & 0x81. processCalibrationData 0x08005234 stores them into the calibration block left_cal (0xA2, 0xA3) or right_cal (0xA5, 0xA6), sets request bit 0 (center) or 1 (points) in left_cal_request or right_cal_request and prints the data as hex.
- 0xE9. Queued, then the upgrade path below.
- Other sub-commands, 0x03 and 0x04 included, only log the sub-command as unknown.
- Replies go through the 16-entry queue send_queue and are sent from the main loop, one per pass.

Parameters from Android

- debounce is a deadband for triggers and sticks, not a key debounce. A value is reported only when it changed by more than debounce. 0 switches the analog reads off.
- frame_rate is a delay, not a rate. 0 is no delay, N >= 1 adds delay_ms(N) after each report, -1 switches to one report per 10 ms flag, <= -2 stops reports.
- mcu_work_mode (0x07) and uart_frame_mute (0x09) as above. send_report_enable is set only by set_parameter and never cleared.

Calibration flows

- Boot. joystick_calibration reads registers 0x01 (8 bytes), 0x20 (10), 0x27 (28) and 0x42 (24) of both sensors into the saved copies original_left and original_right (KTH577XReadRegAll 0x08002fd0), prints them, compares them with the table KTH577XRegDefault at 0x08006d58 and prints whether an update is needed. The result is not used. Then KTH577XInit.
- Start. 0xA0 or 0xA1 with payload[1] != 0 sets the bit. The next report pass selects the bus, clears registers 0x20 to 0x24, 0x27 to 0x34 and 0x42 to 0x4d and sets register 4 to 0x0300 (data_reset_all 0x08003f4c, 32 register writes of at least 10 ms each), for bit 0 also sets register 4 bits 0xC0 (data_set_mode 0x08003fcc), and records the set-up in data_cal_setup.
- Center. When the request byte is 1, processWriteCalibration 0x080056cc writes the center to registers 0x27 and 0x28, sets register 0x20 to 0x20 and keeps the center in the saved copy.
- Circle and anti-deadzone. When the request byte is 3 (center and points received), it writes the circle points to register 0x29 (24 bytes), register 0x20 = 0x30, the anti-deadzone points to register 0x42 (24 bytes), register 0x20 = 0x38, the mode block to register 0x20 and then the mode and control bytes, updates the saved copy, sets register 4, saves to the sensor EEPROM (0xA2), and clears the calibration bit in data_cal_active and data_cal_setup. A request of 2 alone writes nothing.
- Restore. When the calibration bit is cleared by an end command while data_cal_setup still records a set-up sensor, restore_sensor_data 0x08005e80 writes the saved copy back (center, circle, anti, values, mode), without an EEPROM save.

Debug console (USART0)

- USART0 0x40013800 on PB6 TX and PB7 RX, 115200 baud. printf (0x08006840) goes through fputc 0x080042ec, which writes a byte and polls TBE, so every debug print blocks the caller for its full line time (about 87 us per character). USART0_IRQHandler 0x08003a1c would echo received bytes masked to 7 bits.
- Log lines go to USART0 with the function name and the source line in front. The image holds about 60 debug texts, the version line at start, the 1 s status line, dumps of the sensor registers, stick update notices, I2C acknowledge and error messages with the function name, calibration save, clear and restore results, the calibration start and end of each stick, a receive length with a hex dump, an unknown ADC channel, the protocol errors (checksum, length, unknown command and sub-command, with hex dumps), the set_parameter values, the update request and the reset notice.

Flash and the upgrade path

- Sub-command 0xE9 is queued. processWaitingData logs the request and calls drv_system_upgrade 0x08004210, which erases the page at 0x08002400 with flash_erase 0x08004224 (GD32E23x library calls fmc_unlock 0x080042cc with keys 0x45670123 and 0xCDEF89AB, fmc_flag_clear 0x08004248 of END, WPERR and PGERR (0x34), fmc_page_erase 0x08004260 with the library busy timeout, fmc_flag_clear, fmc_lock 0x08004250), then drv_system_reset 0x080041c8 logs "wait reboot!" and resets through AIRCR (nvic_system_reset 0x08005174).
- The erased page also holds the version word at 0x08002404 that get_app_version 0x080043a0 reads. The bootloader then finds no valid application marker and stays in upgrade mode, where the Android updater sends the new image (inference from the Nova analysis, the bootloader is not in this image).
- The application never writes flash itself and has no other path into the bootloader.

Report timing

- No timer gates the reports in the default configuration (frame_rate 0). The report period is the length of one main loop pass.
- In the normal path one pass is read_key (16 gpio_input_bit_get calls), two get_adc_value calls, one dual-bus sensor transaction, the two stick filters, a 23-byte frame sent by polling, waiting_queue_process and three Timer_GetFlag calls.
- The 23-byte frame takes 23 x 10 / 115200 = 2.0 ms of line time. write_frame returns once the last byte is in the data register, so the CPU waits about 1.8 ms per report.
- The dual-bus transaction (start, address, 0xB0, repeated start, address, delay_us(20), 4 bytes, stop) makes about 170 calls of delay_us(8) plus about 6 indirect pin calls per bit and a gpio_mode_set per direction change. Estimated 0.6 to 0.9 ms (inference from instruction counts).
- Interrupt load. TIMER2 at 90.9 kHz, the ADC interrupt at about 18 kHz (if the scan time above is right) and SysTick at 10 kHz, all at the same priority. Estimated 10 to 15 percent of the CPU (inference), which stretches the non-UART part of the pass.
- Sum, about 2.6 to 3.0 ms per pass, 330 to 385 reports per second (inference), which fits the 344 per second measured on the device (armada#808).
- Once per second the 1000 ms debug line (about 30 characters at 115200, about 2.6 ms) is printed by polling in the main loop, so one report gap per second is about twice as long (inference from the code path, not measured).
- A key press is sampled at the start of a pass and sent in that pass's frame, so the MCU adds between about 2 ms (the frame time) and one pass plus the frame time, about 5 ms (inference).
- Stick values are sampled once per pass, and the sensor read likely returns the previous conversion (inference).
- Trigger values come from 128-sample block means that change about every 7 ms, so they lag the keys and sticks by several ms (inference, see Triggers).
- In the calibration path the payload is 26 bytes (35-byte frame, 3.0 ms line time) and each pass adds a raw and a measurement read per enabled sensor. The set-up and register writes of the calibration flows block the loop for tens to hundreds of ms (each register write waits at least 10 ms).

Ways the code points to for faster or lower latency reports (inference, not tried)

- Send the report by DMA (the channels are already prepared by DMA_Config) so the 1.8 ms transmit wait overlaps the sensor read.
- Raise the USART1 baud rate on both sides.
- Shorten the I2C half-bit delay (iic_bus_t.delay 8) if the sensors allow a faster bus.
- Lower the ADC oversampling or the 128-sample average for faster triggers.
- Drop or move the 1000 ms debug print.
