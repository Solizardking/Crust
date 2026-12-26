# Imperial × Crust independent interface research

Paper-only showcase and funded lanes `IMP-01` through `IMP-05`. This work is independent. It does **not** claim affiliation or partnership with Imperial.

Official documentation was re-read on 2026-12-26. See [SOURCES.md](SOURCES.md). Live Imperial APIs were not called.  <!-- pragma: allowlist secret -->

## What this pack shows

| Lane | Deliverable |
| --- | --- |
| IMP-01 | Documentation and version matrix |
| IMP-02 | Fictional market-record normalization with native Crust checked conversions |
| IMP-03 | Fictional fee and funding display, rounding, and reconciliation |
| IMP-04 | Read-only mock catalog and Crust MCP schema/evidence lookup, including the shared `crust-perps-accounting-record/v1` schema |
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

## Funded bounties

Each of `IMP-01` … `IMP-05` is funded in [`bounties/ledger.json`](../../bounties/ledger.json) at **0.25 SOL** (five lanes = 1.25 SOL total). The slots are open for activation and unpaid. A commitment is not escrow and not a payment. Dedicated GitHub bounty issues are not opened yet; the ledger currently links merged research PR [#724](https://github.com/Solizardking/Crust/pull/724) as the tracking thread. Claims go only through https://crust.trade/claim and https://bounty.crust.trade.

One active slot per account. Prospective star/fork requirement on `Solizardking/Crust` when these newly published lanes are activated. Existing funded tracks and past payouts/terms are unchanged.

## Guardrails

No keys, tokens, signing, live broker sessions, fund movement, deployment, live API probing, exploit research, or live-gating changes. No personalized trade recommendations.

## License and disclosure

Original pack files are Apache-2.0. See [AI-DISCLOSURE.md](AI-DISCLOSURE.md). The collaboration note is a draft and must not be sent without owner approval.

Verify pins from this directory:

```sh
python3 python/check_sums.py
```
