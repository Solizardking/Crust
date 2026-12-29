# IMP-08 · Crust Pairs Bot read-only prototype

[Issue #1018](https://github.com/Solizardking/Crust/issues/1018), activated
in https://github.com/Solizardking/Crust/issues/1018#issuecomment-8168648942.
A local, read-only, searchable catalog of **original fictional** market
pairs with pair labels, educational cards, provenance, and evidence
links. Independent research; no Imperial affiliation.

## What it does

- `pairs.json` — 8 fictional pairs across fictional CPMM, CLMM,
  Whirlpool-style, and DLMM-style venues. Labels, fees, spacing, and
  decimals are invented for education; they are not live markets,
  prices, or recommendations.
- `pairs.crust` — native checked helpers (card checksum, fee ppm,
  fee tier, card validity), verified through the repository
  interpreter and generated-Python backend.
- `catalog.py` — deterministic substring search, venue filter, and
  educational card rendering. Every card carries the disclaimer:
  "Fictional educational card. Not a live market, quote, or
  recommendation."
- `bot.py` — terminal prototype with exactly three commands:
  `list`, `search <text>`, `card <LABEL>`. There is deliberately no
  command that trades, signs, connects a wallet, or touches the
  network; unknown commands are refused.

Provenance and evidence links are recorded in `pairs.json`: the merged
LIB-03 metadata catalog and the official Raydium, Orca, and Meteora
documentation pages it pinned. Venue codes follow the LIB-03 catalog.

## Reproduce offline

From the repository root, Python 3.10+ and the standard library only.
No downloads, accounts, credentials, RPC, or network.

    python3 -m compiler check research/imp08/pairs.crust
    python3 -m unittest -v research.imp08.test_imp08
    python3 -m research.imp08.replay
    python3 -m research.imp08.bot list
    python3 -m research.imp08.bot search alpha
    python3 -m research.imp08.bot card ALPHA/BETA

Base commit: `51cc5d198bd567d684ab4f23488f94421ef79a0d`. The replay
prints the deterministic receipt in `receipt.json`: every card with
checksum, fixed search results, and the unknown-pair negative control.

## Limitations

- Fictional catalog only. Nothing here is a live pair, price, quote,
  recommendation, or trading signal, and the fee/spacing values must
  not be used to build transactions.
- Search is plain deterministic substring matching over 8 local
  records; it is a prototype interface, not an indexer.
- No execution, wallet or credential handling, signing, deployment,
  exploitation, or funds.

## AI disclosure

Muse (AI assistant) drafted and built this package for
@tabitha45567-lgtm, including the catalog, Crust module, bot, tests,
and this README, and disclosed AI use in the activation request and
confirmation. Human maintainer review is requested; no separate human
review is claimed.
