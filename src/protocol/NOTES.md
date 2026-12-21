protocol group notes (2026-12-19)

Build ac6/6.24, -mcpu=cortex-m0 -Os. Files: protocol_rx.c (receive side), protocol_tx.c (send side and sub-command handlers called from the rx side), usart_it.c, systick.c, shared types in protocol.h.

File grouping evidence
- set_parameter gets a literal 0 in r1 from processData although it never reads r1. In the same file clang drops a dead argument (poison), so set_parameter and processData are in different files.
- processWaitingData inlines sendCmdData0 (cases 0x01 and 0x05) and a two-byte variant (case 0x06), so they share a file. __LINE__ values put the send side in one file: processWaitingData 35/48, sendCmdData0Buf 168, sendCmdBuf 189, sendUartTest 210, set_parameter 288/293, processTestData 302/309. Receive side: processData 391, processCMD 402/413, McuProtocolMain 484/490/511/519.
- McuProtocolMain inlines processCMD once (frame with length 0, at line 402) and calls it out of line for normal frames, so both are in protocol_rx.c.
- The TX frame at 0x20000884 behaves as a volatile struct (store order follows the source exactly; constant stores are not merged across fields). Two microlib aliases are used: __aeabi_memcpy4 = __aeabi_memcpy (0x080028fc), __aeabi_memclr4 = __aeabi_memclr (0x0800292e).

Checker note (tools/matchcheck.py now handles partial pool merges; pmcheck.py removed)

Functions (address, name, what it does, status)
- 08003530 McuProtocolMain(byte): USART2 receive state machine, states 0-3 match A5 D3 5A 3D, 4 seq, 5 cmd, 6 len low, 7 len high, 8 payload then xor. DIFF: our layout and the length-0 path (firmware inlines processCMD(data, 0) there; our inliner rejects it, cost 55 against the cold call-site threshold 45). 608 vs 644 bytes.
- 08003a1c USART0_IRQHandler: debug console echo, RXNE stores byte & 0x7f to 0x20000880, TXE sends it back and waits. MATCH with pmcheck (partial pool merge), DIFF in tools/matchcheck.py only for that reason.
- 08003a6c USART1_IRQHandler: on RXNE passes the byte to McuProtocolMain. MATCH.
- 080051a8 processCMD(data, len): len 0 logs only; cmd 0x01 goes to processData; other cmd logs. DIFF (168 vs 140 bytes): its two strings stay in its own pool because McuProtocolMain does not inline it; fixes with McuProtocolMain.
- 08005234 processCalibrationData(cmd, data, len) (name by order): 0xA0/0xA1 clear the four flags 0x20000772/773/87e/87f; 0xA2/0xA5 with len 4 store a 32-bit centre (little endian) into 0x20000734 (left, cmd < 0xA4) or 0x20000840 (right) and set flag bit 0; 0xA3/0xA6 with len 58 copy 58 points to +4 and set flag bit 1; hex dump of the data in every data case. DIFF: block order of the two tails and the unaligned 32-bit load expansion.
- 08005364 processData(data, len): sub-command dispatcher, table below. DIFF: block placement only (case bodies identical).
- 08005524 processTestData(): copies the received payload into the test frame at 0x20000090+0x118 (+8), stores the receive status, logs a checksum error, queues 0x08. MATCH with pmcheck.
- 080055d8 processWaitingData(cmd): answers queued commands, table below. DIFF: only the position of the case 0x08 block (bl sendUartTest).
- 08005f60 sendCmdBuf(cmd, buf, len): frame with payload buf, len < 56, then write_frame. MATCH.
- 08005fb8 sendCmdData0(cmd, data0) (name by order): frame with one payload byte. MATCH.
- 08005fd4 sendCmdData0Buf(cmd, data0, buf, len): frame with payload data0 then buf, len < 57. DIFF: one instruction, the firmware computes (len+1)>>8 for the length high byte, our compiler folds it to 0.
- 08006038 sendUartTest(): sends the test frame (cmd 0x01, payload = the received test data) with its own copy of the seq/xor/byte-send loop. DIFF (168 vs 172): loop bounds (the firmware keeps a 16-bit wrap check our build removes).
- 080060e4 set_parameter(data, unused): sub-command 0x05. MATCH.
- 080061bc systick_init (name by order): CMSIS SysTick_Config(SystemCoreClock / 10000), priority 3, then priority 0. 10 kHz SysTick. MATCH.

