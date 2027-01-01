# BUILD-04 — Subscription usage ledger (#728)

Original fictional local quota and usage bookkeeping model (`Apache-2.0`).
No real funds, wallets, keys, authentication, billing APIs, signing,
broadcasts, or deployment. AI assistance (Antigravity) disclosed; the
contributor (`@johnhagg`) reviewed, compiled, proved, and tested every
artifact locally before submission.

## Model

Account `Ledger { owner: key, epoch: u64, quota: u64, used: u64, active: u64 }`:

- `always used <= quota;`
- `always active <= 1;`
- `always owner == old(owner);`
- `always epoch >= old(epoch);`

Instructions (`examples/programs/subscription_ledger.crust`):

| Instruction | Guards | State Effect |
| --- | --- | --- |
| `open(ledger: new Ledger, owner: signer, quota)` | — | `epoch = 0`, `used = 0`, `quota = quota`, `active = 1` |
| `record_usage(ledger: mut Ledger, owner: signer, units)` | `owner == ledger.owner`, `active == 1`, `units > 0`, `units <= quota - used` | `used = old(used) + units` |
| `rollover_epoch(ledger: mut Ledger, owner: signer, new_quota)` | `owner == ledger.owner`, `active == 1` | `epoch = old(epoch) + 1`, `used = 0`, `quota = new_quota` |
| `set_quota(ledger: mut Ledger, owner: signer, new_quota)` | `owner == ledger.owner`, `new_quota >= ledger.used` | `quota = new_quota` |
| `set_active(ledger: mut Ledger, owner: signer, active)` | `owner == ledger.owner`, `active <= 1` | `active = active` |

Every refused instruction leaves all ledger state unchanged, and `ensure`
clauses pin the untouched fields as well as the updated fields.

## Files

| Path | Purpose |
| --- | --- |
| `examples/programs/subscription_ledger.crust` | Native Crust source (`40` rules proved) |
| `examples/subscription-ledger/broken_over_quota_usage.crust` | Negative control: `record_usage` checks `units <= quota`, ignoring prior `used` |
| `examples/subscription-ledger/broken_rollover_keeps_usage.crust` | Negative control: `rollover_epoch` advances `epoch` without resetting `used = 0` |
| `examples/subscription-ledger/broken_inactive_allows_usage.crust` | Negative control: `record_usage` omits `active == 1` guard |
| `examples/subscription-ledger/broken_shrink_below_used.crust` | Negative control: `set_quota` omits `new_quota >= ledger.used` |
| `examples/subscription-ledger/reference/ledger_ref.py` | Independent pure-Python `u64` integer reference (imports zero Crust code) |
| `examples/subscription-ledger/cases.json` | 9 named synthetic valid/invalid-input cases (`u64` max, zero usage, inactive, wrong signer, rollover, shrink) |
| `examples/subscription-ledger/replay.py` | Replays `cases.json` + 216-sequence bounded sweep against `expected_results.json` |
| `examples/subscription-ledger/expected_results.json` | Separate pinned expected results for all 9 cases and the 216-sequence sweep |
| `examples/subscription-ledger/test_subscription_ledger.py` | `unittest` suite checking the reference, parser, broken variants, and ELF/IDL parity |
| `examples/subscription-ledger/expected/subscription_ledger.idl.json` | Pinned Anchor-format IDL |
| `examples/subscription-ledger/expected/subscription_ledger.proof.json` | Pinned Z3 proof receipt (`crust/program-proof/v1`) |

The four broken variants are registered under `"subscription-ledger"` in
`tools/negative-tests.json`.

## Pinned versions

| Item | Value |
| --- | --- |
| Base commit (`upstream/main`) | `1868c40858fe80f6b4b386797e8df109c698d4ef` |
| Crust | `0.1.0` |
| Compiler SHA-256 | `b1eef74c507092b239e5efc691868be360a9d2f5381a7f3ec807530655e41583` |
| `z3-solver` | `5.5.0` |
| Python | `3.12.10` (`win32`) |

## Reproduce

From the repository root (with `z3-solver==5.5.0` installed):

```sh
python3 crust check examples/programs/subscription_ledger.crust
python3 crust program examples/programs/subscription_ledger.crust --out-dir build-sub-ledger
python3 crust program examples/programs/subscription_ledger.crust --receipt examples/subscription-ledger/expected/subscription_ledger.proof.json
python3 tools/negative_tests.py --case subscription-ledger
python3 examples/subscription-ledger/replay.py --check
python3 -m unittest -v examples/subscription-ledger/test_subscription_ledger.py
```

