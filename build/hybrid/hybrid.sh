#!/bin/sh
# Args NAME:KEYADDR:LEN. Key bytes replace each open function so every address matches the stock image.
set -eu
HERE=$(cd "$(dirname "$0")" && pwd); P=$(dirname "$(dirname "$HERE")")
ROOT=/opt; [ -d /opt/odin3-mcu-matchcheck ] || ROOT=/var/opt
TC=${TOOLCHAIN:-$ROOT/odin3-mcu-matchcheck/toolchain}/ac6/6.18/bin
KEY=${STOCK_FIRMWARE:-$ROOT/odin3-mcu-answer-key/mcuapp_firmware.bin}
SCRATCH=${SCRATCH:-/tmp/odin3-hybrid}
KEEP=${KEEP:---keep=uart1_send_byte}
rm -rf "$SCRATCH"; mkdir -p "$SCRATCH/build/obj"; cp -r "$P/src" "$SCRATCH/src"
cp "$P/build/compile.sh" "$SCRATCH/build/"; cp "$HERE/hybrid.sct" "$SCRATCH/build/odin.sct"
for spec in "$@"; do
  name=${spec%%:*}; rest=${spec#*:}; addr=${rest%%:*}; len=${rest#*:}
  python3 -I "$HERE/cut.py" "$SCRATCH/src" "$name"
  python3 -I "$HERE/blob.py" "$KEY" "$name" "$addr" "$len" > "$SCRATCH/build/blob_$name.s"
done
cd "$SCRATCH/build"
./compile.sh
"$TC/armasm" --cpu=Cortex-M0 --apcs=interwork --pd "__MICROLIB SETA 1" -o obj/startup.o ../src/startup/startup_gd32e23x.s 2>&1 | grep -v -e A1950W -e "^0 Errors, 1 Warning" || true
for s in blob_*.s; do "$TC/armasm" --cpu=Cortex-M0 -o "obj/${s%.s}.o" "$s"; done
FIRST="obj/main_main.o obj/protocol_protocol.o obj/i2c_kth_kth577x.o obj/i2c_kth_iic_pins.o"
REST=$(ls obj/*.o | grep -vxF "$(echo "$FIRST" | tr ' ' '\n')")
"$TC/armlink" --cpu=Cortex-M0 --library_type=microlib --strict --scatter=odin.sct $KEEP "--keep=*(.text.hybrid_cut_*)" \
  --map --symbols --list=odin.map -o odin.axf $FIRST $REST
"$TC/fromelf" --bin --output=bin odin.axf
python3 -I "$HERE/ranges.py" bin/ER_IROM1 "$KEY"
