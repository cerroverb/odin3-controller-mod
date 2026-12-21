Byte-by-byte result of the full image against /opt/odin3-mcu-answer-key/mcuapp_firmware.bin (18440 bytes at 0x08002800), Arm Compiler 6.18, 2026-12-19. src/ as it was at the time of the run, with four functions still open.

Build (build/link.sh)
- armclang 6.18 `--target=arm-arm-none-eabi -mcpu=cortex-m0 -Os -fshort-enums -fshort-wchar` for every src/**/*.c (compile.sh, all ledgers name ac6/6.18).
- armasm 6.18 `--cpu=Cortex-M0 --apcs=interwork --pd "__MICROLIB SETA 1"` for src/startup/startup_gd32e23x.s. armclang `-masm=auto -Wa,armasm,--pd,"__MICROLIB SETA 1"` gives the same image. Without `__MICROLIB` the link fails (the startup then needs __user_initial_stackheap). Stack_Size 0x800, Heap_Size irrelevant (armlink removes the unreferenced heap).
- armlink 6.18 `--cpu=Cortex-M0 --library_type=microlib --strict --scatter=odin.sct` (Keil default layout, ER_IROM1 0x08002800, RW_IRAM1 0x20000000), then `fromelf --bin`. The microlib __scatterload of 6.18 is 36 bytes like the image, so no shift is left.

armlink options tested against this link
- Same bytes. The full Keil default set `--summary_stderr --info summarysizes --map --load_addr_map_info --xref --callgraph --symbols --info sizes --info totals --info unused --info veneers`, also `--tailreorder` and `--datacompressor=off` (nothing is compressed by default either).
- Different bytes. `--no_merge_litpools` (18752 bytes, the image needs the default literal pool merging), `--inline` (18424), `--no_remove` (25872). None of these may be given.
- Link order only decides the string pool order (main, protocol, kth577x, iic_pins first), as before.

In place (build/link.sh, compare.py)
- Built 18432 bytes, key 18440. 3189 of 18440 bytes equal in place, first difference 0x08002808 (vector table entry of a handler behind the first moved function).
- With addresses mapped through the symbol table, 17857 of 18440 equal. Vector table 204/204, rodata 548/548, region table 32/32, RW init data 104/104, 164 of 172 functions equal.
- Built minus key address changes only behind open functions. +8 after KTH577XReadRegAll, -20 after rcu_adc_clock_config (-28), -12 after sendUartTest (+8), -8 after write_frame (+4).
- Differing functions. KTH577XReadRegAll (built section 388 bytes, key 380), rcu_adc_clock_config (160, key 188), sendUartTest (180, key 172 with the pool its neighbours share), write_frame (104, key 100). Knock-on only. KTH577XReadRaweDataIIC (4 bytes, an LDR offset into the KTH577XReadRegIIC_SINGAL pool across the moved KTH577XReadRegAll), sendCmdBuf, sendCmdData0, sendCmdData0Buf (1 byte each, LDR offsets into the sendUartTest and set_parameter pools).
- delay_ms and rcu_clock_freq_get are equal in this link.

Layout check (build/hybrid/hybrid.sh)
- Rebuilds with the four size-changing open functions replaced by their key bytes (the C versions are renamed and linked into a second load region outside the image, so their strings and data stay as in the normal link). Command `build/hybrid/hybrid.sh KTH577XReadRegAll:08002fd0:380 rcu_adc_clock_config:08005a9c:188 sendUartTest:08006038:172 write_frame:080067dc:100`.
- Result 18440 bytes, 18439 of 18440 equal in place. The one differing byte is 0x08005fbc in sendCmdData0 (`ldr r3, [pc, #0x60]` built, `ldr r3, [pc, #0x108]` key). In the key it loads the frame header word from the literal pool of sendUartTest (0x080060c8). The key bytes of sendUartTest are opaque to armlink in this check, so it cannot merge into that pool. This byte belongs to sendUartTest.

Conclusion
- Every byte outside the open functions is equal in place once their sizes match: vector table, startup, all other 168 functions incl. microlib (__scatterload, memcpy, memset, printf and the rest), the literal pool merging, string pool, rodata, padding, region table, RW init data, stack size.
- The only differences are inside KTH577XReadRegAll, rcu_adc_clock_config, sendUartTest and write_frame, plus what their sizes move. No armlink, armasm or startup change is needed.
