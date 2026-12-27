# Crust DeFAI promise-driven research M0

Build on the existing [DeFAI Round 1](../README.md), existing [Crust Stake research](../../crust-stake/README.md) and the user's reference fork [Solizardking/stake](https://github.com/Solizardking/stake/tree/2ad0a955a4e670fc287f32f735b6319cc09f2176), whose current HEAD was independently checked. It contains the BPF Stake Program, Rust interface and generated Rust/JS clients. Its historical approximate CU costs are not measured Crust costs. No replacement for the official stake program is proposed.

## First educational primitive
`reward.crust` computes fictional integer share units on a domain of balance <= total and total > 0, and the function enforces that domain itself: two guard lets at its entry trap on any out-of-domain call (a zero total, or a balance above the total), in the interpreter and in the compiled ELF alike. Callers no longer prevalidate; refused inputs return nothing. The function is still not a complete rewards system. Fresh local result: 1,000 positive synthetic inputs, interpreter and LiteSVM matched separate integer arithmetic exactly, 5 in-domain boundary cases exact, and 5 out-of-domain cases (each boundary violated one at a time) rejected by both legs; 1,624-byte ELF; 46 CU each in-domain, 25–30 CU to reject. No formal proof in this lane. See receipt.json.

## Next integrations (existing slots only)
- DEFAI-01 (#811): canonical Stake interface, read-only account/lifecycle views and cluster provenance.
- DEFAI-02 (#812): separate mathematical properties, checked source/byte receipts and fictional accounting examples.
- DEFAI-03 (#813): read-only official pool/farm discovery with source timestamps, explicit network/provider and stale indicators.
- DEFAI-04 (#814): fictional reward accounting and fee/share arithmetic, clear rounding and unallocated remainder; no custody.
- DEFAI-05 (#815): Studio study guide and local-only simulation previews; real testnet action requires the developer's separate approval and signing.
- DEFAI-06 (#816): read-only MCP evidence records and independent review.

Adopt the PDD pattern (Impl/Audit/Proofs), preserving source hashes and each proof's assumptions. No auto-trading, vault custody, real reward funding, wallet access, signing, broadcasting, production deployment, live vulnerability testing, or new rewards. Jurisdiction and financial suitability issues are separate from engineering verification.

## Replay
From a Crust checkout with solders 0.29.0 and matching compiler:
`python3 crust compile reward.crust --target sbpf-wide-expr --out reward.so`
Compare interpreter and local VM on in-domain inputs using a pinned seed and integer reference, and confirm both legs refuse the out-of-domain cases. Details in replay.py.
