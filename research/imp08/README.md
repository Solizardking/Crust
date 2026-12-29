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

Provenance and evidence links are recorded in `pairs.json`, pinned to
exact source revisions with license evidence, not mutable documentation
URLs alone: the merged LIB-03 catalog at Crust
`51cc5d198bd567d684ab4f23488f94421ef79a0d` (Apache-2.0 open-source part
per LICENSING.md; GitHub API reports NOASSERTION repo-wide),
`raydium-io/raydium-docs-v1` at
`8d93a0cff56e46b079729c023c9a9ce201c03e15` (MIT), `orca-so/whirlpools`
at `044d08286c12eff1948b78f8cb692bb9e05ebdcd` (GitHub API NOASSERTION;
link-only, no license claim), and `MeteoraAg/docs` at
`469a2e84fc119912402f4ca872389cbe0faadad4` (no license detected;
link-only, no license claim). Venue codes follow the LIB-03 catalog.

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
