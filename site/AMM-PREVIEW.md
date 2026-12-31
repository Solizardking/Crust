# Crust AMM Research Preview (`amm.crust.trade`)

Read-only proof-aware AMM research console served on isolated host `amm.crust.trade` (and `crust.trade/amm` fallback).

## Scope and safety invariants
- **Read-only static surface**: `studio/gateway.py` serves only the strict `AMM_FILES` allowlist on `amm.crust.trade`.
- **POST refused**: `studio/__main__.py` returns `404` for every `POST` route on `site == "amm"`.
- **No wallet / no RPC / no funds**: CSP enforces `connect-src 'self'` and `form-action 'none'`.
- **Honest evidence lanes**: `site/amm-evidence.json` is deterministically generated and validated by `scripts/generate_amm_evidence.py` with exact 40-hex commit URLs, 64-hex SHA-256 digests, `deployed: false`, `independent_review: false`, `devnet_qualified: false`, and `mainnet_ready: false`.

## Evidence integrity boundary
- The browser fetches raw JSON bytes, computes SHA-256 with Web Crypto, and compares against the independently pinned digest in `site/amm.js` **before** parsing or rendering. The manifest digest provided by the JSON is not the browser trust anchor.
- Malformed or unexpected schemas, unavailable Web Crypto, missing evidence, or any byte change (including a recomputed embedded manifest) clear all evidence metrics and prevent a success badge. The local fictional quote sandbox remains usable.
- The generator refuses to write or check data whose raw digest differs from the browser pin; it never updates that pin automatically. All writes also require valid pinned local Git source blobs. For an intentional snapshot update, verify its cited Git objects and displayed receipt fields, review all remaining claims, then explicitly update the browser pin and JSON together. `--verify-sources` requires local objects for the referenced commit pins; it does not fetch, and missing objects fail the check.
- This verifies integrity against a mismatched or modified response, not authorship, deployment, live source authentication, or independent proof. The browser must still trust the delivered application code.

## Run locally
```sh
python3 -B -m studio --host 127.0.0.1 --port 18042 --public --site amm
```

## Verify locally
```sh
python3 scripts/generate_amm_evidence.py --check
# Release review on a checkout containing all cited refs:
python3 scripts/generate_amm_evidence.py --check --verify-sources
python3 -B -m unittest tests.test_amm_preview tests.test_crust_trade.HostRoutingTests tests.test_crust_trade.SiteFileTests.test_local_links_resolve
```
