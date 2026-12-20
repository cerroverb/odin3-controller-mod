Odin 3 Ultra, 2026-12-20. Step 7b, change 7 with at most one report per ms (fa4bb48, sha256 0d190100...).

1. Flash first try. The 0xF1 request after the flash was not answered in time (late reply logged as unhandled 0xf1), so the link stayed at 115200, 498 to 499 reports/s.
2. The stock module was loaded after that (modprobe), no calibration applied, link 115200.
3. 60 s idle check on that setup: 70 key events, all D-pad right (547) press and release, axis ranges LX -993 to 989, LY -350 to 110, RT 0 to 464. Not known whether the device was being handled at the time.
4. Reverted to 4i-q (2995ca1d), flash first try, link at 1000000 baud, 963 to 964 reports/s, calibration restored (188, -247). 60 s idle check, 0 key events, 0 axis events.

The 70 events in point 3 were the device in use. Second try of 7b: flash first try, link at 1000000 baud, 998 to 999 reports/s, sticks at rest LX -6 LY -215 RX -52 RY 233 before calibration, calibration restored (188, -247), 60 s idle check 0 key events, 0 axis events. 7b stays on the Ultra.
