# Four offline Crust starters

| File | Scope | Local Lean obligations |
|---|---|---:|
| `spl_transfer.crust` | SPL-style transfer checks: signer, same mint, funds, destination headroom | 5 |
| `eth_owned_counter.crust` | Owner-gated counter with a no-change failure branch | 3 |
| `bitcoin_payment.crust` | One-input payment shape with payment, change, and fee | 3 |
| `sapling_policy.crust` | Fee/value arithmetic and an abstract preverified-proof and spent-note gate | 4 |

These are model-level examples, not the SPL Token implementation, EVM
bytecode, a serialized Bitcoin transaction, or a Sapling proof or transaction.
The Zcash example does not handle real notes, nullifiers, keys, or ciphertext.
The Bitcoin fixture uses synthetic identifiers and an abstract script verdict.
The Ethereum example represents addresses as toy numeric IDs. The SPL-style
example does not cover delegates, token extensions, or account serialization.

From the repository root, with Lean 4.36.0:

```sh
d=$(mktemp -d)
for pair in spl_transfer:solana eth_owned_counter:ethereum bitcoin_payment:bitcoin sapling_policy:zcash; do
  f=${pair%:*}
  c=${pair#*:}
  python3 -m crustcli compile "chains/starter/$f.crust" --chain "$c" --out-dir "$d/$f" --with-compact &&
  env -u CRUST_PROVER_URL -u CRUST_PROVER_API_KEY -u CRUST_ARISTOTLE_LIVE \
    python3 -m crustcli prove "chains/starter/$f.crust" --out "$d/$f.json" &&
  python3 -m crustcli verify "$d/$f.json" || break
done
```

Run proofs only on trusted source. No wallet, signing, RPC call, or deployment
is required to reproduce the model results.
