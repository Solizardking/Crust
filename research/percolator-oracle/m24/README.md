# M24: price cranks in the real Percolator program, on a private validator

M22 checks a price account. M23 checks who signed it. M24 asks what the pinned Percolator program itself does with such an account: which cranks it takes, which it refuses, and exactly which bytes change.

Everything ran on `127.0.0.1` with made-up prices and a key that existed only during the run. There is no public network, no real money and no live price here.

## Result

| Check | Result |
|---|---|
| Agave 4.5.2 validator (`agave-receipt.json`) | 27 committed transactions: 10 accepted, 17 refused. Error, fee, and all bytes of the market (3,082) and portfolio (9,563) match the model. No other watched account changed. |
| Restart of the same ledger | The 16 watched accounts are the same. One more crank worked. |
| The same transactions in LiteSVM (`receipt.json`) | Same errors, compute units and bytes, all 27. |
| Random cranks in LiteSVM (`receipt.json`) | 36,000, no difference from the model. |
| The M12 and M13 scripts with this ELF | Every recorded value is the same, except the ELF hash. |

`model.py` is a separate Python version of the rules, written from the wrapper's source. It gets the two accounts, the price account, and the slot and time of the validator's clock.

## What the program does with a price

- It takes owner, feed and time from the runtime. A crank that claimed slot 2^64 - 1 gave the same kind of result as an honest one.
- An accepted price sets the target, the publish time and the last good slot. It is copied to the market's settings. Without open positions the effective price follows at once.
- A failed crank changes nothing and costs the 5,000 lamport fee.
- The same price again only moves the market's time, at most 4 slots for each crank. A market that was left alone needs several cranks to catch up.

## Where it differs from the Crust gate of M22

Whenever the gate accepted a price for these random accounts, the wrapper recorded the same price and time. The other direction does not hold:

| | Crust gate (M22) | Percolator wrapper |
|---|---|---|
| Address of the price account | one fixed address | any account of the receiver with the right feed |
| Exponent | only -8 | -18 to 18 |
| Price | up to 10^12 before scaling | up to 10^12 after scaling |
| Length and last byte | exactly 134 bytes, zero at the end | 134 or more, not checked |
| The same update again | refused | accepted, but not as a new price |
| An old price, more than 60 slots after the last new one | refused | **accepted, and the market goes on with its own average** |

The last row matters for operation. For this market (`hybrid_soft_stale_slots` is 60, about 24 seconds) a stopped feed does not stop cranks. The stored price and its time stay the same, so a reader must check `last_good_oracle_slot` and must not take a successful crank as a sign of a fresh price. This is the wrapper's documented design. M23 saw the sponsored feed 35 seconds old, so this state would be common with that feed.

## The ELF

M12 to M17 used an ELF with SHA-256 `6afacade…`. Two of its dependencies came from local folders, and the hash depends on where those folders are. Nobody else can rebuild it from the public sources alone.

M24 uses the pinned commit exactly as its `Cargo.lock` says. Two builds in different folders, with separate downloads, gave the same file:

```
f6316ec6b4d5c1d57c7ac109aaf49be33fd56539bf02d6ed5be21be528345a8c  percolator_prog.so (1,456,680 bytes)
```

Older receipts stay as they are. This says nothing about programs that are deployed on a public network.

## Run it

Linux x86-64, Python 3.13, `solders` 0.29.0, `cargo-build-sbf` 4.6.0, platform tools v1.52, and [Agave 4.5.2](https://github.com/anza-xyz/agave/releases/tag/v4.5.2) from its release archive.

```sh
PYTHONPATH=. python -m unittest discover -s research/percolator-oracle/m24 -p "test_*.py"     # reads the receipts, needs no ELF
```

```sh
git clone https://github.com/aeyakovenko/percolator-prog.git wrapper && cd wrapper
git checkout --detach 121d73ae4320e5539832b96e4b8eb1d0f6c7965d
cargo build-sbf --tools-version v1.52 --arch v0 -- --locked
```

```sh
cd research/percolator-oracle/m24
PYTHONPATH=../../.. python local_run.py --validator PATH/TO/solana-test-validator --elf PATH/TO/percolator_prog.so --output NEW/FOLDER
PYTHONPATH=../../.. python compare.py PATH/TO/percolator_prog.so NEW/FOLDER/agave-receipt.json
```

`layout.json` comes from `market_layout.rs`, an example that is built inside the wrapper's checkout. Use a machine without other validators. The test validator's own faucet listens on all interfaces, not only on `127.0.0.1`, so do not run it on an open network. Keep the ledger folder private.

## What this does not show

- A real price. The price accounts were put into the first block by the test. No receiver program wrote them.
- Markets with open positions, several assets, funding, liquidation, or another configuration. The model refuses to say anything about them.
- That the risk engine is right. The model repeats its price and time rules for an empty market.
- The matcher. No trade ran.
- ARM64. The owner's M17 run was on ARM64 with the older ELF.

No independent review yet. Devnet and mainnet stay **NO-GO**.
