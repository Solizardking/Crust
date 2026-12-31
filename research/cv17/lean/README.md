# CV-17 Lean 4.36.0 Decoder Model & Differential Check (`CV-LEAN-01`)

Machine-checked Lean 4.36.0 model, formal proofs, and differential harness for
the bounded CV-17 inventory decoders:

- `research/cv17/vote_state_inventory.py` (`VoteStateV4`)
- `research/cv17/stake_inventory.py` (delegated `StakeStateV2`)

## Scope & Explicit Non-Claims

This package is an **offline research decoder model** covering only the bounded
account-layout parsing and refusal logic of `vote_state_inventory.py` and
`stake_inventory.py`. It does **not**:

- authenticate stake sets or validator identities,
- compute effective / activated / deactivating stake,
- execute vote or stake instructions,
- participate in consensus, fork choice, or voting.

Existing CV-17 decoders, receipts, tests, and fixtures are untouched.

## Files

| File | Purpose |
| --- | --- |
| `lean-toolchain` | Pins `leanprover/lean4:v4.36.0`. |
| `lakefile.toml` | Lake package defining library `Cv17Lean` and native CLI `cv17_lean_diff`. |
| `Cv17Lean.lean` | Root library module importing `Cv17Lean.Decoder` and `Cv17Lean.Proofs`. |
| `Cv17Lean/Decoder.lean` | Bounded `Reader`, `decodeVote`, `decodeStake`, and exact documented refusal reason lists. |
| `Cv17Lean/Proofs.lean` | 13 machine-checked theorems (0 `sorry`, standard axioms only) + `#print axioms`. |
| `Cv17Lean/Main.lean` | Native Lean CLI (`cv17_lean_diff`) reading tab-separated accounts on stdin and emitting JSON lines. |
| `diff_check.py` | Differential harness comparing `cv17_lean_diff` against the Python decoders across seeds 1–3. |
| `differential-receipt.json` | Deterministic JSON receipt from the 18,138-account + 46-boundary + 4-header-guard run. |

## Environment & Base Commit

- **Base commit (`Solizardking/Crust@main`):** `98ccebb565a604d6ca99f77be626fbe9430a7d79`
- **Host platform:** macOS Apple Silicon (`Darwin 25.3.0 arm64`)
- **Lean toolchain:** `Lean version 4.36.0` (`leanprover/lean4:v4.36.0`)
- **Python runtime used locally:** `Python 3.9.6` (venv with `blake3`, `zstandard`, `solders`). Standard Python 3.10+ runs `unittest` natively; on Python 3.9, `diff_check.py` applies an in-memory import compatibility shim (`__future__.annotations` + `zip(strict=True)`) without modifying any existing repo files.

## Reproduction Commands

### 1. Build Lean 4.36.0 library, proofs, and CLI (with `#print axioms`)

```bash
cd research/cv17/lean
lake build
```

Observed result: `Build completed successfully (13 jobs)` with 0 errors, 0 warnings, and 0 `sorry`.

### 2. Run the 18,138-account differential check against Python

```bash
PYTHONPATH=.:sdk/python python3 research/cv17/lean/diff_check.py \
  --seeds 1 2 3 --count 3000 \
  --output research/cv17/lean/differential-receipt.json
```

### 3. Run existing CV-17 unit tests (unchanged)

On Python 3.10+:

```bash
PYTHONPATH=.:sdk/python python3 -m unittest \
  research.cv17.test_vote_stake_cases \
  research.cv17.test_vote_state_inventory \
  research.cv17.test_stake_inventory
```

Observed result (via `diff_check._ensure_imports()` on local Python 3.9.6):
`Ran 12 tests in 3.053s — OK`.

## Formal Theorems & `#print axioms` Audit

All 13 theorems in `Cv17Lean/Proofs.lean` were checked by `lake build` on Lean 4.36.0:

