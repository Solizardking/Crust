# PL-01 — Independent native Crust reference model for timestamp / freshness arithmetic

**Slot:** `PL-01` of [Solizardking/Crust#471](https://github.com/Solizardking/Crust/issues/471)
(Percolator-Lean × Crust research wave)  
**Contributor:** `@caballian`  
**Activation:** [owner allocation](https://github.com/Solizardking/Crust/issues/471#issuecomment-8067973784)
(2026-12-25 13:52 UTC) · [claim confirmation](https://github.com/Solizardking/Crust/issues/471#issuecomment-8078103194)
(2026-12-25 22:37 UTC)  
**Context:** [`aeyakovenko/percolator-lean#468`](https://github.com/aeyakovenko/percolator-lean/issues/468)
(bounding the true age of a `Young` mark price relative to the underlying feed publication)  
**Evidence class:** model-level arithmetic / independent reference implementation on synthetic fixtures.
Not a security audit, not on-chain execution evidence, not production economics advice.

---

## 1. Question and scope

`percolator-lean#468` observes that Core's `Young` predicate bounds
`now.slot - m.lastOracleSlot <= m.maxStaleness`, and the adapter bounds
`now.slot - a.movedAt <= m.maxStaleness`, but no theorem connects `movedAt` to
the underlying feed publication `t_pub`. In hybrid after-hours mode
(`FLAG_HYBRID_AH != 0`) an unchanged frozen average can be pushed at
`movedAt + maxStaleness`, silently doubling effective staleness.

This deliverable is an **independent native Crust (`oracle_freshness.crust`) reference
model** of the timestamp and freshness arithmetic with fictional clocks and
prices. It encodes the quantitative age bounds as checked `u64` decision
functions, states every unit and assumption explicitly, and tests the boundary
behaviour against an independent exact-integer Python oracle and a synthetic
fixture corpus.

Strictly offline research only: no live markets, deployed program testing,
vulnerability reproduction, keys, signatures, transactions, wallet addresses,
or production parameters.

## 2. Pinned sources and environment

| What | Revision |
|---|---|
| `Solizardking/Crust` main | `b1708207fa6317869c295c56e04ddb57e74175e1` |
| `aeyakovenko/percolator-lean` main | `8504f03c9fceba94c1f2bf6dcb0d2b74b3236329` |
| `Percolator/Oracles/Audit/PriceFromTheFeed.lean` | git blob `768d224410c8e0728172a2d45382032a108b712c` |
| Lean (repo pin) | 4.36.0 (`611c117b`, x86_64-unknown-linux-gnu) |
| Python / platform | 3.14.10 · Linux x86_64 (Fedora 44, kernel 7.2.15) |

The upstream source was read for context only; no upstream code was copied.
Crust, this report and its author are independent of Percolator and are not
endorsed by it.

## 3. Units and explicit model assumptions

| Quantity | Unit | Meaning / assumption |
|---|---|---|
| `now_slot`, `moved_at`, `pub_slot`, `crank_slot` | **slots** | Fictitious integer slots. Reference cadence 400 ms/slot (72 000 slots = 8 h; 216 000 slots = 1 day). All slot differences are non-negative by explicit monotonicity guards. |
| `pub_unix_ts`, `crank_unix_ts`, `max_feed_age` (Pyth variant) | **unix seconds** | Used only in `non_hybrid_pyth_young_ok`; never mixed or added with slot quantities. |
| `max_staleness`, `convergence_cranks` | **slots** | Staleness ceiling and explicit synthetic convergence-crank count. |
| `price_ticks`, `price_cap()` | **ticks** | Fictitious integer price ticks, `1_000_000` ticks = 1.0 unit; `price_cap() = 1_000_000_000_000` ticks. Positive and capped in acceptance functions. |
| `U64_MAX` | — | `2^64 - 1`. Every addition is proven not to wrap before it is formed; every subtraction is guarded by `>=` and saturated in `checked_age`. |

Additional structural assumptions (stated in the model, not proved from chain execution):

1. `pub_slot <= moved_at <= now_slot` in slot-feed and hybrid modes; a future
   publication is rejected by `is_future` / monotonicity guards.
2. At crank time the adapter only accepts a feed whose age is within
   `max_feed_age`: `checked_age(moved_at, pub_slot) <= max_feed_age` (or
   `crank_unix_ts - pub_unix_ts <= max_feed_age` for Pyth).
3. `max_staleness + max_feed_age`, `2 * max_staleness + max_feed_age`, and
   `max_staleness + convergence_cranks + max_feed_age` do not exceed `U64_MAX`;
   each is checked by a dedicated window guard.
4. `convergence_cranks` is an **explicit input parameter** in the `#464`-fixed
   hybrid rule; deriving the logarithmic convergence bound
   (`ceil(log(average/mark)/log(1+maxMove))`) is outside this model.

## 4. Native Crust model and derived bounds

Primary artifact: `oracle_freshness.crust` (19 functions, checked `u64`, `bool`
decision predicates). It defines `checked_age`, `young` (`age <= max_staleness`),
`wind_down` (`max_staleness < age`), three window guards, and four `MarkAgeBound`
decision functions:

| Mode | Function | Stated bound (all ages non-negative) |
|---|---|---|
| Non-hybrid, slot feed | `non_hybrid_slot_young_ok` | `now - moved_at <= max_staleness`, `moved_at - pub <= max_feed_age` ⇒ `now - t_pub <= max_staleness + max_feed_age` |
| Non-hybrid, Pyth feed | `non_hybrid_pyth_young_ok` | `now - lastLiveCrankSlot <= max_staleness` (slots) and `unix_ts(lastLiveCrank) - t_pub <= max_feed_age` (seconds) |
| Hybrid, `#464` unfixed | `hybrid_unfixed_young_ok` | `now - a.movedAt <= 2 * max_staleness` ⇒ `now - t_pub <= 2 * max_staleness + max_feed_age` |
| Hybrid, `#464` fixed | `hybrid_fixed_young_ok` | `now - a.movedAt <= max_staleness + convergence_cranks` ⇒ `now - t_pub <= max_staleness + convergence_cranks + max_feed_age` |

`accept_non_hybrid_slot` and `accept_hybrid_unfixed` additionally require
`0 < price_ticks <= price_cap()` and reject future publications.

At the illustrative synthetic weekly scale (`max_staleness = 1_512_000` slots =
7 days at 400 ms/slot, `max_feed_age = 0`), the unfixed hybrid ceiling is
`3_024_000` slots = 14 days, exactly matching the doubled-staleness concern in
#468. This is a synthetic arithmetic illustration, not a measurement of any
deployed parameter set.

`broken_strict_staleness`, `broken_hybrid_ignores_doubling` and
`broken_allows_future_pub` are one-line mutations kept solely as negative
controls; they are not used by any acceptance rule.

## 5. Verification and results

Three independent layers are compared for every fixture:

1. **Declared expectations** in `fixtures.json` (hand-computed boundary cases).
2. **Independent exact-integer Python oracle** in `check_pl01.py` (arbitrary
   precision, written from §3–§4 without importing the Crust model).
3. **Compiled native Crust model**: `crustcli compile --target python` emits
   `oracle_freshness.compiled.py` with checked `u64` arithmetic (`CrustTrap` on
   overflow), which is executed on every fixture.

Results (`results.json`, `crust_receipt.json`, `SHA256SUMS`):

| Check | Result |
|---|---|
| `crustcli check oracle_freshness.crust` | `ok` (parse + type check) |
| Synthetic fixtures (7 groups: non-hybrid slot, Pyth, hybrid unfixed, hybrid fixed, price bounds, overflow guards, Young/wind-down duality) | **45 / 45** three-way agreement |
| Exhaustive small-domain derived-bound checks | 0 failures across 70 560 non-hybrid transitive cases, 108 780 hybrid-doubling cases, 99 960 convergence cases and 1 225 Young/wind-down duality cases |
| Negative controls | **3 / 3** detected (strict `<` instead of `<=`; dropped `2 * max_staleness` ceiling; dropped publication monotonicity) |

Key fixture boundaries include exact cutoffs and one-tick/one-slot violations
for every bound, separated slot vs unix-second units, zero/future/reversed
timestamps, price `0` / `1` / cap / cap+1 / `U64_MAX`, and `U64_MAX` window
overflow guards.

## 6. Reproduction

From `evidence/pl01-oracle-freshness-caballian/` with `PYTHONPATH` set to the
repository root:

```sh
sh run.sh
```

Equivalently, step by step:

```sh
python3 -m crustcli check oracle_freshness.crust
python3 -m crustcli compact oracle_freshness.crust > oracle_freshness.compact.crust
python3 -m crustcli compile --target python oracle_freshness.crust --out oracle_freshness.compiled.py
python3 -m crustcli compile --target ir-json oracle_freshness.crust --out oracle_freshness.ir.json
python3 make_fixtures.py
python3 check_pl01.py --crust-module oracle_freshness.compiled.py
python3 build_receipt.py
```

`build_receipt.py` writes `crust_receipt.json` and `SHA256SUMS` over every
artifact. All commands are offline and deterministic on the pinned revisions.

## 7. Limitations and non-claims

- This is a **model-level arithmetic reference** on synthetic fixtures. It does
  not prove anything about `percolator-lean`'s Lean theorems, the Rust/Solana
  implementation, or any deployed program's behavior.
- `convergence_cranks` is an explicit assumption, not a derived convergence
  bound; no cross-program theorem connecting `Core`, `OracleAdapter` and feed
  publication is established here.
- The model omits signatures, account ownership, BPF compute costs, crank
  incentives, clock drift and feed correctness. The 400 ms/slot cadence is a
  stated reference conversion only.
- The generated Python backend is used as an execution vehicle for the native
  Crust IR; passing it is evidence about the model's arithmetic, not about
  sBPF compilation or on-chain execution.
- No mainnet readiness, production safety, or economic advice is claimed.

## 8. Disclosure

**AI assistance:** AI coding tools were used to prepare the native Crust model,
synthetic fixtures, independent verifier and this report. Every result reported
above was produced by commands actually run locally and reviewed before
submission. All commits in the submission PR carry `Signed-off-by` lines
(Developer Certificate of Origin), and no credentials, private keys or real
payment data appear in any artifact.
