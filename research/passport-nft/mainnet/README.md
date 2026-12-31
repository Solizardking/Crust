# One card on Mainnet

**Nothing is on Mainnet yet.** This is a page for the owner. It runs on their own computer, and the public site doesn't have it.

It mints "Debit check, exact bytes in Lean", the same card that is [on Devnet](../README.md), into the wallet that signs.

## Mint it

You need Git, Python 3.10 or newer, and a browser with your wallet. In the folder of this repository:

```bash
python3 scripts/passport_mainnet.py --wallet YOUR_ADDRESS
```

The page shows the name, the wallet, the metadata and the cost. Press the button, compare the details with what your wallet shows, and sign. The receipt is written to `crust-passport-mainnet.json` in your home folder.

The cost was 0.00240095 SOL on 2026-12-31: 0.0015 for Metaplex, 0.00089095 for storage and 0.00001 for the network.

## What it refuses

- Any wallet but the one you named, and any transaction but the one it showed you. If the wallet adds something, such as a priority fee, nothing is sent.
- A cost above 0.003 SOL.
- A second mint. The receipt is saved before the transaction goes out. If the network's answer is lost, load the page again and it finds out.
- A network that isn't Mainnet, a Core program that differs from the tested one, or card files on crust.trade that have changed.
- Requests from any other site or computer.

It has no key. Your wallet signs, and a throwaway key in the page signs once for the card's new address.

## What was tested

`rehearsal.py` drives the page in Chromium with a stand-in wallet and the real Core program in a local VM: 3 mints and 9 refusals. `tests/test_passport_mainnet.py` checks the bytes against the Devnet mint and the locks above. Mainnet accepted the same mint in an unsigned simulation.

Not tested: Backpack itself, macOS, and a signed Mainnet transaction. The page asks one public server, so its answers are a reading and not a proof of consensus.

The card isn't locked. Its minter can still change its name and the file it points to.
