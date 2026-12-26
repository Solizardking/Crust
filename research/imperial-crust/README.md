# Imperial × Crust independent interface research

Paper-only showcase and draft lanes `IMP-01` through `IMP-05`. This work is independent. It does **not** claim affiliation or partnership with Imperial.

Official documentation was re-read on 2026-12-26. See [SOURCES.md](SOURCES.md). Live Imperial APIs were not called.  <!-- pragma: allowlist secret -->

## What this pack shows

| Lane | Deliverable |
| --- | --- |
| IMP-01 | Documentation and version matrix |
| IMP-02 | Fictional market-record normalization with native Crust checked conversions |
| IMP-03 | Fictional fee and funding display, rounding, and reconciliation |
| IMP-04 | Read-only mock catalog and Crust MCP schema/evidence lookup |
| IMP-05 | Static evidence view and independent replay |

Open the static view at [showcase/index.html](showcase/index.html) after replay.

## Replay

From the repository root, Python 3.10+:

```sh
python3 research/imperial-crust/python/replay.py
python3 research/imperial-crust/python/replay.py --check
python3 -m unittest research.imperial-crust.tests.test_imp -v
python3 tools/mcp_plugin_sync.py
python3 tools/skill_sync.py
```

The unittest module path with a hyphen is awkward; this also works:

```sh
python3 research/imperial-crust/tests/test_imp.py -v
```

## Draft bounties

Lane specs and issue templates are drafts only. Each lane is a proposed candidate of **0.25 SOL only if the owner explicitly funds it** (five lanes = 1.25 SOL total). Nothing here activates a slot or changes [`bounties/ledger.json`](../../bounties/ledger.json). Claims, if a lane is later funded and accepted, go only through https://crust.trade/claim and https://bounty.crust.trade.

One active slot per account. When a lane is published, star/fork may be required prospectively; this draft does not change past bounty terms.

## Guardrails

No keys, tokens, signing, live broker sessions, fund movement, deployment, live API probing, exploit research, or live-gating changes. No personalized trade recommendations.

## License and disclosure

Original pack files are Apache-2.0. See [AI-DISCLOSURE.md](AI-DISCLOSURE.md). The collaboration note is a draft and must not be sent without owner approval.

Verify pins from this directory:

```sh
python3 python/check_sums.py
```
