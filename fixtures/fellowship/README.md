# Fellowship proposal fixtures

These files are **PROPOSED** design artifacts. They use fictitious
program names, sizes, commits, and hashes. They are not live quotes,
not deployment receipts, and not funded bounty slots.

| File | Role |
| --- | --- |
| `deployment-quote.local.json` | Deterministic local rent and fee quote from pinned fictitious sizes |
| `network-estimate.labeled.json` | Placeholder for a future network-dependent estimate; not fetched |
| `provenance-manifest.example.json` | Read-only provenance card example; network status `not_deployed` |
| `treasury-reconciliation.example.json` | Read-only budget register example; 50 SOL unverified |
| `status-schema.example.json` | Feature-flagged status and sponsor-cost schema; not the canonical ledger |

Regenerate or check the local quote:

```sh
python3 tools/fellowship_quote.py --check
python3 -m unittest tests.test_fellowship_proposal -v
```

Do not call RPC from these fixtures. Do not treat recoverable deposits
as fees or as available cash.
