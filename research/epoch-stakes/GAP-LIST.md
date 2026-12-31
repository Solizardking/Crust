# Prioritized Gap List & Open Gates (Post S0–S3)

| Priority | Area | Current State | Remaining Gate |
|---|---|---|---|
| **Done (S2)** | **Lean 4.36.0 Kernel Proofs** | **23/23 theorems** kernel-checked (`lean/lean-receipt.json`), zero `sorry`, standard axioms only | Keep assumptions (`RuntimeStakeMap`, `SignerAuthentic`, `ClockAuthentic`) explicit; link to compiled SBF when executable refinement lands. |
| **Done (S2)** | **10K+ Seed Differential Suite** | 10,000 seeded differential cases + 224 truncations + 465 threshold boundaries + BS-01 replays passing | Extend direct Rust FFI/CLI differential harness against upstream `mainnet.json` across ARM64/macOS. |
| **Done (S3)** | **Observer / Lean Client Shadow & Offline Vote-Intent WAL** | Implemented & tested in `shadow.py` and `vote_intent.py` | Wire into live read-only Observer daemon (owner-reviewed rollout) and validate against multi-epoch local Agave replay. |
| **P1 (Open)** | **Native `.crust` -> SBF Executable Correspondence** | Open (`epoch_stakes.crust` is host/scalar model refinement only) | Prove exact instruction-level refinement between `.crust` lowering, SBF ELF hash, and Lean model. |
| **P1 (Open)** | **When Agave's Validator Would Vote at All** | Open: the tower follows Agave's rule, but `vote_intent.py` has no 2/3 threshold and no switch proof, and takes a slot's ancestors from its caller | Add both checks with stake from a replayed bank, take ancestors from verified blocks, and compare against `solana-core`'s own decisions. |
| **P1 (Open)** | **Whole-Bank Hash & Runtime `sol_get_epoch_stake` Parity** | Open (CV-17 covers scoped 168/168 tx & 18,138 vote/stake cases) | Close remaining runtime-owned account, frozen epoch-stake snapshot, and bank-state hash gaps against pinned Agave. |
| **P2 (Open)** | **Cross-Platform Evidence** | Linux `x86_64` executed in this session | Repeat full replay + Lean + SBF receipts on Linux `aarch64` and macOS `arm64`. |
| **P3 (Owner Gate)** | **Live Devnet / Mainnet Voting** | Strictly out of scope (never executed here) | Separate owner decision, pinned protocol parity, isolated test-only signing key, monitoring/rollback, independent audit, and multi-validator testnet evidence. |
