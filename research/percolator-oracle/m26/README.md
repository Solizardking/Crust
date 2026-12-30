# M26: the Devnet release, rehearsed on a private cluster

Stacked on M25 ([#1233](https://github.com/Solizardking/Crust/pull/1233)). M26 goes through the whole Devnet release of our Percolator market: deploy, set up, live signed prices, and take down. It does so on a private cluster with Devnet's features and Devnet's copies of Pyth's programs. **Nothing was sent to a public network.** Devnet and mainnet stay **NO-GO**.

## Two things that would have stopped the release

**1. The file of M24 cannot be deployed.** Since slot 528,768,000, Devnet takes new programs only in the sBPF v3 format ([SIMD-0500](https://github.com/solana-foundation/solana-improvement-documents)). M24's file is v0. It ran in M24 because the test put it into the first block. With Devnet's features, the loader refuses it with `InvalidAccountData`. The same commit builds as v3 with newer platform tools:

| | M24 | M26 |
|---|---|---|
| Format | sBPF v0 | **sBPF v3** |
| Platform tools | v1.52 | v1.58 |
| SHA-256 | `f6316ec6…345a8c` | `ac0907b074dc992508bb04e1efafd10f2ef2c84891cddbb385e1908539b7627a` |
| Bytes | 1,456,680 | 1,354,568 |

It is a new program, so it was tested again. Two builds in different folders are equal. It gives the same bytes as M24's model in 36,000 random cranks, and the same results for the 27 transactions of M24's Agave run ([v3-receipt.json](v3-receipt.json)). The build prints one warning, `Invalid syscall code 9`, that nobody has explained yet. Crust's own compiler already makes v3 files.

**2. Devnet has no fresh SOL/USD price.** Its stored price was 15 minutes old in this run, and 13 to 50 minutes old in others, and our market takes 30 seconds. Pyth's own server wants a key. But each mainnet update contains the whole signed message, and Devnet has the same signer set and the same receiver program. So [relay.py](relay.py) can hand on a mainnet price without a key. The programs check the three signatures again. The relay cannot change a price. It can only deliver it late or not at all.

## What the rehearsal does

| Step | Result |
|---|---|
| Deploy M24's v0 file with the loader's own instructions | Refused |
| Deploy the v3 file with the ordinary `solana program deploy` | Accepted, same bytes and authority |
| Create the mint, market and portfolio with signed transactions, nothing in the first block | Accepted |
| Set the feed with Devnet's own old price | Refused with 27, too old |
| Hand on the older message from M23 | Signatures pass, and the price stays as it was |
| Hand on a live price, set the feed, open an empty portfolio, crank | Accepted, every byte as in the model |
| Hand on the same message with one changed bit | Refused with 7800, no such signer |
| Crank inside 60 slots when that price is too old | Refused with 27 |
| Crank after 60 slots with the same old price | **Accepted**, see below |
| Hand on the next live price and crank | Accepted, the market takes the new price |
| Close the program and crank | Refused |

[rehearsal.json](rehearsal.json) holds the 28 transactions and both signed prices. `test_m26.py` checks their signatures again without a network.

## An open problem: the market does not stop without fresh prices

The market refuses an old price only for 60 slots after the last new one. That was meant as about 24 seconds, but Devnet made 4.2 slots a second when we looked, so it is about 14. **After that it accepts a crank with an old price and moves on its own average.** The mainnet feed changes about once a minute. So with this relay alone, the market would use its own average for most of each minute. A crank that succeeds says nothing about a fresh price.

The rule of M22 is not in this program. Before a market goes live, the owner has to choose: another setting for the 60 slots, a faster price (Pyth Pro or a Hermes key), or a program in front that enforces M22's rule.

## Cost, in test SOL

The program account needs 3.488 at Devnet's rent of December 30. The market, portfolio and mint need about 0.034. Deploying cost 0.0068 in fees here. [devnet-manifest.json](devnet-manifest.json) has all gates, and [RUNBOOK.md](RUNBOOK.md) has the steps for the owner. [SHA256SUMS](SHA256SUMS) covers the program file and the results.

## Run it

`solders` 0.29.0, `pycryptodome` 3.23.0, Agave 4.5.2, Python 3.13.

```sh
python -m unittest research/percolator-oracle/m26/test_m26.py            # no network
```

```sh
cd research/percolator-oracle/m26
PYTHONPATH=../../..:../../../sdk/python python compare.py V3.so
python rehearse.py --tools FOLDER/WITH/agave-4.5.2 --elf V3.so --old-elf V0.so --output NEW/FOLDER
```

The rehearsal reads Devnet and mainnet through their public servers, a few requests a minute. Its keys are made for the run and deleted at the end. The faucet of the test validator listens on all interfaces, so use a closed network.

## What this does not show

- Devnet itself. The private cluster has its features and Pyth programs, not its load, fees or other users.
- Positions, funding, settlement, liquidation or several assets. The portfolio is empty.
- That the price is right, or that Pyth keeps this signer set. One address can change these programs, and on Devnet it is another address than on mainnet.
- ARM64. Everything ran on x86-64.

No independent review yet.
