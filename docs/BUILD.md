Rebuilding the Odin 3 controller MCU application image from src/ and checking that it is the stock firmware byte for byte. State 2026-12-19, checked on an aarch64 Arch Linux ARM machine. src/ is decompiled AYN code and is not in this repository.

The result is build/odin.bin, 18440 bytes, sha256 fbc935ba775f642a2fde16d452793a0c5bc0fdc8b696127735df2ee3824bfc5f, the same file as the stock mcuapp_firmware.bin (version 10.001.01, 2025-12-12) that AYN ships for the Odin 3 and the Odin 3 Portal. The image is linked at 0x08002800, behind the 10 KB bootloader, which is not part of it.

Tools

- Arm Compiler for Embedded 6.18 (build 22), Linux aarch64, from github.com/Qliangw/arm_compiler_bak, kept here as vendor-dl/ac6.18-aarch64.tgz with sha256 d82ea4832571f79e71689a0316d9c7b1c6d9732ba2415b51e2e782725fad0930. The archive holds the Makeself installer install_aarch64.sh, whose payload MD5 09201de5b41be9c16bf231f77c74dc4f matches its own header. Its include and lib folders are byte-identical to the Arm Compiler 6.18 of Arm's Keil MDK 5.37 installer (MDK537.EXE from armkeil.blob.core.windows.net/eval) except for line endings, so the microlib and the headers are Arm's own.
- The tools used are armclang, armasm, armlink and fromelf from that release. They report "Keil MDK Community (non-commercial free of charge)" as their license. The release is installed root-owned under /opt/odin3-mcu-matchcheck/toolchain/ac6/6.18 (bin, include, lib, sw). On the Odin 3 Ultra the same layout is under /var/opt.
- GigaDevice GD32E23x firmware library V1.0.0 (2019-02-19, BSD-3-Clause) and the GD32E23x startup file V1.0.0, from github.com/KemGong/GD32_TIMER2_PWM_DMA (commit b22398c, folders Firmware/GD32E23x_standard_peripheral and Firmware/CMSIS/GD/GD32E23x/Source/ARM). The library sources in src/drivers are verbatim copies. src/drivers/gd32e23x.h is a reduced copy of the library header without the CMSIS includes, and the startup file differs only in Stack_Size 0x800 (src/startup/NOTES.md).
- Python 3 for build/compare.py, and python-capstone for tools/functions.py, which lists the function starts that compare.py reports against. The cmp and sha256sum checks below need neither.
- The answer key, /opt/odin3-mcu-answer-key/mcuapp_firmware.bin, root-owned and read-only. It is only compared against, never used as build input.

Compiler and linker settings (what the original Keil MDK project used, as far as the bytes show)

- armclang --target=arm-arm-none-eabi -mcpu=cortex-m0 -Os -fshort-enums -fshort-wchar -g for every src/**/*.c. -fshort-enums and -fshort-wchar are the Keil defaults "Short enums/wchar", and -g is the Keil default debug information. rcu_adc_clock_config matches only with -g.
- armasm --cpu=Cortex-M0 --apcs=interwork --pd "__MICROLIB SETA 1" for src/startup/startup_gd32e23x.s.
- armlink --cpu=Cortex-M0 --library_type=microlib --strict --scatter=build/odin.sct, with the default literal pool merging (--no_merge_litpools gives a different image), then fromelf --bin. odin.sct is the Keil default layout for IROM1 0x08002800 size 0xD800 and IRAM1 0x20000000 size 0x2000.
- The object order on the armlink command line decides only the order of the string pool. main.o, protocol.o, kth577x.o and iic_pins.o first, then all others. build/link.sh does this.

Steps

1. Run the full build. It compiles src/ into build/obj (build/compile.sh), assembles the startup file, links, writes build/odin.bin and build/odin.map, and prints a comparison by region.

```
cd build && ./link.sh
```

2. The second line of the output must read "in place: 18440/18440 bytes equal, first difference none". Then check the file itself.

```
cd build && cmp odin.bin /opt/odin3-mcu-answer-key/mcuapp_firmware.bin && sha256sum odin.bin
```

3. Optional, per function. Every function of src/ is listed in a ledger (src/ledger.tsv and src/*/ledger.tsv, 164 functions) with its image address, size, source file, build and flags. The checker compiles each source alone and compares each function with the key.

```
cat src/symbols.txt src/*/symbols.txt > /tmp/odin3-symbols.txt && for l in src/ledger.tsv src/*/ledger.tsv; do python3 -I tools/matchcheck.py --ledger=$l --symbols=/tmp/odin3-symbols.txt | tail -1; done
```

Result on 2026-12-19. link.sh 18440/18440 bytes equal in place, cmp silent, sha256 fbc935ba775f642a2fde16d452793a0c5bc0fdc8b696127735df2ee3824bfc5f, ledgers 1 of 1 (src), 68 of 68 (drivers), 56 of 56 (i2c_kth), 26 of 26 (main), 13 of 13 (protocol), 164 of 164 in total. The "total with addresses mapped" line of compare.py reads 18428/18440. That line adds up only the listed regions (204 + 17540 + 548 + 32 + 104 = 18428), so the 12 bytes outside them are not counted. It does not mean the image differs. cmp is the authority.

Checker. tools/matchcheck.py compares jump table words and .rodata.cst8 constants too. It reads the toolchain and the key under /var/opt (the Odin 3 layout), OPT and CODE at its top give the paths for a machine with /opt.

Modified images

mod/build.sh builds the recoverable modified images from mod/src with the same tools and settings, and fails unless its build with every switch off is byte-identical to the key (mod/README.md). The device tests are in docs/device-tests.
