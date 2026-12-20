Odin 3 Ultra, 2026-12-20. Step 15, CRC with the 1 ms cap (MOD_CRC_CAP, e21abc1, sha256 48ab5985...), and comparison runs.

Report rate (driver counter), idle and with all 8 cores busy (sha256sum /dev/zero pinned per core, 15 samples):
- stock: idle 343-344, load mean 344 (343-344)
- uncapped CRC (87ccd52e): idle 2734-2752, load mean 2743 (2727-2767)
- capped CRC (48ab5985): idle 997-998, load mean 998 (997-1000)

During Monster Hunter Generations Ultimate (mhgurecomp) gameplay the uncapped image delivered 861 to 1352 reports/s (logs/2026-12-20-ultra-play-log-uncapped.txt, rejected frames rising about 750/s), so a plain CPU load does not reproduce the in-game loss. The capped image has not run in a game yet.

Stick and trigger noise at rest, deadzones 0 for 30 s: stock 0 value changes, uncapped 1 (RX), capped 0.

Report interval (ftrace on input_event from rsinput_rx, 2 s): stock mean 2909 us sd 804 min 1562 max 6768; uncapped mean 364 sd 109 min 86 max 3700; capped mean 1002 sd 113 min 438 max 3485.

Normal setup after the runs: release module 2de257e1e7fbce2f (patches 1325-1331), link at 1000000 with CRC, 60 s idle check 0 key events, 0 axis events. The Ultra stays on the capped image.