Frame format (both directions): A5 D3 5A 3D, seq, cmd, len low, len high, payload[len], xor of seq..last payload byte. USART2 115200 8N1 (main passes 0xE1 << 9 = 115200 to the baud setter). Receive limit 279 payload bytes; length 0 frames are processed with the length-high byte taken as the checksum. MCU to Android frames go out through write_frame: seq = 1..255 (counter 0x20000774), xor, then blocking byte writes (wait TXE per byte). If 0x20000061 == 1 write_frame sends nothing.

Sub-commands (Android to MCU, frame cmd 0x01, data[0] = sub-command)
- 0x01: queue 0x01; reply frame cmd 0x01 payload [01] (ack).
- 0x02: queue 0x02; reply cmd 0x01 payload [02] + version string from 0x20000778 ("V%02d.10.001.01 2025-12-12 18:13:16" built by main).
- 0x03, 0x04: unknown (logged).
- 0x05: if len is not 2..9 (the firmware test is (u16)(len - 2) >= 8), set_parameter(&data[1], 0). set_parameter needs data[1] == 1, then debounce = BE32(data[2..5]) -> 0x200006f8, frame_rate = BE32(data[6..9]) -> 0x20000700, sets 0x200008d6 = 1, logs both, queues 0x05; reply payload [05].
- 0x06: queue 0x06; reply payload [06 16].
- 0x07: len >= 2: 0x20000060 = data[1].
- 0x08: processTestData; reply = sendUartTest (echo of the test data, status byte at test[1]).
- 0x09: len >= 2: 0x20000061 = data[1] (1 mutes every MCU frame).
- 0xA0: data[1] != 0: 0x200002d4 |= 1 (left stick calibration start); else clear bits 0 and 7, processCalibrationData(0xA0) (clears flags), "end calabration left".
- 0xA1: same for the right stick with bit 7, no flag clear.
- 0xA2/0xA3/0xA5/0xA6: only while 0x200002d4 & 0x81: processCalibrationData(cmd, &data[1], len - 1).
- 0xE9: queue 0xE9; processWaitingData logs "app upgrade request" and calls drv_system_upgrade (0x08004210, bootloader entry per the Nova analysis, not checked here).
- other: logged with line 391.
Queue at 0x200008c4: read index, write index, 16 command bytes; consumer waiting_queue_process in the main loop.

Reports and cadence (from main 0x08004f68 and 0x08004e0c, outside this group, read only)
- Report = sendCmdBuf(0x02, 0x20000718, 26) when a calibration flag in 0x200002d4 is set, else sendCmdBuf(0x02, 0x20000718, 14). Frame sizes 35 and 23 bytes.
- 0x08004e0c sends nothing while 0x200008d6 == 0 (no sub-command 0x05 yet) or 0x20000060 == 2. With debounce (0x200006f8) == 0 it sends the report buffer without reading ADC channels 6 and 8 into report[2..5] and without the extra update call; with debounce != 0 it reads them first.
- After each report: if frame_rate >= 1, delay_ms(frame_rate) busy-waits frame_rate ticks of the 1 ms counter 0x200007ac (SysTick increments it every 10th 100 us tick; the wait assumes a wrap at 60000). So frame_rate is a delay in ms after every report, not a rate.
- Main loop: if frame_rate >= 0, report every pass; then the waiting queue; if timer event bit 4 (0x08003934(4), set by TIMER2_IRQHandler) and frame_rate == -1, report. frame_rate = -1 therefore switches to timer-paced reports; the TIM3 period was not checked here.
- Event bit 0x40: sendCmdData0(1, 7) while 0x20000060 == 2 and sendCmdData0(1, 1) while 0x200008d6 == 0 (keepalive until configured).
- Limit (inference from the numbers above): at 115200 8N1 one byte takes 86.8 us, so a 35-byte report blocks about 3.04 ms (about 329 reports/s) and a 23-byte report about 2.0 ms (about 500/s), before stick reads and the rest of the loop. Raising the report rate needs a faster USART2 baud on both sides or a shorter report; frame_rate 0 already removes the only deliberate delay.

