# One receipt for the AMM, the validator and the market

[`receipt.json`](receipt.json) puts three results into one file that anybody can check again:

- **AMM:** the 105 frozen calls and 395 random ones, with the [faster program](../../benchmarks/amm-arena/fast/README.md), as Agave 4.5.2's bank, Crust's own bank and LiteSVM each ran them. Every call has its error, pool, log and compute units.
- **Validator:** Crust's bank is the one of [#1253](https://github.com/Solizardking/Crust/pull/1253). It has to agree with Agave on every call.
- **Market:** the 12 trades, reductions and cranks of the private rehearsal of [#1255](https://github.com/Solizardking/Crust/pull/1255), with the age of the price that was in force.

**A correct receipt is not a safe product.** The pools are made up and the market is a private test. No Crust validator votes, and Devnet and mainnet stay NO-GO.

## Two checks that share no code

| | [`check.py`](check.py) | [`LinkedReceipt.lean`](LinkedReceipt.lean) |
|---|---|---|
| AMM | the integer model of the benchmark | the specification that the path theorems are about |
| Price rule | worked out from the two times | the same, with a proof that an accepted call had a price within the limit |
| Files | SHA-256 of the program, specification and theorems | its own SHA-256 |
| Result | no difference | no difference |

Both take only one way to write the file. Unknown, missing or repeated fields, numbers in another form and unknown runtimes are refused. The receipt says nothing about its own status, because each check works that out. 30 changed receipts are tests, and both checks refuse all 30.

`check.py` reports the path theorems as `not_run` unless you give it Lean. Then they are `proved`, `refuted` or `unknown`.

## Run it

```bash
PYTHONPATH=. python3 research/linked-receipt/check.py
```

```bash
PYTHONPATH=. python3 research/linked-receipt/check.py --lean "$(command -v lean)"
```

```bash
mkdir -p /tmp/lean && lean -o /tmp/lean/ArenaFast.olean native/ArenaFast.lean && LEAN_PATH=/tmp/lean lean --run research/linked-receipt/LinkedReceipt.lean . research/linked-receipt/receipt.json
```

```bash
PYTHONPATH=. python3 -m unittest tests.test_linked_receipt
```

[`make.py`](make.py) runs the three runtimes and writes a new receipt. Two runs gave the same bytes. It needs checkouts of #1253 and #1255, solders 0.29.0 and the Agave program from `research/cv17/agave`.

[`preview.html`](preview.html) shows the receipt. [`page.py`](page.py) writes it and refuses to when the receipt does not hold. It has no script, no request, no wallet and no button, and it is not deployed.

## What it does not show

- Lean's part runs in Lean's interpreter. Only the theorems themselves go through its kernel.
- The market calls come from a recorded run. The receipt checks its rule against the recorded times, and does not run the market again.
- No signatures, no network, no whole block and no consensus.
- Nobody else has reviewed it, and it was not run on ARM64.
