# MB-05 harness and replay

The differential campaign harness is `campaign.py` in this directory — the exact
code that generated, executed, compared, and shrank every trace behind
`../REPORT.md`, including the F1 minimal reproducer in `../d07-shrunk.json`.

## Exact replay command

From the harness working directory (with the Lever model repo and the compiled
program bundle in place, pins as recorded in the report):

```
python3 campaign.py --lever <path-to-lever-model> --program <path-to-leveraged_prediction.so> --traces divergences/d07-shrunk.json
```

Pinned artifacts (from the report): Lever commit
`18d3d8dfddd5ce41c7e147033d9b953b9cdd6132`; program ELF
`leveraged_prediction.so` SHA-256
`21d4368d2d3681c87f83d00b506da2067c2a36f156806cec623b38dc0be2ac5c`
(715,920 bytes). Toolchain: rustc/cargo 1.97.1, solana-cargo-build-sbf 3.1.8,
platform-tools v1.52, Python 3.12.3, solders==0.29.0.

Expected replay result for the F1 reproducer: the compiled program errors
(`AnchorError`, `InvalidAmount` 6000, math.rs:166) while the Lean model closes
the position with zero amounts — the divergence classified in the report as a
boundary observation.
