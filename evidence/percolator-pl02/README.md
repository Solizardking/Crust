# PL-02: Cumulative Funding Accounting Bounds (Abstract Mathematical Treatment)

**Track:** Percolator-Lean × Crust Independent Research Fellowship (`Solizardking/Crust#471`, slot `PL-02`)  
**Context:** [`aeyakovenko/percolator-lean#474`](https://github.com/aeyakovenko/percolator-lean/issues/474)  
**Pinned Upstream Revision:** `aeyakovenko/percolator-lean@31340bcae425e1399eb7a8a4e8b637e2cb4a1929`  
**Scope:** Offline, purely synthetic integer arithmetic and abstract mathematical proofs. No live markets, no deployed program testing, no vulnerability reproduction, no keys, no transactions, no deployment.

---

## 1. Exact Constants & Model Definitions (from `31340bc`)

From `Percolator/Layout.lean`, `Percolator/Core/Audit/Funding.lean`, `Percolator/Core/Audit/Cranks.lean`, and `Percolator/Core/Audit/Positions.lean`:

| Symbol | Value | Meaning |
|---|---|---|
| `POS_SCALE` | `1_000_000` (`10^6`) | Fixed-point size & price scale |
| `K_SCALE` | `10_000` (`10^4`) | Extra precision digits in `kLong`/`kShort` |
| `BPS_DEN` | `10_000` | Basis-points denominator |
| `SLOTS_PER_8H` | `72_000` | 8 hours at 400 ms/slot |
| `OUTAGE_CAP_SLOTS` | `720_000` | `10 * SLOTS_PER_8H` (80 hours) |
| `PREM_ZERO` | `2^62` | Unbiased zero offset for stored `premiumEwma` and `fundingOwed` |
| `PREM_FULL` | `1_000_000_000_000` (`10^12`) | 100% premium (`10^8` = 1 bps) |
| `MAX_PRICE` | `1_000_000_000_000` (`10^12`) | `$1,000,000` at E6 |
| `MAX_MOVE_BPS_LIMIT` | `1_500` | `m.maxMoveBps ≤ 1500` in `Positions.Limits` |
| `Price.perUnit` | `7_200_000_000_000` | `PREM_FULL * SLOTS_PER_8H / K_SCALE` |

Key pure integer definitions:

- `capBps(m) = (m.fundingCfg >> 32) & 0xFFFF`
- `fadeSlots(m) = (m.fundingCfg >> 48) & 0xFFFF`
- `top(m) = min(m.maxMoveBps, capBps(m)) * (PREM_FULL // 10_000)`
- `speed(m) = 0` if `fadeSlots(m) == 0` else `top(m) // fadeSlots(m)`
- `size(m, i) = max(0, |premium(m)| - speed(m) * i)` (Nat truncating subtraction)
- `counted(m, slot) = m.lastOracleSlot + min(slot - m.lastOracleSlot, 720_000)`
- `owedAt(m, slot) = owed(m) + sign(premium(m)) * sum_{i=from'}^{to-1} size(m, i)`  
  where `from' = max(m.lastOracleSlot, m.premiumSlot) - m.premiumSlot` and `to = counted(m, slot) - m.premiumSlot`
- `step(m, dt) = m.maxMoveBps // 2` if `dt == 1 and m.maxMoveBps > 1` else `m.maxMoveBps`
- `budget(m, dt) = m.markPrice * step(m, dt) // 10_000`
- `diff = |newMark - oldMark|`
- `funding = 0` if `empty(m)` else `min(|owed| * oldMark // perUnit, (budget - diff) * K_SCALE)`
- `charged = 0` if `empty(m)` else `(funding * perUnit + oldMark - 1) // oldMark` (when `oldMark > 0`; `0` when `funding == 0`)
- `left = 0` if `empty(m)` else `sign(owed) * min(|owed| - charged, top(m) * 720_000)`

Note: `Funding.lean` and `Cranks.lean` use Lean's saturating `Nat` subtraction for `size` and `diff` (implemented via `(a - b) + (b - a)`). `verify_pl02.py` mirrors these exact semantics with arbitrary-precision Python integers.

---

## 2. Main Bounds (Proof Sketches)

Assume `Positions.Limits(m)` holds at every reachable state (in particular `|premium(m)| ≤ top(m)` and `m.premiumSlot ≤ c.slot`), and every `Op 4 UpdateOracle` satisfies `Price.Allowed` (in particular `diff ≤ budget` when `¬empty(m)` and `c.slot > m.lastOracleSlot`).

### Theorem 1 — Per-Update Combined Step Bound

For every valid `Op 4 UpdateOracle` on a non-empty market:

$$
|\text{newMark} - \text{oldMark}| \cdot K_{\text{SCALE}} + \text{funding} \le \text{budget} \cdot K_{\text{SCALE}}
$$

**Proof.**
By `Price.Allowed`, `diff ≤ budget`, so `budget - diff ≥ 0` in $\mathbb{N}$. By definition:
`funding = min(⌊|owed| * oldMark / perUnit⌋, (budget - diff) * K_SCALE) ≤ (budget - diff) * K_SCALE`.
Adding `diff * K_SCALE` to both sides gives:
`diff * K_SCALE + funding ≤ diff * K_SCALE + (budget - diff) * K_SCALE = budget * K_SCALE`.
Consequently `|Price.gain| = |(newMark - oldMark) * K_SCALE - sign(owed) * funding| ≤ budget * K_SCALE`.
On an empty market (`empty(m)`), `funding = 0`. $\square$

### Theorem 2 — Single-Outage Ceiling (`OutageFundingCappedAt80h`)

Across any oracle silence of arbitrary length `slot - m.lastOracleSlot ≥ 0` (even if arbitrary trades update `premiumEwma` and `premiumSlot` during the silence):

1. The number of premium-slots **added** in `owedAt(m, slot) - owed(m)` satisfies:
   $$
   |\text{owedAt}(m, \text{slot}) - \text{owed}(m)| \le \text{top}(m) \cdot 720{,}000
   $$
2. After the update completes, the residual `Price.left` satisfies:
   $$
   |\text{Price.left}| \le \text{top}(m) \cdot 720{,}000
   $$

**Proof.**
Let $L = \text{lastOracleSlot}$, $P = \text{premiumSlot}$, $S = \text{slot}$, and $C = \text{counted}(m, S) = L + \min(S - L, 720{,}000)$.
The summation bounds in `owedAt` are `from' = max(L, P) - P` and `to = C - P`.
If $C \le \max(L, P)$, the sum is empty ($0$).
Otherwise, the number of terms is:
$$
\text{to} - \text{from}' = C - \max(L, P) \le C - L = \min(S - L, 720{,}000) \le 720{,}000.
$$
By `Positions.Limits`, `|premium(m)| ≤ top(m)`. Since `size(m, i) = max(0, |premium(m)| - speed(m) * i) ≤ |premium(m)| ≤ top(m)`, each term is at most `top(m)`. Thus the sum has magnitude at most `top(m) * 720_000`.
Part (2) follows directly from `min(|owed| - charged, top(m) * 720_000) ≤ top(m) * 720_000`. $\square$

**Important subtlety (trade during silence):** Even though `Limits` allows `|owed(m)|` prior to an update to be up to `top(m) * (720_000 + min(720_000, P - L))` (when a trade occurs after `L` and before `S`), the single-update *increment* `owedAt - owed` is always capped at `top(m) * 720_000`, and `Price.left` resets the residual cap to `top(m) * 720_000`.

### Theorem 3 — Cumulative Interval Ceiling (`CumulativeFundingWithinCap`)

Over any sequence of $N$ valid `Op 4 UpdateOracle` calls spanning slots $t_0 \le t_1 \le \dots \le t_N$ with $\Delta t = t_N - t_0$, starting from `owed_0 = 0`, with arbitrary trades between updates and `mark_i ≤ maxMark` at every update:

1. **Gross premium-slots accrued:** On each step $i \in \{1, \dots, N\}$, the accrual interval $[\max(t_{i-1}, P_i), \text{counted}(t_i))$ is contained in $[t_{i-1}, t_i)$ and has length $\le t_i - t_{i-1}$. Hence:
   $$
   \sum_{i=1}^{N} |\Delta \text{owed}_i| \le \text{top}(m) \cdot \sum_{i=1}^{N} (t_i - t_{i-1}) = \text{top}(m) \cdot \Delta t.
   $$
2. **Gross premium-slots charged:** Since `|owed_i| ≤ |left_{i-1}| + |Δowed_i|` and `|left_i| ≤ |owed_i| - charged_i`, telescoping from `left_0 = owed_0 = 0` yields:
   $$
   \sum_{i=1}^{N} \text{charged}_i + |\text{left}_N| \le \sum_{i=1}^{N} |\Delta \text{owed}_i| \le \text{top}(m) \cdot \Delta t.
   $$
   Note: this holds **even when `owed` flips sign** across updates, because $|a + b| \le |a| + |b|$ and cancelling accruals only reduce `|owed|` (never increase it).
3. **Cumulative funding index units:** For each update $i$ with `funding_i > 0` (which implies `oldMark_i > 0`), ceiling division in `Price.charged` guarantees:
   $$
   \text{funding}_i \cdot \text{perUnit} \le \text{charged}_i \cdot \text{oldMark}_i \le \text{charged}_i \cdot \text{maxMark}.
   $$
   Summing over $i = 1, \dots, N$ and dividing by `perUnit`:
   $$
   \sum_{i=1}^{N} \text{funding}_i \le \left\lfloor \frac{\text{top}(m) \cdot \Delta t \cdot \text{maxMark}}{\text{perUnit}} \right\rfloor = \left\lfloor \frac{\min(\text{capBps}, \text{maxMoveBps}) \cdot \text{maxMark} \cdot K_{\text{SCALE}} \cdot \Delta t}{10{,}000 \cdot 72{,}000} \right\rfloor.
   $$
   Because `PREM_FULL` cancels between `top(m)` and `perUnit` (note `PREM_FULL = 10^12` is exactly divisible by both `10_000` and `K_SCALE = 10_000`), the bound in issue `#474` holds cleanly **and** is even slightly tighter than the issue's `+ (#updates)` cushion (which conservatively absorbs per-update integer rounding if one bounds from `charged` in the opposite direction).

**Observation on `charged ≤ |owed|`:** When `funding_i = ⌊|owed_i| * oldMark_i / perUnit⌋`, we have `funding_i * perUnit ≤ |owed_i| * oldMark_i`, so `⌈funding_i * perUnit / oldMark_i⌉ ≤ |owed_i|` always holds in exact integers — no underflow occurs in `|owed| - charged`.

---

## 3. Reproducible Verification

```sh
python3 evidence/percolator-pl02/verify_pl02.py --write-results
python3 scripts/check_evidence.py evidence/percolator-pl02/evidence.json
```

`verify_pl02.py` uses only the Python 3 standard library and checks:
- Exact integer identity checks for constants (`Price.perUnit == 7_200_000_000_000`, `PREM_FULL` divisibility).
- 11 synthetic scenarios in `fixtures.json` spanning Theorems 1, 2, and 3 (including `dt = 1` half-budget, price-move consuming full budget, 100h/1000h outages, mid-outage trades, sign flips, deferred budget-constrained funding, fade decay, empty market, and `capBps = 0`).
- Deterministic fuzz-free stress sweep (fixed seed `20261225`, 200 multi-step random integer histories of 1–12 updates each) checking all three bounds plus `charged ≤ |owed|`.
- Negative/mutation check: deliberately disabling the 80h cap on the 1000h outage fixture confirms the verifier rejects the uncapped accrual.

---

## 4. Explicit Limitations

1. **No Lean 4 proof checked locally:** This environment does not have `lean` or `elan` installed. The proofs above are paper-level mathematical arguments paired with an exact Python integer model check; they are **not** machine-checked Lean 4 theorems committed to `percolator-lean`.
2. **Model level only:** All checks use the abstract definitions read from `aeyakovenko/percolator-lean@31340bcae425e1399eb7a8a4e8b637e2cb4a1929` (`Layout.lean`, `Funding.lean`, `Cranks.lean`, `Positions.lean`). This does not verify compiled sBPF bytecode, runtime CU usage, or any deployed program.
3. **Precondition assumption:** Theorem 3 assumes `owed_0 = 0` at the start of the interval and `mark_i ≤ maxMark` at every update; if `owed_0 ≠ 0`, an additive term `|owed_0| * maxMark / perUnit` is required.
4. **Side-level vs. trader-level funding:** As warned in `Funding.lean`, funding is charged to whoever holds the position when the oracle update lands, not prorated to who held it while the premium accrued.
5. **No live or production claims:** No live markets, keys, RPC endpoints, or real prices were used. `authorization` in `evidence.json` is strictly `false`.

---

## 5. AI Assistance Disclosure

This deliverable (`README.md`, `fixtures.json`, `verify_pl02.py`, `results.json`, `evidence.json`) was researched, drafted, and verified with AI coding assistance (Google Antigravity CLI agent) operating autonomously under contributor `@cjc-0`. All outputs were checked deterministically via `verify_pl02.py` and `scripts/check_evidence.py`, and commits are signed off (`git commit -s`).
