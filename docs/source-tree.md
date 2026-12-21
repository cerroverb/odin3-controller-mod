Source tree of the Odin 3 controller MCU application (GD32E230, app image 18440 bytes at 0x08002800), final state 2026-12-19.

src/ rebuilds the stock image mcuapp_firmware.bin byte for byte (sha256 fbc935ba775f642a2fde16d452793a0c5bc0fdc8b696127735df2ee3824bfc5f). docs/BUILD.md has the steps, the tool versions and where they come from. In short, build/link.sh compiles every src/**/*.c with armclang 6.18 `--target=arm-arm-none-eabi -mcpu=cortex-m0 -Os -fshort-enums -fshort-wchar -g` (build/compile.sh), assembles src/startup/startup_gd32e23x.s with armasm `--cpu=Cortex-M0 --apcs=interwork --pd "__MICROLIB SETA 1"`, links with armlink `--cpu=Cortex-M0 --library_type=microlib --strict` and build/odin.sct (Keil default layout, IROM 0x08002800, IRAM 0x20000000, default literal pool merging), writes build/odin.bin with fromelf and compares it with the answer key.

The objects with strings go first in the link (main, protocol, kth577x, iic_pins). armlink keeps one .rodata.str1.1 section per object in input order, sorts the strings inside each section by their reversed text (tail merging) and keeps the first copy of a duplicate string. The image has three such sorted runs (main, protocol, kth577x), which fixes the file grouping of every function that owns a shared string.

To check functions one by one, run `cat src/symbols.txt src/*/symbols.txt > /tmp/odin3-symbols.txt`, then `python3 -I tools/matchcheck.py --ledger=src/GROUP/ledger.tsv --symbols=/tmp/odin3-symbols.txt` per ledger. The symbol files hold every function name of the ledgers and the RAM and rodata names.

Rules the tree keeps
- Functions are placed in ASCII order of their names (sections .text.NAME), so every function name sorts to its image address.
- RAM objects are placed in ASCII order of their names within RW data and within ZI data. Every RAM object is defined once, in the file that writes it, with its true size and alignment. Every RAM object has a descriptive name, chosen so that the ASCII order of the names equals the address order in each group (table and evidence in docs/names.md). A new or changed name must keep that order, or every later object moves. The link places all 66 RAM objects at their image addresses, initial SP 0x20001120.
- RW initial values are KTH577XAddress = 0x50, SystemCoreClock = 72000000, the two I2C bus objects, kth57cc_iic_current = &kth57cc_iic_00_left, mcu_work_mode = 1, uart_frame_mute = 2.
- Every firmware function called from another source file, every RAM object used by more than one file, and every constant or type shared by more than one group is declared once, in src/include/odin3_mcu.h (or in i2c_kth.h, protocol.h and drivers/board.h for what only one group uses), with the signature or type of its definition. GD32E23x registers, bits, types and library functions come only from the library headers (src/drivers/gd32e23x.h and the gd32e23x_*.h it includes). No source file declares a function or object locally that a header already declares.
- Byte views are casts at the use (CAL_BYTES in process_write_calibration.c, TEST_FRAME in protocol.h) or union members (joystick_report_t joystick_report, stick_cal_saved original_left and original_right). The byte offsets CAL_REGS_* are derived from stick_cal_saved with offsetof.
- write_frame reads the frame length through struct frame_head (uart1_frame.c), a packed view of the frame head. It is kept apart from struct uart_frame (protocol.h) on purpose. The packed 16-bit read keeps clang from folding the end test of the checksum loop, which the firmware does not do.
- The calibration blocks left_cal and right_cal are 62-byte struct calibration objects declared and defined with alignment 4, followed by their request and written bytes as separate variables (0x772, 0x773, 0x87e, 0x87f). Struct fields for the two bytes break processWriteCalibration (the compiler then shares one base address), so they stay separate.
- Read-only data. KTH577XRegDefault (70 bytes, 0x08006d58) sorts before .rodata.cst8. fw_version_format in main.c is a named static array whose section sorts between .rodata.cst8 and .rodata.str1.1, where the image has the version string (a string literal there is placed inline in main and breaks the match).

Files