Round 2 (ac6/6.21)
- sendCmdData0Buf MATCH: the length check is written as length + 9 > 65 (the frame must fit 65 bytes). With length > 56 clang knows the range and folds (length + 1) >> 8 to 0.
- processWaitingData MATCH: case order 0x01, 0x02, 0x05, 0x08, 0xE9, 0x06, default (the pool order follows the block order of the switch).
- processTestData MATCH: struct mcu_rx.test is now unsigned int test[0x46] and byte accesses go through TEST_FRAME ((unsigned char *)&comm_rx + 0x118). LLVM 17 (6.21) rewrites constant byte offsets into struct paths. With a char array the offsets share the base test node in the DAG and the flat offsets of the firmware (0x119, 0x11d..0x11f) are lost. With a word array the offsets inside a word stay flat and test[4] (a word boundary) stays base + 4, as in the firmware.
- sendUartTest best DIFF from +0x64. Everything up to the checksum loop matches (total computed before the length check keeps the uxth, statement order [7], header, seq, [4], [6], [5]). Left: the checksum loop body has subs before adds plus cmp, the firmware has adds then subs without cmp. Only a u16 loop index keeps the uxth of total, and every u16 form tried gives that loop order.
- McuProtocolMain, processCalibrationData, processData: not retried in round 2 (time), DIFFs as above.

Round 3 (ac6/6.21)
- File grouping: processCalibrationData moved to protocol_calibration.c. McuProtocolMain keeps "%02x " and "\r\n\t" inline in its pool (ARM constant promotion needs every user of the string in one function), so no other function in protocol_rx.c may use them; processCalibrationData uses both, so it lives in another file.
- McuProtocolMain MATCH (with the file move): checksum as unsigned short sum = seq ^ cmd ^ (u8)length ^ (u8)(length >> 8), compared as (unsigned char)sum == byte; the length-0 check is (seq ^ cmd) == byte. processCMD MATCH as a result.
- processData MATCH: case 0xE9 first in the switch. The shared pushWaitingCmd tail block takes the position of the first push case in IR order, which sets the pool order (send_queue after mcu_work_mode).
- processCalibrationData: case 0xA0/0xA1 last in the switch fixes the pool order (left_cal_written/87f before left_cal/840). Remaining DIFF: the 32-bit centre load from unaligned data. The firmware builds (b0 + (b1 << 8)) + ((b2 + (b3 << 8)) << 16), our 6.21 distributes the << 16 over the high half (b2 << 16, b3 << 24). Tried memcpy, packed u32, packed u16 halves, byte sums with | and +, u16 locals, two u16 stores (not merged): the middle end or the DAG always produces the distributed form. Looks like a compiler-version difference (DAG shift/logic combine).

Round 4 (ac6/6.21, rodata order and types)
- protocol_rx.c and protocol_tx.c are now one file, protocol.c (send side first, then the receive side, which is also the order of the __LINE__ values 35 to 519). Reason is the string pool. armlink sorts the strings of each objects .rodata.str1.1 section by their reversed text and keeps the sections in input order. The images protocol strings (processCMD, processWaitingData, processTestData, "CMD=%d", "data too long", McuProtocolMain, set_parameter) form one sorted run, so they come from one object.
- In one file clang replaces the unused second argument of set_parameter by poison at the call (DeadArgumentElimination), and processData lost its movs r1, #0. set_parameter is now declared variadic (set_parameter(unsigned char *data, ...)), which keeps the argument and changes nothing in set_parameter. Whether the vendor wrote it so is unknown.
- processCalibrationData moved to i2c_kth/kth577x.c (its strings "\r\n\t", "recive length" and the shared "%02x " are in the sorted run of the KTH577X strings). Its ledger line is now in src/i2c_kth/ledger.tsv.
- Shared RAM declarations moved to src/include/odin3_mcu.h (data_cal_active, debounce, frame_rate, send_report_enable, mcu_work_mode, uart_frame_mute, send_queue and struct waiting_queue, mcu_frame_seq, mcu_fw_version, SystemCoreClock). protocol.h keeps cmd_parse_state, comm_rx and send_frame. The unused struct u32_unaligned was removed.

Round 6 (2026-12-19, ac6/6.18)
- sendUartTest MATCH. Plain checksum loop sum = 0; for (j = 4; j < total; j++) sum ^= test[j]; (the compiler peels j = 4 and uses the known seq, which is the uxtb of the image), total = length + 8 assigned after the length check (then the compiler knows the loop runs and drops the guard), and the header in frame order: header, seq and test[4], test[5] = 1, test[6], test[7]. With sum starting at seq and j at 5, 6.18 forwards the stored test[5] = 1 into the first xor (DIFF).
