Layout of the app image (linked at 0x08002800, 18440 bytes), with the final names of src/. The first version of this file (2026-12-19 morning) used STM32 names (TIM3, USART2, rcc_*, flash_*) before the chip was known to be a GD32E23x. Those names are gone.

Code order. armlink sorts sections by attributes, then by section name. With Arm Compiler 6 every function is its own section .text.NAME, so the app functions are in ASCII order of their names (uppercase before underscore before lowercase). Every function in src/ is named so that this order gives its image address. RW and ZI data follow the same rule with .data.NAME and .bss.NAME (docs/names.md).

Ranges (start address, what)
- 0x08002800 vector table (startup_gd32e23x.s V1.0.0), initial SP 0x20001120, Reset_Handler 0x080028e0.
- 0x080028cc to 0x08002b9a microlib entry (__main, __scatterload 0x08002b34), memcpy and memset, strlen, float multiply and conversions, division, 64-bit shifts (docs/library.md).
- 0x08002b9c to 0x08003a94 uppercase names. ADC_CMP_IRQHandler, DMA_Config, HardFault_Handler, the KTH577X* sensor functions (0x08002cb2 to 0x0800348c), McuProtocolMain 0x08003530, NMI, PendSV, SVC and SysTick handlers, SystemInit 0x08003810, TIMER2_IRQHandler 0x08003900, Timer_GetFlag 0x08003934, USART0_IRQHandler 0x08003a1c (debug UART), USART1_IRQHandler 0x08003a6c (Android link), USART2_gpio_config 0x08003a94.
- 0x08003b04 to 0x08003dec adc_* (GD library and adc_config, adc_init).
- 0x08003e48 to 0x0800402c data_* and delay_* (stick reads, ADC filters, delays).
- 0x08004060 to 0x080041bc dma_* (GD library and dma_config).
- 0x080041c8 drv_system_reset, 0x08004210 drv_system_upgrade, 0x08004224 flash_erase, 0x08004248 to 0x080042cc fmc_flag_clear, fmc_lock, fmc_page_erase, fmc_unlock (GD library), 0x080042ec fputc.
- 0x08004314 to 0x08004454 get_adc_value, get_app_version, get_left_stick, get_right_stick.
- 0x08004504 to 0x080045aa gpio_* (GD library), 0x080045e2 to 0x080046a8 iic00_* and iic01_* pin functions, 0x080046b8 to 0x08004b2c iic_* bit-banged I2C.
- 0x08004ba8 to 0x08004f68 joystick_calibration, joystick_init, joystick_process, kth_iic_gpio_init, 0x08004fd8 main.
- 0x0800511c to 0x08005190 nvic_* (GD library misc).
- 0x080051a8 to 0x080056cc processCMD, processCalibrationData, processData, processTestData, processWaitingData, processWriteCalibration.
- 0x08005a9c to 0x08005cbc rcu_* (GD library and rcu_config), 0x08005cd4 read_key, 0x08005e80 restore_sensor_data.
- 0x08005f60 to 0x080061bc sendCmdBuf, sendCmdData0, sendCmdData0Buf, sendUartTest, set_parameter, systick_init.
- 0x08006208 to 0x080063ac timer_* (GD library and timer_config), 0x080063c0 transform_stick_data.
- 0x080064a4 to 0x08006600 uart0_* and uart1_*, 0x08006624 to 0x0800679a usart_* (GD library), 0x080067b4 waiting_queue_process, 0x080067dc write_frame.
- 0x08006838 on microlib printf and sprintf, __scatterload_copy and __scatterload_zeroinit, _printf_core, putchar, puts, then read-only data (KTH577XRegDefault 0x08006d58, .rodata.cst8, the version format, the strings), the region table at file offset 0x477c and the RW init data.
