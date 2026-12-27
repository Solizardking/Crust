# Crust bounty ledger registry (M0, local only)

A native `.crust` write-once receipt account records a public GitHub login (up to 39 ASCII bytes, five little-endian u64 words), stable GitHub numeric ID, issue number, lifecycle status, intended bounty amount in lamports-equivalent, source snapshot digest and individual row digest. It records an attestation, never funds, claims, payment addresses, wallet ownership or payout authorization. `paid` means a published ledger status, not proof of settlement. The publisher's signature identifies the attesting Solana key, not the contributor. The verifier must trust only the project-designated publisher, compare the canonical Git commit and row hash, and check the full snapshot for completeness; this M0 does not enforce publisher allowlisting, uniqueness across accounts, or snapshot completeness on-chain. Corrections are newer snapshots, not edits to existing receipt accounts.

The exporter projects only named public ledger fields. The public snapshot is sorted by slot ID and canonical JSON is ASCII, sorted keys, no extra spaces, SHA-256; the row digest covers the full slot ID and issue URL as well as the account fields. The snapshot digest includes the source commit. The host validates the login and builds zero-padded ASCII words; the program proves the specified assignments and numeric bounds, not GitHub identity or cryptographic hash correctness. For privacy, confirm permission to publish permanent contributor names before any live write; do not publish claim addresses, email, signatures, private notes, or claim state beyond the published bounty lifecycle. A digest-only alternative is available by sharing only the snapshot digest off-chain until contributors opt in.

## Local reproduction
From repository root, using Crust 0.1.0, z3-solver 5.5.0, solders 0.29.0:

```
./crust program research/bounty-ledger-registry/bounty_receipt.crust --out-dir /tmp/bounty-registry-build
python3 research/bounty-ledger-registry/replay.py /tmp/bounty-registry-build
python3 research/bounty-ledger-registry/snapshot.py bounties/ledger.json <exact-git-commit> /tmp/public-preview.json
```

Use a clean checkout at the exact ledger commit; the exporter does not independently fetch or authenticate GitHub. Four fictional local accounts replayed with exact account bytes for all four lifecycle values; 184 bytes per receipt, 263 CU per local create-and-record transaction. 14/14 scoped bytecode rules proved in the local compiler model; compiled ELF 1,120 bytes, SHA-256 `9a06ba6e3bcb4a643c3718025d633b8d2e233c3a062e75e7bb7fcbeeb11e72fc`. The proof and replay are not an audit or real-network attestation. `--network both` is a compiler layout selector, not proof of EdgeNet compatibility.

## Next milestone: actual Devnet and EdgeNet
1. Independently rebuild the binary, verify the IDL, audit the write-once semantics, and review which public contributor rows can be durably published. Decide on a designated publisher and a deterministic receipt address strategy before writing real names. Use a root digest checkpoint with per-record verification, or paginate receipts if publication cost becomes significant.
2. Rehearse the exact native program locally with the real snapshot projection but fictional inputs; estimate storage rent using each target cluster's current RPC. For reference, the account data is 184 bytes per row; 155 full receipts would require 28,520 bytes of account data per network, excluding account overhead and the executable. Actual rent and fees are not yet measured.
3. Prepare an unsigned, reviewed testnet deployment manifest for each cluster; independently confirm chain genesis, deployed ELF hash, designated publisher, and sample row readbacks. The project owner provides and controls testnet signing and execution separately. No mainnet deployment or payment integration. No private claims DB access.
4. Provide a read-only verifier comparing both clusters against the same pinned snapshot. Report differences instead of automatically repairing them; publish separate per-chain receipts and explorer links only after finalized confirmation.
