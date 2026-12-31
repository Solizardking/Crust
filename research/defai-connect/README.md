# Crust DeFAI CONNECT (Milestones C0 & C1)

Offline proof-oriented DeFAI integration connecting `crustDAS` (PR #1370), `crust-privacy` (PR #1371), native SOL/Stake lifecycle & accounting (DEFAI-01/02), optional Percolator M30 price evidence (PR #1351), Agent Kit journal guarantees, and DEFAI-05 human-controlled unsigned action previews into one deterministic `crust/defai-connect/v1` workflow.

## Scope

- **C0 (Reconcile & Shared Interface):** Mapped dependency inventory (`DEPENDENCIES.md`), strict `crust/defai-connect/v1` schema (`SCHEMA.json`), trust boundaries (`TRUST-MODEL.md`), and offline zero-network CLI (`defai_connect/cli.py`).
- **C1 (Proof-Oriented Staking Vertical Slice):** End-to-end offline workflow:
  1. SPL/Token-2022 asset evidence via `crust_das` (`getCrustAssetEvidence` + `TrustedCheckpointPolicy`), replaying the real pinned local Agave fixture from PR #1370.
  2. Native SOL & Stake account state via an explicit native account reference adapter (never falsely claiming `crustDAS` native SOL support), implementing DEFAI-01 lifecycle/authority/lockup rules and DEFAI-02 checked integer base-unit conservation.
  3. Optional Percolator M30 two-source price evidence (runtime-derived clock, freshness, confidence, quorum spread; labeled `REFERENCE_ONLY`, strictly separate from integer base-unit amounts, fail-closed on stale/spoofed inputs).
  4. Optional `crust-privacy` (PR #1371) selective-disclosure receipt verification (explicitly non-ZK reference model; private witness never leaves local plane).
  5. Policy-checked unsigned action preview (`stake`, `delegate`, `deactivate`, `withdraw`) compatible with DEFAI-05 (`crust/defai05-human-controlled-plan/v1`), one-time human approval binding, atomic SQLite WAL journal with crash/restart recovery, and standalone offline verifier (`defai_connect/verifier.py`).
- **C4 Documents Only:** Staged Devnet rehearsal plan and mainnet readiness checklist in `DEVNET-REHEARSAL.md`. No Devnet or mainnet actions, keys, signing, or deployments are performed.

## Exact Reproduction Commands

### Linux x86_64 (tested in this PR)

```bash
cd research/defai-connect
python3 -m unittest discover -s tests -v
(cd lean && lake build && lake env lean DefaiConnect/CheckAxioms.lean)
python3 replay.py
sha256sum -c SHA256SUMS
```

### Owner Mac ARM64 (NOT RUN here — owner-only)

```bash
git fetch origin research/defai-connect-c0-c1
git checkout research/defai-connect-c0-c1
cd research/defai-connect
python3 -m unittest discover -s tests -v
(cd lean && lake build && lake env lean DefaiConnect/CheckAxioms.lean)
python3 replay.py
shasum -a 256 -c SHA256SUMS
```

## Explicit Limitations

1. **Offline Research Preview Only:** No wallet credentials, no signing, no transaction bytes, no broadcasting, no autonomous trading or custody.
2. **crustDAS Index Commitment:** `das_index_root` is a Crust index commitment, not a Solana consensus state root.
3. **Native SOL Boundary:** Native SOL and Stake accounts are consumed through `native-account-reference/v1`, not claimed as `crustDAS` native SOL support.
4. **Percolator Price Evidence:** Marked `REFERENCE_ONLY`; fails closed when stale or unavailable; kept strictly separate from integer base-unit amounts.
5. **Privacy Rings (PR #1371):** Uses a deterministic SHA-256 reference model (`is_zero_knowledge: false`), not a zero-knowledge proof system.
6. **Lean 4.36.0 Proofs:** Verify abstract model invariants only, not formal refinement of compiled sBPF ELF bytes. Adapter correspondence is differential testing only.

## AI Disclosure & Licensing

This milestone was implemented with AI assistance (draft PR, no `Signed-off-by` added on behalf of any human; genuine human DCO sign-off and maintainer review required before merge). Uses Python 3 standard library and Lean 4.36.0 only; no new external dependencies or paid services introduced. No affiliation or partnership with Toly/aeyakovenko, the Solana Foundation, Helius, Raydium, Orca, or reBase is implied.
