# M4 Max owner replay — December 28, 2026

Independent second-hardware replay of CPP-METAL-01 (#962), on the owner’s Apple M4 Max, macOS 26.7.6 (25G5511c), exact checkout `f530bce32a039ce283e970acc2f1a4eadbc338c1`. The owner reported that all 12 original SHA256SUMS entries passed and ran the published Swift/Metal procedure. The four JSON receipts are attached as supplied (terminal newline preserved); medians and nearest-rank p90 recomputed from raw samples. No binary included.

| Order | Independent (ms) | Shared (ms) | Tile 16 (ms) | Tile 1 (ms) |
|---|---:|---:|---:|---:|
| Forward | 43.9925 | 33.93025 | 2.331917 | 10.03375 |
| Reverse | 44.312083 | 33.904708 | 2.35375 | 9.991042 |

16,384 prefix rows, 16 sequences; median nine dispatches. Independent/tile16 18.87× and 18.83×; same SIMD layout tile1/tile16 4.30× and 4.24× (separate processes). All four reports have 126 rows each; 504 timing rows, 4,536 samples, every median and p90 recomputed without discrepancies. Maximum absolute error 1.341104507446289e-7; maximum tolerance fraction 0.004155560862272978. Short cases can regress, including 4096×1 versus tile1 (both orders). No end-to-end decode, full model inference, binary size claim or network measurement. No thermal/frequency controls. Hardware-dependent wall times, not a production benchmark or proof.

Reproduce using the exact original `RESULTS.md` procedure, then run `python3 report.py receipts/m4-max-owner-20261228` from the metal directory. Source and prior M1 Pro receipts untouched. Owner supplied raw data; arithmetic checked separately. 
