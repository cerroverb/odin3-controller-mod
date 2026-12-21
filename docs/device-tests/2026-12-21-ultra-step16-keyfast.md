Odin 3 Ultra, 2026-12-20/21. Step 16, change 9 key-edge reports (MOD_KEY_FAST, sha256 836a418c...) on top of the capped CRC image.

- Flash first try, link at 1000000 with CRC, 996 to 999 reports/s, all-core load mean 998 (998-999).
- Noise at rest with deadzones 0 for 30 s: 0 changes. Report interval mean 1002 us, sd 120, min 351, max 3724.
- Normal setup, release module 2de257e1e7fbce2f, 60 s idle check 0 key events, 0 axis events.
- Owner button test 1 (30 s): every button, D-pad direction, shoulder, stick click, Select, Start and MODE pressed once each gave exactly one press and one release; B tapped fast gave 165 presses and 165 releases, alternating, shortest hold 11.4 ms.
- Owner button test 2 (30 s, tensed fast tapping): 221 taps of B in 27.4 s, alternating, hold shortest 6.9 ms, 10 % under 15.3 ms, median 27.8 ms. No tap came near the 5.2 ms per-key lock.
- Press latency on the device was not measured (needs the click test); the emulator gives median about 0.20 to 0.23 ms against 0.60 ms for the capped image.
