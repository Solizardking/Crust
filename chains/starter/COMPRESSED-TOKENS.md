# Compressed token accounting (offline model)

Inspired by the [wiki's Light Protocol fixtures](https://github.com/Solizardking/clawd-autoresearch-wiki/blob/23a37506460fea20eade1100575e82f72be83d3e/solana-chat/solana/light_protocol.py) and the [Light documentation](https://docs.lightprotocol.com/). The wiki's Python implementation simulates addresses and instructions. This example does not import those placeholders, trust its quoted costs, or reuse them in a transaction builder.

The same accounting guard applies to units moving into or out of a modeled compressed balance. Lean checks nine obligations, including that accepted moves conserve the modeled total, and false proof verdicts, authority or mint mismatches, overdraws, and destination overflow do not pass. Most rejection examples are concrete fixtures, not a proof of the external verifier. The proof-verdict flag represents an external check, not a substitute for that check.

Run from the repository root with Lean 4.36.0:

```sh
d=$(mktemp -d)
spec=chains/starter/compressed_token_accounting.crust
python3 -m crustcli compile "$spec" --chain solana --out-dir "$d/pkg" --with-compact &&
env -u CRUST_PROVER_URL -u CRUST_PROVER_API_KEY -u CRUST_ARISTOTLE_LIVE \
  python3 -m crustcli prove "$spec" --out "$d/receipt.json" &&
python3 -m crustcli verify "$d/receipt.json"
```

No Light SDK, proof creation or verification, real addresses, compressed accounts, live costs, RPC, signatures, or deployment. Account-state compression is separate from Crust source compaction and sBPF ELF size. A future native integration should use the official SDK and test fixtures, with proof, state, and runtime parity separately reported.
