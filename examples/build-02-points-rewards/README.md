# BUILD-02: Points and Rewards Calculator

Original native Crust program (`points_rewards.crust`) modeling a strictly local, fictional loyalty points ledger with exact unsigned integer arithmetic (`u64`), explicit floor and half-up rounding, nonnegative bounded totals, tier classification, and owner-gated redemption.

Scope: strictly local, fictional examples. No real funds, wallets, signing, broadcasts, live APIs, or chain deployment.

## Design Summary

- **Account (`PointsLedger`)**: `owner: key`, `cap: u64`, `points: u64`, `lifetime_earned: u64`, `lifetime_redeemed: u64`, `tier: u64`.
- **Arithmetic & Rounding (exact `u64`, no floating point)**:
  - `earn_floor`: `earned = (amount * rate_bps) / 10000` (guarded by `1 <= rate_bps <= 10000` and `amount <= U64_MAX / rate_bps`).
  - `earn_half_up`: `earned = (amount * rate_bps + 5000) / 10000` (guarded by `1 <= rate_bps <= 10000` and `amount <= (U64_MAX - 5000) / rate_bps`).
  - Post-conditions prove exact integer rounding bounds without division (`earned * 10000 <= num < (earned + 1) * 10000`).
- **Tiers (monotone on `lifetime_earned`, preserved across `redeem`)**:
  - `0` (Bronze): `< 1000`
  - `1` (Silver): `1000..4999`
  - `2` (Gold): `>= 5000`
- **Inductive Account Invariants (`always`)**:
  - `cap > 0`
  - `points <= cap`
  - `owner == old(owner)`
  - `lifetime_earned >= old(lifetime_earned)`
  - `lifetime_redeemed >= old(lifetime_redeemed)`
  - `lifetime_redeemed <= lifetime_earned`
  - `points + lifetime_redeemed == lifetime_earned` (conservation: prevents creating or destroying points)
  - `tier <= 2`
  - Exact tier correspondence with `lifetime_earned` thresholds.
- **Note on Z3 Catch**: An earlier draft omitted `always points + lifetime_redeemed == lifetime_earned`. Running the real Z3 prover caught that gap immediately on `redeem` (`34/35`, counterexample: `points=1, lifetime_earned=0, lifetime_redeemed=0, cost=1`). Adding the conservation invariant and exact tier invariant brought the program to `55/55` proved rules.

## Pinned Versions

- Base Crust commit: `bb8edace84e05dfaac88270073c3599cc44c765a` (`upstream/main`)
- Crust version: `0.1.0`
- Compiler SHA-256 (recorded in `build/points_rewards.proof.json`): `b1eef74c507092b239e5efc691868be360a9d2f5381a7f3ec807530655e41583`
- Python: `3.11.9`
- Z3 (`z3-solver`): `5.5.0`

## Reproducible Local Commands

Run from repository root with `z3-solver==5.5.0` installed (e.g. inside an isolated venv):

```powershell
python crust program examples/build-02-points-rewards/points_rewards.crust --out-dir examples/build-02-points-rewards/build
python crust program examples/build-02-points-rewards/points_rewards.crust --receipt examples/build-02-points-rewards/build/points_rewards.proof.json
python crust check examples/build-02-points-rewards/points_rewards.crust
python -m unittest examples/build-02-points-rewards/test_points_rewards.py -v
```

## Observed Local Output

- `crust program ... --out-dir examples/build-02-points-rewards/build` (exit `0`):
  `points_rewards: PROVED. 55 of 55 rules, 3248 bytes, 28.3 s`
  (`bytes`: `status=proved`, `paths=121`, `queries=2429`; network target: `both`).
- `crust program ... --receipt examples/build-02-points-rewards/build/points_rewards.proof.json` (exit `0`):
  `MATCHES: proved again, 55 rules, the same 3248 bytes`
  `  program dc64dba86afca2fb663a99ea8212d9dec89d3e7f416a707f618c6796fc3d6d59`
- `crust check examples/build-02-points-rewards/points_rewards.crust` (exit `0`):
  `examples\build-02-points-rewards\points_rewards.crust: ok`
- `python -m unittest examples/build-02-points-rewards/test_points_rewards.py -v` (exit `0`):
  `Ran 4 tests in 29.524s — OK`
  - `test_expected_results_cases` (27 synthetic valid and invalid cases in `expected_results.json`, verifying state unchanged on every refusal)
  - `test_multi_step_sequence_conservation` (open -> earn -> redeem -> Gold -> full redeem keeps Gold)
  - `test_floor_and_half_up_negative_control` (confirms floor vs half-up diverge at `5000 * 1 / 10000`)
  - `test_negative_control_missing_cap_guard_fails_proof` (confirms removing `require earned <= ledger.cap - ledger.points;` makes `crust program` fail with `BROKEN` on `always points <= cap`)

Without `z3-solver` installed, the first three tests pass and the fourth is skipped (`z3-solver not installed`).

## SHA-256 Hashes

| File | SHA-256 |
| --- | --- |
| `points_rewards.crust` | `98f393a6ade6f850db33099e005163b238dd9ebe034613d5796fcc843a4eee7d` |
| `expected_results.json` | `509e729db9b19c74a5892818234c51f78efabaeca2cb1f1d22e4660b27f531f2` |
| `test_points_rewards.py` | `414cc11e51ae6272eec98b5e037eeaed0e5ee505d4277927b1985eaa440d0d23` |
| `build/points_rewards.so` | `dc64dba86afca2fb663a99ea8212d9dec89d3e7f416a707f618c6796fc3d6d59` |
| `build/points_rewards.idl.json` | `f326af3965e0410c3e69df7a8da2184d4ece617ee550a865b9b4e4eb0648adab` |
| `build/points_rewards.proof.json` | `6396a97b1239e50eca13254f182d518c444311ef6be40333ff6de1a846ce3934` |

## Explicitly Not Run / Not Proved

- `LocalVm` / LiteSVM execution of the compiled `points_rewards.so` binary (`solders` / `litesvm` packages are not installed in this Windows environment; tests exercise the independent Python reference model and `crust program`'s Z3 symbolic sBPF verification).
- Solana devnet/mainnet deployment, live transactions, real wallets, or on-chain compute-limit benchmarking (strictly local synthetic scope).
- Lean 4 proof replay (not applicable to `program` files proved via Z3; see `build/points_rewards.proof.json` `limits` section).
- Unstated specification rules: as documented by Crust, Z3 only checks the rules written in `points_rewards.crust` and trusts the checker's sBPF model, Z3's refutations, Solana's input layout, and runtime rollback on error. Automated proof is not a security audit.

## License & Third-Party Material

Original contribution licensed under Apache 2.0 (see repository `LICENSING.md`). Generated artifacts in `build/` are emitted by `crust program` from `points_rewards.crust`. No third-party code, data, or assets included.

## AI Assistance Disclosure

Drafted, strengthened, and locally verified with AI coding assistance; reviewed before submission.
