| addr | room | accesses (offset:width) | declared size/align | writers | readers | home of definition |
|---|---|---|---|---|---|---|
| 20000000 | 4 |  |  |  |  | microlib |
| 20000004 | 4 | +0:1 | 1/1 |  | KTH577XReadDataIIC_DUAL KTH577XReadMeasureDataIIC_SINGLE KTH577XReadRaweDataIIC KTH577XReadRegIIC_SINGAL KTH577XSendCommandIIC KTH577XWriteRegIIC_SIGNAL KTH577XWriteToEEPROM | ? |
| 20000008 | 4 | +0:4 | 4/4 |  | systick_init | ? |
| 2000000c | 40 | +10:4 +14:4 +18:4 +1c:4 +20:4 +24:4 +8:4 +c:4 | 40/4 |  | iic_ack_dual iic_nack_dual iic_read_byte_dual iic_send_byte_dual iic_start_dual iic_stop_dual iic_wait_ack_dual | ? |
| 20000034 | 40 | +10:4 +14:4 +18:4 +1c:4 +20:4 +24:4 +8:4 +c:4 | 40/4 |  | iic_ack_dual iic_nack_dual iic_read_byte_dual iic_send_byte_dual iic_start_dual iic_stop_dual iic_wait_ack_dual | ? |
| 2000005c | 4 | +0:4 | 4/4 | iic_bus_select iic_wait_ack_dual | iic_ack iic_ack_dual iic_nack iic_nack_dual iic_read_byte iic_read_byte_dual iic_send_byte iic_send_byte_dual iic_start iic_start_dual iic_stop iic_stop_dual iic_wait_ack | i2c_kth/iic.c |
| 20000060 | 1 | +0:1 | 1/1 |  | joystick_process main | ? |
| 20000061 | 7 | +0:1 | 1/1 | processData | write_frame | protocol/protocol_rx.c |
| 20000068 | 4 | +0:4 | 4/4 | ADC1_COMP_IRQHandler |  | main/adc_irq.c |
| 2000006c | 4 | +0:4 | 4/4 | ADC1_COMP_IRQHandler |  | main/adc_irq.c |
| 20000070 | 5 | +0:1 +1:1 +2:1 +3:1 | 5/1 []/1 | KTH577XReadMeasureDataIIC_SINGLE KTH577XReadRaweDataIIC | get_left_stick transform_stick_data | i2c_kth/kth577x.c |
| 20000075 | 5 | +0:1 +1:1 +2:1 +3:1 | 5/1 []/1 |  | get_right_stick transform_stick_data | ? |
| 2000007a | 7 | +0:1 +1:1 +2:1 +3:1 +4:1 +5:1 | 7/1 |  | transform_stick_data | ? |
| 20000081 | 7 | +0:1 +1:1 +2:1 +3:1 +4:1 +5:1 | 7/1 |  | transform_stick_data | ? |
| 20000088 | 2 | +0:1 | 1/1 |  | McuProtocolMain | ? |
| 2000008a | 2 | +0:2 | 2/2 | Timer_GetFlag |  | main/timer_flag.c |
| 2000008c | 4 | +0:1 | 1/1 | Timer_GetFlag |  | main/timer_flag.c |
| 20000090 | 568 | +0:1 +0:2 +1:1 +1:2 | 568/4 | McuProtocolMain | processCMD processTestData sendUartTest | protocol/protocol_rx.c |
| 200002c8 | 4 | +0:4 | 4/4 | ADC1_COMP_IRQHandler | get_adc_value | main/adc_irq.c |
| 200002cc | 4 | +0:4 | 4/4 | ADC1_COMP_IRQHandler | get_adc_value | main/adc_irq.c |
| 200002d0 | 4 | +0:2 +2:2 | 4/2 []/2 |  | ADC1_COMP_IRQHandler | ? |
| 200002d4 | 1 | +0:1 | 1/1 | processData processWriteCalibration | joystick_process | protocol/protocol_rx.c |
| 200002d5 | 3 | +0:1 | 1/1 | joystick_process processWriteCalibration |  | main/joystick_process.c |
| 200002d8 | 4 | +0:4 | 4/4 | data_filter_adc0 |  | i2c_kth/data.c |
| 200002dc | 4 | +0:4 | 4/4 | data_filter_adc0 |  | i2c_kth/data.c |
| 200002e0 | 4 | +0:4 | 4/4 | data_filter_adc0 |  | i2c_kth/data.c |
| 200002e4 | 512 | +0:4 | 512/4 | data_filter_adc0 |  | i2c_kth/data.c |
| 200004e4 | 4 | +0:4 | 4/4 | data_filter_adc0 |  | i2c_kth/data.c |
| 200004e8 | 4 | +0:4 | 4/4 | data_filter_adc1 |  | i2c_kth/data.c |
| 200004ec | 4 | +0:4 | 4/4 | data_filter_adc1 |  | i2c_kth/data.c |
| 200004f0 | 4 | +0:4 | 4/4 | data_filter_adc1 |  | i2c_kth/data.c |
| 200004f4 | 512 | +0:4 | 512/4 | data_filter_adc1 |  | i2c_kth/data.c |
| 200006f4 | 4 | +0:4 | 4/4 | data_filter_adc1 |  | i2c_kth/data.c |
| 200006f8 | 4 | +0:4 | 4/4 | set_parameter | get_adc_value get_left_stick get_right_stick joystick_process main | protocol/protocol_tx.c |
| 200006fc | 4 | +0:4 | 4/4 | delay_us |  | i2c_kth/delay.c |
| 20000700 | 4 | +0:4 | 4/4 | set_parameter | joystick_process main | protocol/protocol_tx.c |
| 20000704 | 4 |  | 4/4 |  |  | ? |
| 20000708 | 4 |  | 4/4 |  |  | ? |
| 2000070c | 2 | +0:2 | 2/2 | get_left_stick |  | main/joystick_value.c |
| 2000070e | 2 | +0:2 | 2/2 | get_left_stick |  | main/joystick_value.c |
| 20000710 | 2 | +0:2 | 2/2 | get_left_stick |  | main/joystick_value.c |
| 20000712 | 2 | +0:2 | 2/2 | get_right_stick |  | main/joystick_value.c |
| 20000714 | 2 | +0:2 | 2/2 | get_right_stick |  | main/joystick_value.c |
| 20000716 | 2 | +0:2 | 2/2 | get_right_stick |  | main/joystick_value.c |
| 20000718 | 28 | +0:1 +0:4 +1:1 +2:2 +4:2 +4:4 +8:4 +c:2 | 16/2 2/1 []/2 | joystick_init joystick_process read_key |  | main/joystick_init.c |
| 20000734 | 62 | +0:1 +0:4 +36:2 +38:2 +3a:2 +3c:2 | 64/4 | processCalibrationData processWriteCalibration |  | protocol/protocol_rx.c |
| 20000772 | 1 | +0:1 | 1/1 | processCalibrationData processWriteCalibration |  | protocol/protocol_rx.c |
| 20000773 | 1 | +0:1 | 1/1 | processCalibrationData processWriteCalibration |  | protocol/protocol_rx.c |
| 20000774 | 4 | +0:4 | 4/4 | sendUartTest write_frame |  | protocol/protocol_tx.c |
| 20000778 | 48 |  | []/1 |  |  | ? |
| 200007a8 | 4 | +0:4 | 4/4 | SysTick_Handler |  | main/systick.c |
| 200007ac | 4 | +0:4 | 4/4 | SysTick_Handler timer_config | ADC1_COMP_IRQHandler delay_ms main | main/systick.c |
| 200007b0 | 1 | +0:1 | 1/1 | SysTick_Handler |  | main/systick.c |
| 200007b1 | 70 | +0:1 +10:1 +11:1 +12:1 +13:1 +14:1 +15:1 +16:1 +8:1 +9:1 +a:1 +b:1 +c:1 +d:1 +e:1 +f:1 | 70/1 | processWriteCalibration | KTH577XReadRegAll | main/process_write_calibration.c |
| 200007f7 | 73 | +0:1 +10:1 +11:1 +12:1 +13:1 +14:1 +15:1 +8:1 +9:1 +a:1 +b:1 +c:1 +d:1 +e:1 +f:1 | 70/1 | processWriteCalibration | KTH577XReadRegAll | main/process_write_calibration.c |
| 20000840 | 62 | +0:1 +0:4 +36:2 +38:2 +3a:2 +3c:2 | 64/4 | processWriteCalibration |  | main/process_write_calibration.c |
| 2000087e | 1 | +0:1 | 1/1 | processCalibrationData processWriteCalibration |  | protocol/protocol_rx.c |
| 2000087f | 1 | +0:1 | 1/1 | processCalibrationData processWriteCalibration |  | protocol/protocol_rx.c |
| 20000880 | 4 | +0:1 | 1/1 | USART1_IRQHandler |  | protocol/usart_it.c |
| 20000884 | 64 | +0:4 +5:1 +6:1 +6:2 +7:1 +8:1 +8:2 | 64/4 | processWaitingData sendCmdBuf sendCmdData0 sendCmdData0Buf |  | protocol/protocol_tx.c |
| 200008c4 | 18 | +0:1 +1:1 | 18/1 | processData processTestData set_parameter waiting_queue_process |  | protocol/protocol_rx.c |
| 200008d6 | 1 | +0:1 | 1/1 | set_parameter | joystick_process main | protocol/protocol_tx.c |
| 200008d7 | 3 | +0:1 +1:1 | 2/1 | processWriteCalibration |  | main/process_write_calibration.c |
| 200008da | 2 | +0:2 | 2/2 | SysTick_Handler Timer_GetFlag |  | main/systick.c |
| 200008dc | 4 | +0:4 | 4/4 | ADC1_COMP_IRQHandler TIM3_IRQHandler |  | main/adc_irq.c |
| 200008e0 | 32 | +2:1 | 32/1 | main |  | main/main.c |
| 20000900 | 32 | +2e:4 | 32/1 |  | main | ? |