Observed locally (2026-12-28):

```text
examples\programs\subscription_ledger.crust: ok
subscription_ledger: PROVED. 40 of 40 rules, 2696 bytes, 13.4 s
MATCHES: proved again, 40 rules, the same 2696 bytes
  program 193ccb0ae6b8c345594ba0d5a02619de4093aa0d33b66af490ae32c2cb7b470f
good examples/programs/subscription_ledger.crust: subscription_ledger: PROVED. 40 of 40 rules, 2696 bytes, 11.6 s
broken broken_over_quota_usage.crust: refused, 1 rule(s) broken, first: record_usage: always used <= quota (ledger: Ledger)
broken broken_rollover_keeps_usage.crust: refused, 2 rule(s) broken, first: rollover_epoch: ensure ledger.used == 0
broken broken_inactive_allows_usage.crust: refused, 1 rule(s) broken, first: record_usage: ensure old(ledger.active) == 1
broken broken_shrink_below_used.crust: refused, 1 rule(s) broken, first: set_quota: always used <= quota (ledger: Ledger)
OK
all 9 cases and the 216-sequence sweep match the pinned results
sweep: {'sequences': 216, 'steps': 648, 'accepted': 468, 'refused': 180}
Ran 6 tests in 0.021s — OK
```

## SHA-256 digests

| Artifact | SHA-256 |
| --- | --- |
| `examples/programs/subscription_ledger.crust` | `dc7a0e9b13e99a6383374335c05c020badd27312450a86dea0b29778d8ec8f2e` |
| Compiled `subscription_ledger.so` (`2696` bytes, not committed) | `193ccb0ae6b8c345594ba0d5a02619de4093aa0d33b66af490ae32c2cb7b470f` |
| `examples/subscription-ledger/expected/subscription_ledger.idl.json` | `b4baf81f888d65041c0b5532e5bad72bdc093169c226125a693a140586fa48d9` |
| `examples/subscription-ledger/expected/subscription_ledger.proof.json` | `06f01040478a805356cf88e4f9407c9c59ed61ec1fa397f0f8a10067a8fae89f` |
| `examples/subscription-ledger/broken_over_quota_usage.crust` | `f2b8dd0ecd3f15d34301e213a5db6d790e63d0ba99ee0ceb3e4f06a34f95dea2` |
| `examples/subscription-ledger/broken_rollover_keeps_usage.crust` | `1be4dd10358d10802cc4212d36f10d4b87c741eb5424d5bb84c5ebad420bdd3f` |
| `examples/subscription-ledger/broken_inactive_allows_usage.crust` | `a987425bf4ecfb9ce05fd4ca102ae44bc55c65bc48e917c62669d011329c88f8` |
| `examples/subscription-ledger/broken_shrink_below_used.crust` | `7c58bf540725cac56d3b8950b910b19cf35536cf36c693bedf4437c0c194633d` |
| `examples/subscription-ledger/reference/ledger_ref.py` | `50fa6847b80700f8f843eec2c8f3ba5e8f76d1bc4268950ae2a9853d5e9e4b76` |
| `examples/subscription-ledger/cases.json` | `399c2b5f8529f713a571a1bc635d081caeb0486510d2f405dcbda9f6f31ad520` |
| `examples/subscription-ledger/replay.py` | `40072d65a9c319396b3698a51306642f7ff952ac00e6e20a873e76dd9c0b5252` |
| `examples/subscription-ledger/expected_results.json` | `131c62f613f64457805e5fed8ad2dd0539f53b563f7f3e90588cf60b5e571a89` |
| `examples/subscription-ledger/test_subscription_ledger.py` | `26ec3a1aa965fc965a63176c98669c6877d8b38498d8e3d2334e1793cf5c2782` |

## Honest limits (what was not run or proved)

- **No LiteSVM / Agave / Solana validator runtime execution:** `solders` is not
  installed in the local Python environment, so `subscription_ledger.so` was not
  executed inside LiteSVM or a validator runtime; runtime behavior against the
  compiled `.so` is unverified locally.
- **No Lean 4 proof:** `lean` is not installed locally and no Lean 4 module was
  authored or checked for this program.
- **Proof scope:** `crust program` proves only the 40 rules written in
  `examples/programs/subscription_ledger.crust` on the compiled sBPF bytes under
  the documented Crust `0.1.0` and `z3-solver 5.5.0` trust assumptions. It is not
  a security audit, and `replay.py` verifies the independent Python model rather
  than executing the compiled ELF.
- **Fictional local scope:** No network calls, keys, real funds, deployment, or
  compute-unit guarantees are claimed.
