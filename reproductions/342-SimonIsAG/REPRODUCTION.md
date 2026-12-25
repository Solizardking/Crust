# Independent reproduction — PR #342

**Reproducer:** SimonIsAG · **Date:** 2026-12-24 · **Pinned head:** `17afe7d155339ca95a1f9168bf4b64516e4b22b5`

This is an honest, independent reproduction attempt of the Bitcoin and Clarity research in PR #342. It records exactly what was executed, what matched, what was audited by reading, and what was **not** run (with reasons). No result below is overstated.

---

## TL;DR

- ✅ **Bitcoin compile reproduced independently** from the committed sources — script bytes, sizes, addresses, witness templates and sequence/version all regenerated and match the committed artifacts.
- ✅ **Committed artifact hashes verified** — `receipt.json`, theory, contract and policy source hashes match what the READMEs claim.
- ✅ **Proof soundness audited (read-only)** — all 7 theorems read; **no `sorry`/`admit`/`axiom`/`native_decide`/`unsafe`** in any audited `.lean`; the Bitcoin proof is kernel-checked (`decide +kernel`) and the acceptance checker independently re-runs `leanchecker` and rejects any theorem whose axioms exceed `{propext, Classical.choice, Quot.sound}`.
- ⚠️ **Not executed in this environment:** the Lean builds themselves (`lake build` for Clarity; `./crust bitcoin` proof run), the `bitcoind` Core comparison, `compare_traces.py`, and the node harness. Reasons below. The Clarity theorems were therefore audited by **reading**, not by building.

**Net:** the compile layer and artifact hashes are independently reproduced; the proofs are sound *as written*. Full Lean re-execution is left open — see "Not executed" and "To fully verify".

---

## 1. Bitcoin compile — independently reproduced

Ran the repo's own `bitcoin.policy.build()` against the committed `examples/bitcoin/vault.crust` and `examples/bitcoin/family.crust` (vault keys from `bitcoin/README.md`; family keys = standard secp256k1 test pubkeys). Full output in [`compiled-artifacts.json`](./compiled-artifacts.json).

| policy | script bytes | address | spend ways |
|---|---|---|---|
| vault | 78 | `bcrt1qrwxu5ac0rg0qjqtcjx8ewu7rc20802taykav8ag9xrx540hjv9esk2vjx2` | `now` (1-of owner); `recover` (1-of backup, after 144, txver 2, seq 144) |
| family | 148 | `bcrt1qyuscrh3ev456de5l5w3u3dn28dwpcxtls9pc0fm0d9ysp0xf87rq3fg698` | `together` (2-of-3); `recover` (1-of safe_deposit, after 12960) |

The vault address rebuilt purely from the README test keys **equals** the address recorded in the committed `bitcoin/core-comparison.json`. (This is a Python-side result; it is evidence the committed artifacts are regenerable, **not** itself a theorem.)

## 2. Artifact hash verification

- `svm-notes/research/clarity-capped-counter/receipt.json` SHA-256 = `7002ed92955259bd43e720ba856c4764f33f57af952f49291a533d29c6cf0ed2` — **matches** the README's claimed hash.
- `bitcoin/BitcoinPolicy.lean` (theory) SHA-256 = `63bfaa5453f6db090ecb6668fb63b9877b48f314794d3c579d1b19ecbea93224`.
- Contract and policy source hashes match. Full file inventory (20 files, sizes, SHA-256) in [`reproduction-details.md`](./reproduction-details.md).

## 3. Proof soundness audit (read-only)

Full audit, with quoted Lean statements per theorem, in [`proof-soundness-audit.md`](./proof-soundness-audit.md). Summary:

- **Bitcoin** (`compiled`, `only_these_spends`, `each_way_works`, `exactly_these_witnesses` — emitted at runtime by `bitcoin/prove.py::lean_source`, aliasing the `exact`/`safe`/`live` theorems in `BitcoinPolicy.lean`): soundness clean. Uses `decide +kernel` (kernel-checked, correctly avoiding `native_decide`). The acceptance checker (`prover/lean_audit.py` + `lean_audit.lean`) re-runs `leanchecker` and enforces the restricted axiom set — so a `sorry` or injected axiom would be rejected and is logged per theorem.
- **Clarity** (`save_exact`, `never_over_cap`, `step_is_crust_rule`, + `starts_within`): statements are faithful to the contract, no `sorry`. **Limit:** they rest entirely on the external, un-vendored `jakob-btc/lean-clarity` library (rev `f4f01b4…`); the Clarity side runs only `lake build --wfail` (catches `sorry`, not axioms inside the dependency), with no independent `leanchecker`/`collectAxioms` pass. So Clarity-side axiom-cleanliness is **asserted, not demonstrated** in this checkout.

**Three honest statement-vs-claim gaps** (fully explained in the audit):
1. "The Python compiler is not trusted" is overstated — Lean checks the byte *serializer* (`decode = compile`), but the policy literal + keys come from the trusted Python *parser*. A parser bug yields a confidently-proved *wrong* policy.
2. The Bitcoin timelock guarantee is conditional on the unproven `Enforced` (BIP-68) hypothesis; the signature guarantee is unconditional.
3. Lean checks only the 33-byte compressed-key prefix, not secp256k1 on-curve validity (enforced only by trusted Python).

The READMEs are unusually candid about these same limits.

## 4. Pure-Python checks executed

Python 3.15, from repo root. All in [`reproduction-details.md`](./reproduction-details.md).
- `python3 -m bitcoin.core_check --help` → exit 0.
- `bitcoin.policy.build()` on both examples → matches committed artifacts (above).
- Hash cross-checks → all match.
- `core_check.py` run as a script (not module) fails on a relative import — must be run as `-m bitcoin.core_check`. Noted for other reproducers.

## 5. Not executed in this environment (honest)

- **`lake build` (Clarity proof) — not run.** It fetches and builds a third-party git dependency (`lean-clarity`) and its build scripts; the automated execution policy in this environment declined to run that third-party fetch-and-build. The Clarity theorems were therefore audited by reading only.
- **`./crust bitcoin … ` proof run — not completed.** The Lean toolchain (`elan` install of `leanprover/lean4:v4.37.1`) did not finish downloading within this session, so no `.proof.json` was regenerated here.
- **`bitcoind` Core comparison — not run** (needs a `bitcoind` binary).
- **`compare_traces.py` — not run** (needs `z3`, LiteSVM bindings, and four recorded traces).
- **`node` harness (`record-counter.mjs`) — not run** (needs node + a lean-clarity checkout).

These are exactly the kinds of checks the bounty allows to be skipped; they are listed here rather than hidden.

## 6. To fully verify (commands for the next reproducer)

See [`reproduction-details.md`](./reproduction-details.md) §"Claims to independently verify with Lean" for the exact `lake build --wfail`, `./crust bitcoin …`, trace-recording and Core-comparison commands, with expected hashes.

---

*Reproduced honestly. Claims are limited to what was executed or read above; the Lean re-execution remains open for a reproducer with the toolchain pre-installed.*
