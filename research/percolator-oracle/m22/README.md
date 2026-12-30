# M22: the whole price gate, checked for every input

M21 proved the instructions after the Clock call, for one captured account. M22 proves the complete program, from its first instruction, for every input. It is a local research program. It is not an oracle, it is not connected to Percolator, and nothing here is deployed.

The gate takes two read-only accounts and no instruction data:

1. the sponsored SOL/USD price account `7UVimffxr9ow1uXYxsr4LHAcV58mLzhmwaeKvJ1pjLiE`, owned by the original Pyth receiver;
2. a 16-byte record that the gate itself owns: the tag `CRUSTM22`, then the publish time that was used last.

Identity, ownership and time come from the runtime only. The gate writes no account. If it accepts, its return data is the price with six decimals and the publish time. Nothing here can write a real record yet, so outside a test the gate refuses everything.

## The price account

Sources: `PriceUpdateV2` and `VerificationLevel` in Pyth's [`price_update.rs`](https://github.com/pyth-network/pyth-crosschain/blob/22d153271b63d1fd78a5d25ed8f29487ec7bc62b/target_chains/solana/pyth_solana_receiver_sdk/src/price_update.rs), `PriceFeedMessage` in `pythnet-sdk` 2.3.1, and the receiver's [`lib.rs`](https://github.com/pyth-network/pyth-crosschain/blob/22d153271b63d1fd78a5d25ed8f29487ec7bc62b/target_chains/solana/programs/pyth-solana-receiver/src/lib.rs). The fields and `LEN` are the same at the older revision `a9e0dcd052bf801477ad1f4c00d840caa2077230`, which M18 names.

| Field | Type | Full | Partial | The gate |
|---|---|---|---|---|
| discriminator | 8 bytes | 0 | 0 | must be `22f123639d7ef4cd` |
| write authority | 32 bytes | 8 | 8 | ignored |
| verification variant | u8 | 40 = 1 | 40 = 0 | must be 1 |
| number of signatures | u8 | none | 41 | refused with Partial |
| feed ID | 32 bytes | 41 | 42 | must be SOL/USD `ef0d8b6f…80b56d` |
| price | i64 | 73 | 74 | 100 to 10^12 |
| confidence | u64 | 81 | 82 | at most 10^12 and at most 0.5% of the price |
| exponent | i32 | 89 | 90 | must be -8 |
| publish time | i64 | 93 | 94 | above 0, not in the future, at most 30 seconds old, later than the record |
| previous publish time | i64 | 101 | 102 | ignored |
| average price, its confidence | i64, u64 | 109, 117 | 110, 118 | ignored |
| posted slot | u64 | 125 | 126 | ignored |
| unused byte | | 133 | none | must be 0 |

**Length.** The receiver always allocates `PriceUpdateV2::LEN`, 134 bytes, which is the Partial size. A Full update fills 133. The gate accepts exactly 134 bytes with a zero at the end. That byte is zero in a new account. If a Full update replaces a Partial one, the byte keeps the highest byte of the old posted slot, which is zero below slot 2^56.

**Partial** is refused because its fields sit one byte further on, and because fewer signatures were checked. **Full** is only the receiver's own statement about its check. This gate does not see any signature.

**Scaling.** The price has eight decimals. Dividing by 100 gives six and rounds down. The bounds keep the result between 1 and 10^10.

## Evidence

| Check | Result |
|---|---|
| Proof of the compiled bytes (`proof.json`) | Error code and return data match a separately written answer on all 44 exits. All input bytes, Clock's result and Clock's fields are unconstrained. |
| One change at a time to those bytes | 147 changed programs. 138 give a counterexample. The other 9 change only the compiler's overflow and division checks, which the policy's bounds make unreachable. |
| LiteSVM (`receipt.json`) | 77 named and 4,000 random calls match `reference.py`. No account changed. An accepted call uses 403 units. |
| Agave 4.5.2 bank (`agave-receipt.json`) | The same file. 72 named cases, same errors and same units as LiteSVM. |
| Pyth's SDK 1.1.0 (`sdk-receipt.json`) | 4,073 accounts decoded alike. The gate refuses 12 more, each for a stated reason. |
| `./crust prove receiver_policy.crust` | Lean 4.36.0 accepts both rules of the source. They are about a model with unbounded numbers. |

`reference.py` derives the offsets from the declared types. It does not import the gate, and neither does the answer used in the proof.

Two results are worth knowing:

- The SDK's own age check accepts a publish time in the future. The gate refuses it.
- LiteSVM cannot hold an executable price account, so that case ran only in Agave.

## Run it

Python 3.13, `solders` 0.29.0, `z3-solver` 5.5.0. The results are the same from this branch and with `compiler/` and `verify/` of `5a90d3a2ef8de8114c52ff8b432953680f492bb6`, the revision that M21 names.

```sh
PYTHONPATH=. python -m unittest discover -s research/percolator-oracle/m22 -p "test_*.py"
cd research/percolator-oracle/m22
cargo build --release --locked --manifest-path sdk_reference/Cargo.toml
python sdk_check.py sdk_reference/target/release/m22-sdk-decoder
cd - && PYTHONPATH=. python research/percolator-oracle/m22/agave_replay.py PATH/TO/crust-m4-agave research/percolator-oracle/m22/receipt.json
```

The Agave program is `research/cv14/m4/agave` from pull request 1079, unchanged. Everything ran on Linux x86-64. A run on ARM64 is still open.

## What this does not show

- **Who made the price.** All accounts were put there by the tests. M23 is about the receiver program and its signatures.
- That the runtime lays out accounts and runs syscalls as documented. The proof is about bytes. LiteSVM and Agave are evidence that the bytes mean what the table says. The instruction model is `verify/sbpf.py`.
- A failing Clock in a real runtime. The proof covers it. No runtime here can produce it. A clock before 1970 ran only in LiteSVM.
- The return data in Agave, because its runner does not report it.
- Anything about the Percolator program. It uses its own parser and accepts other feeds and settings. That is M24.

No independent review yet. Devnet and mainnet stay **NO-GO**.