| Theorem | Property Proved | Axioms (`#print axioms`) |
| --- | --- | --- |
| `Cv17Lean.reader_take_in_bounds` | `Reader.take` succeeds only when `r.pos + n ≤ r.data.size`, preserves `data`, and advances `pos` by `n`. | *(none)* |
| `Cv17Lean.decodeVote_accepted_invariants` | Master invariant: owner/non-exec/3762-byte size, commissions ≤ 10,000 bps, ≤ 31 votes, conf ∈ [1, 31], strictly increasing vote slots, 1..64 voters with strictly increasing epochs, ≤ 64 credits with non-falling credits & strictly increasing epochs, in-bounds byte accounting. | `[propext, Classical.choice, Quot.sound]` |
| `Cv17Lean.decodeVote_commission_bounded` | Accepted vote has inflation & block commissions ≤ 10,000 bps. | `[propext, Classical.choice, Quot.sound]` |
| `Cv17Lean.decodeVote_votes_valid` | Accepted vote has ≤ 31 votes, confirmation counts ∈ [1, 31], and strictly increasing slots. | `[propext, Classical.choice, Quot.sound]` |
| `Cv17Lean.decodeVote_voters_valid` | Accepted vote has 1..64 authorized voters with strictly increasing epochs. | `[propext, Classical.choice, Quot.sound]` |
| `Cv17Lean.decodeVote_credits_valid` | Accepted vote has ≤ 64 credit rows with `previousCredits ≤ credits` and strictly increasing epochs. | `[propext, Classical.choice, Quot.sound]` |
| `Cv17Lean.decodeStake_accepted_invariants` | Accepted stake has owner/non-exec/200-byte size, `flags ∈ {0, 1}`, `decodedBytes = 197`, `trailingBytes = 3`. | `[propext, Classical.choice, Quot.sound]` |
| `Cv17Lean.decodeVote_deterministic` | Identical inputs produce identical `decodeVote` results. | `[propext, Classical.choice, Quot.sound]` |
| `Cv17Lean.decodeStake_deterministic` | Identical inputs produce identical `decodeStake` results. | `[propext, Classical.choice, Quot.sound]` |
| `Cv17Lean.decodeVote_refusal_documented` | Every `decodeVote` error string is one of the 11 documented refusal reasons. | `[propext, Classical.choice, Quot.sound]` |
| `Cv17Lean.decodeStake_refusal_documented` | Every `decodeStake` error string is one of the 4 documented refusal reasons. | `[propext, Classical.choice, Quot.sound]` |
| `Cv17Lean.decodeVote_no_oob_reads` | **Successful-parse bounds theorem:** when `decodeVote acc = .ok st`, `st.decodedBytes ≤ acc.data.size` (all reads stayed within the buffer). | `[propext, Classical.choice, Quot.sound]` |
| `Cv17Lean.decodeStake_no_oob_reads` | **Successful-parse bounds theorem:** when `decodeStake acc = .ok st`, `st.decodedBytes ≤ acc.data.size` (`197 ≤ 200`). | `[propext, Classical.choice, Quot.sound]` |

> **Scope note on bounds theorems:** `decodeVote_no_oob_reads` and `decodeStake_no_oob_reads` (and the `decodedBytes ≤ acc.data.size` conjuncts of the master invariant theorems) specifically quantify over **accepted** (`Except.ok`) parses. Every individual buffer read in both decoders goes through `Reader.take`, where `reader_take_in_bounds` proves that any successful `take` satisfies `r.pos + n ≤ r.data.size` (and any call with `r.pos + n > r.data.size` returns `.error "truncated vote state"` without slicing past the end of `data`).

## Differential Check Results

Full output is recorded in `differential-receipt.json`:

- **Total built accounts checked:** `18,138` (`6,046` per seed across seeds `1, 2, 3`, including all `46` named boundary cases per seed)
- **Additional header guard cases checked:** `4` (wrong owner & `executable=True` for vote and stake)
- **Total mismatches (uncapped counter):** `0` (`18,142 / 18,142` exact status, refusal-reason, and full decoded-field matches; `diff_check.py` tracks the uncapped `mismatch_count` per batch and sums it into `total_mismatches`, while capping diagnostic `mismatches` samples at 10 per batch)

| Seed | Accounts | `accounts_sha256` | Vote Accepted / Refused Match | Stake Accepted / Refused Match | Mismatches |
| --- | ---: | --- | ---: | ---: | ---: |
| 1 | 6,046 | `6a1d16e43dfa99af4f608f0d096c6c47c061854fd1a135dd51660394f5c688b2` | 2,302 / 684 | 2,672 / 388 | 0 |
| 2 | 6,046 | `60111937ecf652a7535647e2a4ad9b0711e5d41dc937e77c8c52d38274cddbe1` | 2,338 / 700 | 2,665 / 343 | 0 |
| 3 | 6,046 | `bb52afdde36b9b52b7d007f2e0210b8babadfdc2ca031154e3e7150129faac33` | 2,316 / 707 | 2,673 / 350 | 0 |
| **Total** | **18,138** | — | **6,956 / 2,091** | **8,010 / 1,081** | **0** |

Note: Seed 1 `accounts_sha256` (`6a1d16e43dfa99af4f608f0d096c6c47c061854fd1a135dd51660394f5c688b2`)
matches the canonical `research/cv17/vote-stake-cases.json` receipt bit-for-bit.

## What Was Not Checked

- **Optional Agave Rust reference rebuild (`cargo +1.99.1`):** **Not run.** Rust/Cargo is not installed on this local macOS host, so the optional Rust reference binary under `research/cv17/agave/` was not rebuilt or re-executed. Differential comparison was run directly against the Python CV-17 decoders (`vote_state_inventory.py` and `stake_inventory.py`) on the canonical generated test corpus.

## AI Assistance Disclosure

Gemini / Antigravity assisted with drafting the Lean 4.36.0 decoder model, proof tactics, native differential CLI, Python differential harness, and this README. All Lean proofs were machine-checked locally by Lean 4.36.0 (`lake build` and `#print axioms`), and all 18,138 + 4 differential cases and 12 existing CV-17 unit tests were executed and verified locally.
