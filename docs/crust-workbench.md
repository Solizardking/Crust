# Crust workbench: inspect and compact on save

Crust targets friction in the blockchain verification workflow. It does not
replace Rust's systems tooling, Lean's proof language, or Rattle's low-level
verification. Instead it gives the developer one way to inspect a chain model,
read its proof goals, and see where that evidence stops.

| Workflow pain | What this slice does | What it does not do |
| --- | --- | --- |
| Rust types describe program values, but don't by themselves prove domain rules like conservation. | `crust explain` lists the model's proof goals and the behavior it omits. | It does not verify an existing Rust program. |
| Lean proofs can be difficult to interpret outside their model. | Show the chain, the model boundary, and an explicit "no proof run" verdict before invoking Lean. | No new theorem checker or complete replacement for Lean. |
| A proof about a low-level model needs clear scope and a reproducible comparison. | Separate source-size measurements from evidence about runtime or bytecode. | No claim of beating Rattle or validating any sBPF output. |

## Try it on macOS or Linux

From the branch checkout, use Python 3.10 or newer. These three commands use
the standard library only; they do not invoke Lean or contact a network.

```sh
python3 -m crustcli explain chains/examples/solana_transfer.crust
python3 -m crustcli compact chains/examples/solana_transfer.crust > /tmp/solana-transfer.compact.crust
python3 -m crustcli compact chains/examples/solana_transfer.crust --watch
```

Save changes to the source in a separate editor. Watch mode polls every
200 ms and emits one JSON line per changed snapshot. It never overwrites the
source. A partially written file with an invalid token appears as an error
until the next valid save. This is an on-save preview, not a per-keystroke
compiler integration. A successful compact event means lexical equality, not
successful type checking or proof checking.

The compactor removes whitespace and comments, checks exact token equality,
and preserves string literals verbatim, including embedded Lean statements
and proofs. Line and column locations will change. Keep the original for
diagnostics and regenerate any source-bound receipts from the original;
compacted source bytes are not interchangeable with the original bytes.
Original third-party source and notice files should be retained.

## Measure the right thing

```sh
for file in chains/examples/*.crust; do
  printf '%s: ' "$file"
  python3 -m crustcli compact "$file" --json | python3 -c 'import json,sys; r=json.load(sys.stdin); print(r["source_bytes"], "->", r["compact_bytes"], "UTF-8 bytes")'
done
```

Those numbers measure Crust source size only. A comparison with Lean or
Rattle needs equivalent functionality, explicit formatting and library
rules, and separate metrics for source bytes, build time, proof time, and
binary size. Compare only matching targets and proof statements.

## Compile and compact in one command

```sh
python3 -m crustcli compile chains/examples/solana_transfer.crust --chain solana --out-dir build/solana --with-compact
```

Use the target declared by your Crust spec: `solana`, `bitcoin`, `ethereum`,
or `zcash`. The command emits a Lean model, an obligations manifest tied to
the original source, and a separate compact Crust file. It recompiles the
compact form before writing any output and refuses to proceed if the generated
model or obligations change. Compiling the compact copy produces its own
source identity. This is not a proof run.

| Target | Output today | Not accepted as input or emitted |
| --- | --- | --- |
| Solana | Crust spec and Lean model | Arbitrary Rust/Anchor or sBPF program |
| Bitcoin | Crust spec and Lean UTXO model | Arbitrary Bitcoin Script |
| Ethereum | Crust spec and Lean account model | Arbitrary Solidity/Vyper or EVM bytecode |
| Zcash | Crust spec and Lean note model | Arbitrary Script or shielded circuits |

Native targets need separate front ends and target-specific semantics. Start
with a restricted Solana transfer canary and compare the exact output against
an independent runtime before making a deployment or bytecode claim.
