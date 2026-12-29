# Crust Compact Token v1 (local prototype)

This is a Crust transfer model paired with a fixed-width account codec, not
an SPL token replacement or deployable Solana program. It has no minting,
burning, account initialization, delegation, freezing, extensions or CPI.

| Offset | Width | Field |
|---:|---:|---|
| 0 | 4 | CTK1 tag |
| 4 | 1 | version (1) |
| 5 | 3 | reserved zeros |
| 8 | 32 | mint identity |
| 40 | 32 | owner identity |
| 72 | 8 | little-endian u64 balance |
| 80 | 8 | little-endian u64 sender nonce |

88 bytes, 77 fewer than a 165-byte original SPL Token account (~47% less
account data). This does **not** imply a 47% rent saving. With Solders 0.29.0's
local default LiteSVM rent configuration, the account funding difference is
535,920 lamports (1,503,360 vs 2,039,280). That is neither a live quote nor an
execution fee. Pinocchio is a Solana program library, not an account format;
no speed, CU, bytecode size, or compatibility win is claimed.

The fixture uses existing Ed25519 + ML-DSA-44 verification and requires both.
The signed intent binds the identities of both accounts, the mint and owners,
the amount, the sender nonce and the enrolled key epoch. The enrollment
and starting account state must come from a trusted harness. The model
takes a trusted authorization verdict; Lean does not prove the cryptographic
library, wire decoder or integration. The function returns both updated
records or neither; persistence and atomic writes are not implemented.

```sh
PYTHONPATH=. python3 -m unittest discover -s tools/token-lab -v
python3 -m crustcli prove chains/starter/compact_token.crust --out compact-token-receipt.json
python3 -m crustcli verify compact-token-receipt.json
```

Next: implement a native two-account handler and checked CPI boundary; require
owner/writable checks, nonce advancement and rejection without mutation.
Compare identical operations, policy and signature work on the same pinned
runtime with a Pinocchio implementation. Publish encoding vectors for
wallet/indexer adapters; never claim SPL interchange without actual integration.
