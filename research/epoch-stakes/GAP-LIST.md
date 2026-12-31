# Prioritized Gap List & Open Gates

| Priority | Area | Current State | Remaining Gate |
|---|---|---|---|
| **P0** | **Lean 4.36.0 Kernel Proofs (S2)** | Scheduled for stacked S2/S3 PR | Prove all 6 theorem groups (canonical uniqueness, completeness under trusted runtime map/total, exact threshold math & monotonicity, offset bounds, bitmap + domain-bound replay refusal under signer authenticity, epoch rollover safety) with zero `sorry` and saved `#print axioms` receipt. |
| **P0** | **10K+ Seed Differential & Upstream Parity (S2)** | Initial S1 differential + negative suite complete | Expand to `>= 10,000` deterministic seeds, full byte-truncation sweep, and direct differential checks against upstream `epoch-stakes-sdk` + `mainnet.json` fixture. |
| **P1** | **Observer / Lean Client / SDK Shadow Integration (S3)** | Scheduled for stacked S2/S3 PR | Wire read-only shadow comparison (local replay vs. RPC PDA), disagreement alerts, honest local preview, and read-only MCP/SDK tool wrappers. |
| **P1** | **Offline Validator Vote-Intent & Durable WAL Safety (S3)** | Scheduled for stacked S2/S3 PR | Implement offline unsigned vote-intent vectors (lockouts, root/fork choice, equivocation prevention, duplicate/replay refusal, durable WAL crash/restart recovery). |
| **P1** | **Native `.crust` -> SBF Executable Correspondence** | Open (currently host/scalar model refinement only) | Prove exact instruction-level refinement between `epoch_stakes.crust` lowering, generated SBF ELF hash, and Lean model. |
| **P2** | **Whole-Bank Hash & Runtime Account State Parity** | Open (CV-17 covers scoped 168/168 tx & 18,138 vote/stake cases) | Close remaining runtime-owned account, `sol_get_epoch_stake` frozen-snapshot, and bank-state hash gaps against pinned Agave. |
| **P2** | **Cross-Platform Verification** | Linux `x86_64` executed in this session | Repeat full suite + SBF/Lean receipts on `aarch64` Linux and macOS `arm64`. |
| **P3** | **Live Devnet / Mainnet Voting (Owner Gate)** | Strictly out of scope (never executed here) | Requires separate owner decision, pinned protocol parity, isolated test-only signing, monitoring/rollback, independent audit, and multi-validator testnet evidence. |
