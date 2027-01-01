# BUILD-08 — Two-asset pool accounting teaching model

Slot: Crust BUILD-08 (#732), activated for @tamagoxx, 0.25 SOL, deadline
6 January 2027. Original, fictional, offline teaching model only: no deployed
protocol, no real funds, no wallet, no signing, no broadcast, no live API.

## What it models

`pool.crust` (native `.crust`, function layer) — reserve/share accounting for
a fictional two-asset pool (assets A and B):

- State passed explicitly: `reserve_a`, `reserve_b`, `total_shares`
  (the function layer has no records). `state_valid` ties reserves to shares.
- Deposit: genesis mints 1 share per unit of A (1:1 fictional opening ratio);
  later deposits mint `floor(deposit_a * total_shares / reserve_a)` and
  require `floor(deposit_a * reserve_b / reserve_a)` of B.
- Withdraw: burning `shares` pays `floor(shares * reserve / total_shares)`
  of each asset; full exit returns the reserves exactly.
- Swap: constant product with a basis-point fee kept in the reserves,
  `out = floor(reserve_out * net / (reserve_in + net))` where
  `net = floor(amount_in * (10000 - fee_bps) / 10000)`.
- Checked u64 arithmetic throughout: overflow/underflow/division-by-zero
  trap, never wrap. `mul_fits`/`add_fits` state the no-overflow preconditions.
- Floor rounding everywhere, in the pool's favour: remainders stay in the
  reserves, existing holders are never diluted by rounding, dust deposits
  that would mint zero shares and zero-payout burns are rejected by the
  `*_valid` predicates instead of being taken.
- Conservation predicates: `k_not_decreasing` (k = reserve_a * reserve_b),
  `deposit_not_diluting`, `withdraw_not_diluting` (cross-multiplied, no
  fractions).

Honest limits: this is an accounting model, not a program. No accounts,
instructions, CPI, or sBPF target; no price oracle; genesis ratio is a
fictional 1:1 teaching choice; amounts are bounded by checked u64 products
(callers must satisfy the `*_valid` predicates). It deliberately avoids
duplicating accepted LP share-pricing work (MB-03): that report proved
single-asset share pricing fairness for a specific program; this model is a
standalone two-asset teaching artifact with deposit/withdraw/swap accounting.

## Independent reference

`reference.py` (Python 3 standard library only, exact integer/`Fraction`
arithmetic, deterministic) mirrors the formulas independently and verifies:

- genesis, proportional deposit, floor-mint, partial/full withdrawal,
  fee and zero-fee swap vectors;
- invalid cases: dust zero-share mint, u64 overflow product, 100% fee
  zero-output (all rejected by the `*_valid` predicates);
- exhaustive small states: deposit non-dilution, deposit→withdraw round
  trip never returns more than deposited, withdrawal non-dilution;
- swap grid: output always below the output reserve, k never decreases;
- a deterministic 200-step deposit/swap/withdraw sequence: share accounting
  always sums to `total_shares`, k never falls on swaps.

## Pinned versions and reproducible commands

- Repository baseline pin (per `CRUST.md`): `41ac10eaec24449a03c206cd5fa4c7205aeb2c7b`
- Rust (only needed for the CTC1 preview lane, not this model): 1.97.1
- Python: 3.10+ (reference run locally on 3.12.3)

From a clean checkout of the repository at the pinned revision, with this
directory copied in (proposed path `examples/two-asset-pool/`):

```
python3 -m compiler check examples/two-asset-pool/pool.crust
python3 examples/two-asset-pool/reference.py
sha256sum examples/two-asset-pool/pool.crust examples/two-asset-pool/reference.py
```

Expected reference output:

```
PASS: 2417705 checks; final reserves A=14090 B=8631 shares=10859
```

SHA-256 (as authored):

```
ecef4ce7c36e053e4348ad6919d2ebcd08aa57a8bd0713bbeb12aff8e5d32575  pool.crust
2ff545535381d5b8d69cbf81c02093c3ba02791bc412d50590ee2e354ebe778d  reference.py
```

Disclosure: AI assistance (Muse) was used to draft this model and reference;
the contributor reviews and tests everything before submitting.
