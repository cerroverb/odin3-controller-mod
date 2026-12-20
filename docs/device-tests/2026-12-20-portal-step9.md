Odin 3 Portal, 2026-12-20. From 7b (0d190100) to step 9 (87ccd52e, CRC, padded link reply).

1. First try did not flash. The update load used module.args with link_baud, 7b's unpadded reply went unanswered and the update attribute refused writes (No such device, then Operation not permitted) while patch 1330's retries ran. The MCU stayed on 7b.
2. Update load without link_baud and frame_check, flash first try, link at 1000000 with CRC, 2658 to 2709 reports/s, sticks at rest LX 6 LY -53 RX -4 RY 3.
3. Normal setup, module.args link_baud=1000000 frame_check=1, release module dbf5970fc7b537d8 (Armada a3e3e42, patches 1325 to 1330) through swap.sh, link at 1000000 with CRC, 60 s idle check 0 key events, 0 axis events. The Portal has no stored calibration.
