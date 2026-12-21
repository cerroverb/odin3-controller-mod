#!/bin/sh
set -eu
# /opt is read-only on the Odin 3
ROOT=/opt; [ -d /opt/odin3-mcu-matchcheck ] || ROOT=/var/opt
TC=${TOOLCHAIN:-$ROOT/odin3-mcu-matchcheck/toolchain}/ac6/6.18/bin
KEY=${STOCK_FIRMWARE:-$ROOT/odin3-mcu-answer-key/mcuapp_firmware.bin}
cd "$(dirname "$0")"
python3 -I ../tools/functions.py "$KEY" > key-functions.txt
{ cat ../src/symbols.txt ../src/*/symbols.txt
  cat ../src/ledger.tsv ../src/*/ledger.tsv | awk -F'\t' 'NF>3 {printf "%08x %s\n", strtonum("0x" $1)+1, $3}'
  cat libnames.txt
} | grep -v '^#' | grep . | sort -u > names-all.txt
rm -rf obj
./compile.sh
"$TC/armasm" --cpu=Cortex-M0 --apcs=interwork --pd "__MICROLIB SETA 1" -o obj/startup.o ../src/startup/startup_gd32e23x.s 2>&1 | grep -v -e A1950W -e "^0 Errors, 1 Warning" || true
# armlink keeps the string pool in object input order, so the objects with strings go in image order.
FIRST="obj/main_main.o obj/protocol_protocol.o obj/i2c_kth_kth577x.o obj/i2c_kth_iic_pins.o"
REST=$(ls obj/*.o | grep -vxF "$(echo "$FIRST" | tr ' ' '\n')")
"$TC/armlink" --cpu=Cortex-M0 --library_type=microlib --strict --scatter=odin.sct \
  --map --symbols --list=odin.map --info=sizes,totals,unused -o odin.axf $FIRST $REST
"$TC/fromelf" --bin -o odin.bin odin.axf
python3 -I compare.py odin.bin "$KEY" odin.axf key-functions.txt names-all.txt
