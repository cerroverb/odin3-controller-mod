Odin 3 Ultra, 2026-12-20. Step 9, the link reply padded with 3 zero bytes (aeeda6f, CRC image sha256 87ccd52e...), driver with patch 1330 and the diagnostic build (ef4dab7e).

1. Before the fix (logs/link-diag/diag-load7.txt and others) 3 of 11 reloads had unanswered requests, one with 7 of 7. The host held 13 to 15 of the 16 reply bytes, every delivered count a multiple of 4 (qcom,rx-dma-len = 4).
2. Flash first try, link at 1000000 with CRC, 2732 to 2748 reports/s.
3. 20 back-to-back reloads with the diagnostic driver (logs/link-diag/reload-diag2.log): 20 of 20 on the fast link at the first request, 0 unanswered.
4. Normal setup, release module 4609f198d2f77859 (patches 1325 to 1330) through swap.sh, link at 1000000 with CRC, 60 s idle check 0 key events, 0 axis events.
- Play report, 2026-12-20 evening: the Ultra on step 9 with the release driver is nominal in use.