- src/startup/startup_gd32e23x.s. GD32E23x startup V1.0.0 (vector table, Reset_Handler, weak default handlers), Stack_Size 0x800. Source URL in src/startup/NOTES.md.
- src/include/odin3_mcu.h. Prototypes of the firmware functions called from another source file, printf and sprintf of microlib, the frame layout (FRAME_HEAD_*, FRAME_SEQ to FRAME_OVERHEAD), the command and sub-command codes, the report, calibration and queue types, and the one declaration of every RAM object used by more than one file.
- src/flash_erase.c. flash_erase, the page erase of the upgrade path, calling the GD32E23x FMC library.
- src/drivers/gd32e23x*.h, gd32e23x_adc.c, gd32e23x_dma.c, gd32e23x_fmc.c, gd32e23x_gpio.c, gd32e23x_rcu.c, gd32e23x_timer.c, gd32e23x_usart.c. GigaDevice GD32E23x firmware library V1.0.0, verbatim (source in src/drivers/NOTES.md). gd32e23x.h is the reduced library header (no CMSIS includes) that includes the module headers.
- src/drivers/board.h. Board setup functions called only inside the drivers group.
- src/drivers/rcu_config.c, adc_config.c, adc_init.c, dma_config.c, timer_config.c. Trigger ADC bring-up (clocks, PA6 and PB0 analog, ADC DMA into data_adc_dma_buffer, TIMER2 trigger at 90.9 kHz). dma_config.c defines data_adc_dma_buffer.
- src/drivers/USART2_gpio_config.c, uart0.c, uart1.c, fputc.c. Debug UART (USART0, printf) and Android link UART (USART1, 115200 8N1).
- src/drivers/uart1_frame.c. waiting_queue_process and write_frame (sequence number mcu_frame_seq, XOR checksum, blocking send).
- src/drivers/transform_stick_data.c. Raw KTH577X bytes into the report (axes scaled by 6.8, raw words).
- src/i2c_kth/i2c_kth.h. Bus type iic_bus_t, the bus objects, the I2C functions and the KTH577X commands of the group.
- src/i2c_kth/iic_pins.c. Pin operations of both buses and the bus objects kth57cc_iic_00_left, kth57cc_iic_01_right, kth57cc_iic_current.
- src/i2c_kth/iic.c. Bit-banged I2C, single bus and both buses in step.
- src/i2c_kth/kth577x.c, kth577x_measure.c, restore.c. KTH577X sensor access, check and write-back of the sensor registers. kth577x.c also holds data_reset_all and processCalibrationData (their strings sit in the sorted string run of the KTH577X functions in the image), and defines KTH577XAddress, the sensor data bytes axis_data_left, axis_data_right, axis_raw_left, axis_raw_right, KTH577XRegDefault and the calibration blocks left_cal and right_cal with their request and written bytes.
- src/i2c_kth/data.c. data_acquire, the two 128-sample ADC averages (data_filter_adc0_index to data_filter_adc1_window_means), data_set_mode.
- src/i2c_kth/delay.c. delay_ms, delay_us (delay_us_counter).
- src/main/main.c. Main loop and the version string mcu_fw_version.
- src/main/system_init.c. SystemInit (system_gd32e23x.c with system_clock_config inlined) and SystemCoreClock.
- src/main/systick.c, timer_flag.c. SysTick_Handler (100 us ticks, ms counter mcu_time_ms) and Timer_GetFlag (1 ms to 1000 ms flags).
- src/main/adc_irq.c, tim3_irq.c. ADC_CMP_IRQHandler (filters, conversion count) and TIMER2_IRQHandler (ADC trigger).
- src/main/dma_config.c. DMA_Config (USART1 DMA channels, buffers usart1_dma_rx_buffer and usart1_dma_tx_buffer).
- src/main/joystick_init.c, read_key.c, joystick_value.c, joystick_process.c, joystick_calibration.c, kth_iic_gpio_init.c. Key pins, report buffer joystick_report, stick and trigger values, the report path, sensor bring-up.
- src/main/process_write_calibration.c. processWriteCalibration (calibration from Android into the sensors, saved copies original_left and original_right).
- src/main/misc.c. nvic_irq_enable, nvic_system_reset, nvic_vector_table_set (GD32E23x misc with the CMSIS NVIC helpers it inlines).
- src/main/handlers.c, drv_system_reset.c, drv_system_upgrade.c. Fault handlers, reset and the request for the bootloader.
- src/protocol/protocol.h. Receive state and frame types and the protocol declarations.
- src/protocol/protocol.c. processWaitingData, frame senders, sendUartTest, set_parameter, processTestData, then processData, processCMD and McuProtocolMain (byte parser), in the order of their __LINE__ values. Defines mcu_work_mode, uart_frame_mute, the receive state comm_rx, the command queue send_queue, debounce, frame_rate, the frame send_frame and the report enable send_report_enable. set_parameter is variadic so that processData keeps passing the 0 the firmware passes.
- src/protocol/systick.c, usart_it.c. systick_init (10 kHz) and the two USART interrupt handlers.
- src/*/NOTES.md hold the per-function notes of each group, src/*/ledger.tsv and src/*/symbols.txt the checker input.

Linked image compared with the key (build/link.sh, 2026-12-19)
- 18440 of 18440 bytes equal in place, cmp with the key silent, sha256 fbc935ba775f642a2fde16d452793a0c5bc0fdc8b696127735df2ee3824bfc5f.
- By region. Vector table 204 of 204, code 17540 of 17540 (172 functions incl. startup and microlib), rodata 548 of 548, region table 32 of 32, RW init data 104 of 104.
- Library and startup parts of the image by name and source in docs/library.md.

Per-function status (address, function, file, build, ledger size, checker verdict with tools/matchcheck.py)

| address | function | file | build | size | status |
|---|---|---|---|---|---|
| 08002b9c | ADC_CMP_IRQHandler | main/adc_irq.c | ac6/6.18 | 100 | MATCH |
| 08002c00 | DMA_Config | main/dma_config.c | ac6/6.18 | 176 | MATCH |
| 08002cb0 | HardFault_Handler | main/handlers.c | ac6/6.18 | 2 | MATCH |
| 08002cb2 | KTH577XInit | i2c_kth/kth577x.c | ac6/6.18 | 78 | MATCH |
| 08002d00 | KTH577XReadDataIIC_DUAL | i2c_kth/kth577x.c | ac6/6.18 | 168 | MATCH |
| 08002da8 | KTH577XReadMeasureData | i2c_kth/kth577x_measure.c | ac6/6.18 | 42 | MATCH |
| 08002dd4 | KTH577XReadMeasureDataIIC_SINGLE | i2c_kth/kth577x.c | ac6/6.18 | 172 | MATCH |
| 08002e84 | KTH577XReadRaweDataIIC | i2c_kth/kth577x.c | ac6/6.18 | 240 | MATCH |
| 08002f94 | KTH577XReadReg | i2c_kth/kth577x.c | ac6/6.18 | 58 | MATCH |
| 08002fd0 | KTH577XReadRegAll | i2c_kth/kth577x.c | ac6/6.18 | 380 | MATCH |
| 0800314c | KTH577XReadRegIIC_SINGAL | i2c_kth/kth577x.c | ac6/6.18 | 220 | MATCH |
| 08003234 | KTH577XSendCommandIIC | i2c_kth/kth577x.c | ac6/6.18 | 116 | MATCH |
| 080032a8 | KTH577XWriteReg | i2c_kth/kth577x.c | ac6/6.18 | 120 | MATCH |
| 08003320 | KTH577XWriteRegIIC_SIGNAL | i2c_kth/kth577x.c | ac6/6.18 | 364 | MATCH |
| 0800348c | KTH577XWriteToEEPROM | i2c_kth/kth577x.c | ac6/6.18 | 164 | MATCH |
| 08003530 | McuProtocolMain | protocol/protocol.c | ac6/6.18 | 644 | MATCH |
| 080037b4 | NMI_Handler | main/handlers.c | ac6/6.18 | 2 | MATCH |
| 080037b6 | PendSV_Handler | main/handlers.c | ac6/6.18 | 2 | MATCH |
| 080037b8 | SVC_Handler | main/handlers.c | ac6/6.18 | 2 | MATCH |
| 080037bc | SysTick_Handler | main/systick.c | ac6/6.18 | 68 | MATCH |
| 08003810 | SystemInit | main/system_init.c | ac6/6.18 | 240 | MATCH |
| 08003900 | TIMER2_IRQHandler | main/tim3_irq.c | ac6/6.18 | 52 | MATCH |
| 08003934 | Timer_GetFlag | main/timer_flag.c | ac6/6.18 | 232 | MATCH |
| 08003a1c | USART0_IRQHandler | protocol/usart_it.c | ac6/6.18 | 80 | MATCH |
| 08003a6c | USART1_IRQHandler | protocol/usart_it.c | ac6/6.18 | 40 | MATCH |
| 08003a94 | USART2_gpio_config | drivers/USART2_gpio_config.c | ac6/6.18 | 110 | MATCH |
| 08003b04 | adc_calibration_enable | drivers/gd32e23x_adc.c | ac6/6.18 | 32 | MATCH |
| 08003b24 | adc_channel_length_config | drivers/gd32e23x_adc.c | ac6/6.18 | 64 | MATCH |
| 08003b64 | adc_config | drivers/adc_config.c | ac6/6.18 | 128 | MATCH |
| 08003be4 | adc_data_alignment_config | drivers/gd32e23x_adc.c | ac6/6.18 | 24 | MATCH |
| 08003bfc | adc_dma_mode_enable | drivers/gd32e23x_adc.c | ac6/6.18 | 16 | MATCH |
| 08003c0c | adc_enable | drivers/gd32e23x_adc.c | ac6/6.18 | 20 | MATCH |
| 08003c20 | adc_external_trigger_config | drivers/gd32e23x_adc.c | ac6/6.18 | 64 | MATCH |
| 08003c60 | adc_external_trigger_source_config | drivers/gd32e23x_adc.c | ac6/6.18 | 40 | MATCH |
| 08003c88 | adc_init | drivers/adc_init.c | ac6/6.18 | 64 | MATCH |
| 08003cc8 | adc_interrupt_enable | drivers/gd32e23x_adc.c | ac6/6.18 | 40 | MATCH |
| 08003cf0 | adc_interrupt_flag_clear | drivers/gd32e23x_adc.c | ac6/6.18 | 16 | MATCH |
| 08003d00 | adc_oversample_mode_config | drivers/gd32e23x_adc.c | ac6/6.18 | 44 | MATCH |
| 08003d2c | adc_oversample_mode_enable | drivers/gd32e23x_adc.c | ac6/6.18 | 16 | MATCH |
| 08003d3c | adc_regular_channel_config | drivers/gd32e23x_adc.c | ac6/6.18 | 140 | MATCH |
| 08003dc8 | adc_software_trigger_enable | drivers/gd32e23x_adc.c | ac6/6.18 | 36 | MATCH |
| 08003dec | adc_special_function_config | drivers/gd32e23x_adc.c | ac6/6.18 | 92 | MATCH |
| 08003e48 | data_acquire | i2c_kth/data.c | ac6/6.18 | 36 | MATCH |
| 08003e6c | data_filter_adc0 | i2c_kth/data.c | ac6/6.18 | 112 | MATCH |
| 08003edc | data_filter_adc1 | i2c_kth/data.c | ac6/6.18 | 112 | MATCH |
| 08003f4c | data_reset_all | i2c_kth/kth577x.c | ac6/6.18 | 128 | MATCH |
| 08003fcc | data_set_mode | i2c_kth/data.c | ac6/6.18 | 48 | MATCH |
| 08003ffc | delay_ms | i2c_kth/delay.c | ac6/6.18 | 48 | MATCH |
| 0800402c | delay_us | i2c_kth/delay.c | ac6/6.18 | 52 | MATCH |
| 08004060 | dma_channel_disable | drivers/gd32e23x_dma.c | ac6/6.18 | 16 | MATCH |
| 08004070 | dma_channel_enable | drivers/gd32e23x_dma.c | ac6/6.18 | 16 | MATCH |
| 08004080 | dma_circulation_disable | drivers/gd32e23x_dma.c | ac6/6.18 | 16 | MATCH |
| 08004090 | dma_circulation_enable | drivers/gd32e23x_dma.c | ac6/6.18 | 16 | MATCH |
| 080040a0 | dma_config | drivers/dma_config.c | ac6/6.18 | 100 | MATCH |
| 08004104 | dma_deinit | drivers/gd32e23x_dma.c | ac6/6.18 | 48 | MATCH |
| 08004134 | dma_init | drivers/gd32e23x_dma.c | ac6/6.18 | 112 | MATCH |
| 080041a4 | dma_memory_to_memory_disable | drivers/gd32e23x_dma.c | ac6/6.18 | 24 | MATCH |
| 080041bc | dma_struct_para_init | drivers/gd32e23x_dma.c | ac6/6.18 | 10 | MATCH |
| 080041c8 | drv_system_reset | main/drv_system_reset.c | ac6/6.18 | 72 | MATCH |
| 08004210 | drv_system_upgrade | main/drv_system_upgrade.c | ac6/6.18 | 20 | MATCH |
| 08004224 | flash_erase | flash_erase.c | ac6/6.18 | 36 | MATCH |
| 08004248 | fmc_flag_clear | drivers/gd32e23x_fmc.c | ac6/6.18 | 8 | MATCH |
| 08004250 | fmc_lock | drivers/gd32e23x_fmc.c | ac6/6.18 | 16 | MATCH |
| 08004260 | fmc_page_erase | drivers/gd32e23x_fmc.c | ac6/6.18 | 108 | MATCH |
| 080042cc | fmc_unlock | drivers/gd32e23x_fmc.c | ac6/6.18 | 32 | MATCH |
| 080042ec | fputc | drivers/fputc.c | ac6/6.18 | 40 | MATCH |
| 08004314 | get_adc_value | main/joystick_value.c | ac6/6.18 | 140 | MATCH |
| 080043a0 | get_app_version | main/joystick_value.c | ac6/6.18 | 12 | MATCH |
| 080043ac | get_left_stick | main/joystick_value.c | ac6/6.18 | 168 | MATCH |
| 08004454 | get_right_stick | main/joystick_value.c | ac6/6.18 | 176 | MATCH |
| 08004504 | gpio_af_set | drivers/gd32e23x_gpio.c | ac6/6.18 | 86 | MATCH |
| 0800455a | gpio_bit_reset | drivers/gd32e23x_gpio.c | ac6/6.18 | 4 | MATCH |
| 0800455e | gpio_bit_set | drivers/gd32e23x_gpio.c | ac6/6.18 | 4 | MATCH |
| 08004562 | gpio_input_bit_get | drivers/gd32e23x_gpio.c | ac6/6.18 | 10 | MATCH |
| 0800456c | gpio_mode_set | drivers/gd32e23x_gpio.c | ac6/6.18 | 62 | MATCH |
| 080045aa | gpio_output_options_set | drivers/gd32e23x_gpio.c | ac6/6.18 | 56 | MATCH |
| 080045e2 | iic00_scl_high | i2c_kth/iic_pins.c | ac6/6.18 | 14 | MATCH |
| 080045f0 | iic00_scl_low | i2c_kth/iic_pins.c | ac6/6.18 | 14 | MATCH |
| 080045fe | iic00_sda_high | i2c_kth/iic_pins.c | ac6/6.18 | 14 | MATCH |
| 0800460c | iic00_sda_in | i2c_kth/iic_pins.c | ac6/6.18 | 18 | MATCH |
| 0800461e | iic00_sda_low | i2c_kth/iic_pins.c | ac6/6.18 | 14 | MATCH |
| 0800462c | iic00_sda_out | i2c_kth/iic_pins.c | ac6/6.18 | 18 | MATCH |
| 0800463e | iic00_sda_read | i2c_kth/iic_pins.c | ac6/6.18 | 14 | MATCH |
| 0800464c | iic01_scl_high | i2c_kth/iic_pins.c | ac6/6.18 | 14 | MATCH |
| 0800465a | iic01_scl_low | i2c_kth/iic_pins.c | ac6/6.18 | 14 | MATCH |
| 08004668 | iic01_sda_high | i2c_kth/iic_pins.c | ac6/6.18 | 14 | MATCH |
| 08004676 | iic01_sda_in | i2c_kth/iic_pins.c | ac6/6.18 | 18 | MATCH |
| 08004688 | iic01_sda_low | i2c_kth/iic_pins.c | ac6/6.18 | 14 | MATCH |
| 08004696 | iic01_sda_out | i2c_kth/iic_pins.c | ac6/6.18 | 18 | MATCH |
| 080046a8 | iic01_sda_read | i2c_kth/iic_pins.c | ac6/6.18 | 14 | MATCH |
| 080046b8 | iic_ack | i2c_kth/iic.c | ac6/6.18 | 44 | MATCH |
| 080046e4 | iic_ack_dual | i2c_kth/iic.c | ac6/6.18 | 60 | MATCH |
| 08004720 | iic_bus_select | i2c_kth/iic.c | ac6/6.18 | 20 | MATCH |
| 08004734 | iic_nack | i2c_kth/iic.c | ac6/6.18 | 52 | MATCH |
| 08004768 | iic_nack_dual | i2c_kth/iic.c | ac6/6.18 | 76 | MATCH |
| 080047b4 | iic_read_byte | i2c_kth/iic.c | ac6/6.18 | 72 | MATCH |
| 080047fc | iic_read_byte_dual | i2c_kth/iic.c | ac6/6.18 | 128 | MATCH |
| 0800487c | iic_send_byte | i2c_kth/iic.c | ac6/6.18 | 88 | MATCH |
| 080048d4 | iic_send_byte_dual | i2c_kth/iic.c | ac6/6.18 | 128 | MATCH |
| 08004954 | iic_start | i2c_kth/iic.c | ac6/6.18 | 84 | MATCH |
| 080049a8 | iic_start_dual | i2c_kth/iic.c | ac6/6.18 | 100 | MATCH |
| 08004a18 | iic_stop | i2c_kth/iic.c | ac6/6.18 | 84 | MATCH |
| 08004a70 | iic_stop_dual | i2c_kth/iic.c | ac6/6.18 | 100 | MATCH |
| 08004ae0 | iic_wait_ack | i2c_kth/iic.c | ac6/6.18 | 72 | MATCH |
| 08004b2c | iic_wait_ack_dual | i2c_kth/iic.c | ac6/6.18 | 124 | MATCH |
| 08004ba8 | joystick_calibration | main/joystick_calibration.c | ac6/6.18 | 52 | MATCH |
| 08004bdc | joystick_init | main/joystick_init.c | ac6/6.18 | 544 | MATCH |
| 08004e0c | joystick_process | main/joystick_process.c | ac6/6.18 | 336 | MATCH |
| 08004f68 | kth_iic_gpio_init | main/kth_iic_gpio_init.c | ac6/6.18 | 112 | MATCH |
| 08004fd8 | main | main/main.c | ac6/6.18 | 324 | MATCH |
| 0800511c | nvic_irq_enable | main/misc.c | ac6/6.18 | 88 | MATCH |
| 08005174 | nvic_system_reset | main/misc.c | ac6/6.18 | 28 | MATCH |
| 08005190 | nvic_vector_table_set | main/misc.c | ac6/6.18 | 24 | MATCH |
| 080051a8 | processCMD | protocol/protocol.c | ac6/6.18 | 140 | MATCH |
| 08005234 | processCalibrationData | i2c_kth/kth577x.c | ac6/6.18 | 304 | MATCH |
| 08005364 | processData | protocol/protocol.c | ac6/6.18 | 448 | MATCH |
| 08005524 | processTestData | protocol/protocol.c | ac6/6.18 | 180 | MATCH |
| 080055d8 | processWaitingData | protocol/protocol.c | ac6/6.18 | 244 | MATCH |
| 080056cc | processWriteCalibration | main/process_write_calibration.c | ac6/6.18 | 976 | MATCH |
| 08005a9c | rcu_adc_clock_config | drivers/gd32e23x_rcu.c | ac6/6.18 | 188 | MATCH |
| 08005b58 | rcu_clock_freq_get | drivers/gd32e23x_rcu.c | ac6/6.18 | 280 | MATCH |
| 08005c70 | rcu_config | drivers/rcu_config.c | ac6/6.18 | 36 | MATCH |
| 08005c94 | rcu_periph_clock_enable | drivers/gd32e23x_rcu.c | ac6/6.18 | 20 | MATCH |
| 08005ca8 | rcu_periph_reset_disable | drivers/gd32e23x_rcu.c | ac6/6.18 | 20 | MATCH |
| 08005cbc | rcu_periph_reset_enable | drivers/gd32e23x_rcu.c | ac6/6.18 | 24 | MATCH |
| 08005cd4 | read_key | main/read_key.c | ac6/6.18 | 428 | MATCH |
| 08005e80 | restore_sensor_data | i2c_kth/restore.c | ac6/6.18 | 224 | MATCH |
| 08005f60 | sendCmdBuf | protocol/protocol.c | ac6/6.18 | 88 | MATCH |
| 08005fb8 | sendCmdData0 | protocol/protocol.c | ac6/6.18 | 28 | MATCH |
| 08005fd4 | sendCmdData0Buf | protocol/protocol.c | ac6/6.18 | 100 | MATCH |
| 08006038 | sendUartTest | protocol/protocol.c | ac6/6.18 | 172 | MATCH |
| 080060e4 | set_parameter | protocol/protocol.c | ac6/6.18 | 216 | MATCH |
| 080061bc | systick_init | protocol/systick.c | ac6/6.18 | 76 | MATCH |
| 08006208 | timer_config | drivers/timer_config.c | ac6/6.18 | 88 | MATCH |
| 08006260 | timer_deinit | drivers/gd32e23x_timer.c | ac6/6.18 | 112 | MATCH |
| 080062d0 | timer_enable | drivers/gd32e23x_timer.c | ac6/6.18 | 10 | MATCH |
| 080062da | timer_flag_clear | drivers/gd32e23x_timer.c | ac6/6.18 | 8 | MATCH |
| 080062e4 | timer_init | drivers/gd32e23x_timer.c | ac6/6.18 | 172 | MATCH |
| 08006390 | timer_interrupt_enable | drivers/gd32e23x_timer.c | ac6/6.18 | 8 | MATCH |
| 08006398 | timer_interrupt_flag_get | drivers/gd32e23x_timer.c | ac6/6.18 | 20 | MATCH |
| 080063ac | timer_struct_para_init | drivers/gd32e23x_timer.c | ac6/6.18 | 20 | MATCH |
| 080063c0 | transform_stick_data | drivers/transform_stick_data.c | ac6/6.18 | 228 | MATCH |
| 080064a4 | uart0_config | drivers/uart0.c | ac6/6.18 | 84 | MATCH |
| 080064f8 | uart0_gpio_config | drivers/uart0.c | ac6/6.18 | 120 | MATCH |
| 08006570 | uart1_config | drivers/uart1.c | ac6/6.18 | 144 | MATCH |
| 08006600 | uart1_send_byte | drivers/uart1.c | ac6/6.18 | 36 | MATCH |
| 08006624 | usart_baudrate_set | drivers/gd32e23x_usart.c | ac6/6.18 | 84 | MATCH |
| 08006678 | usart_data_receive | drivers/gd32e23x_usart.c | ac6/6.18 | 8 | MATCH |
| 08006680 | usart_data_transmit | drivers/gd32e23x_usart.c | ac6/6.18 | 12 | MATCH |
| 0800668c | usart_deinit | drivers/gd32e23x_usart.c | ac6/6.18 | 52 | MATCH |
| 080066c0 | usart_dma_transmit_config | drivers/gd32e23x_usart.c | ac6/6.18 | 16 | MATCH |
| 080066d0 | usart_enable | drivers/gd32e23x_usart.c | ac6/6.18 | 10 | MATCH |
| 080066da | usart_flag_clear | drivers/gd32e23x_usart.c | ac6/6.18 | 16 | MATCH |
| 080066ea | usart_flag_get | drivers/gd32e23x_usart.c | ac6/6.18 | 16 | MATCH |
| 080066fa | usart_interrupt_enable | drivers/gd32e23x_usart.c | ac6/6.18 | 18 | MATCH |
| 0800670c | usart_interrupt_flag_clear | drivers/gd32e23x_usart.c | ac6/6.18 | 40 | MATCH |
| 08006734 | usart_overrun_disable | drivers/gd32e23x_usart.c | ac6/6.18 | 18 | MATCH |
| 08006746 | usart_parity_config | drivers/gd32e23x_usart.c | ac6/6.18 | 26 | MATCH |
| 08006760 | usart_receive_config | drivers/gd32e23x_usart.c | ac6/6.18 | 16 | MATCH |
| 08006770 | usart_stop_bit_set | drivers/gd32e23x_usart.c | ac6/6.18 | 26 | MATCH |
| 0800678a | usart_transmit_config | drivers/gd32e23x_usart.c | ac6/6.18 | 16 | MATCH |
| 0800679a | usart_word_length_set | drivers/gd32e23x_usart.c | ac6/6.18 | 24 | MATCH |
| 080067b4 | waiting_queue_process | drivers/uart1_frame.c | ac6/6.18 | 40 | MATCH |
| 080067dc | write_frame | drivers/uart1_frame.c | ac6/6.18 | 100 | MATCH |
