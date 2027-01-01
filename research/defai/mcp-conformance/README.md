# DEFAI-06: Read-Only DeFAI MCP Contracts & Independent Conformance

- **Tracking Issue**: [Solizardking/Crust#816](https://github.com/Solizardking/Crust/issues/816) (Round 1 Proposal [#810](https://github.com/Solizardking/Crust/pull/810), building on [#343](https://github.com/Solizardking/Crust/pull/343))
- **Contract Version**: `crust-defai-farm-preview/v2` + `crust-defai-provenance/v1`
- **Scope**: Research-only, strictly read-only, offline local fixtures. **Zero** order placement, strategies, credentials, wallet access, live RPC calls, signing, or broadcasting.

## 1. What Was Expanded (on top of `#343`)

1. **Closed Read-Only Tool Contracts (`studio/farm_preview.py`, `schemas/tool-contracts.schema.json`)**:
   - All four `crust_farm_*` tools (`crust_farm_discover`, `crust_farm_permissions`, `crust_farm_evidence`, `crust_farm_simulate`) preserve backward compatibility with `#343` while adding strict optional `cluster` (`local_fixture` | `documentation_only`), `as_of_utc` (pinned ISO-8601 UTC clock), and `fixture_id` (allowlisted local fixture key) inputs.
   - `schemas/tool-contracts.schema.json` mirrors all four runtime `inputSchema` and `annotations` definitions 1:1 (verified automatically by both `tests/test_defai_mcp_conformance.py` and `independent_runner.py`).
   - All unknown fields, forbidden operations (`order`, `sign`, `wallet`, `rpc_url`, `strategy`, etc.), unknown providers, and unknown/live clusters (`mainnet-beta`, `devnet`, etc.) fail closed with typed `FarmPreviewError` codes (`UNKNOWN_PROVIDER`, `UNKNOWN_CLUSTER`, `FORBIDDEN_OPERATION`, `UNKNOWN_FIXTURE`, `INVALID_SYNTHETIC_AMOUNT`, etc.).
2. **Machine-Checkable Provenance Cards (`crust-defai-provenance/v1`)**:
   - Every tool response attaches a 12-field `provenance` card: `contract`, `source`, `provider`, `cluster`, `captured_at_utc`, `as_of_utc`, `max_age_seconds`, `freshness`, `evidence_sha256`, `proof_status`, `live_network_called: false`, and `scope_limitations`.
   - **Hash Scope**: `evidence_sha256` verifies local curated metadata/index JSON or local synthetic fixture payload strings — **not** fetched upstream documentation web pages or live on-chain bytes.
   - **Distinct Freshness Behavior**:
     - **Documentation / metadata mode** (`crust_farm_discover`, `crust_farm_permissions`, and `crust_farm_evidence` without `fixture_id`): `freshness` is advisory (`fresh` | `stale` | `clock_skew` | `unknown` against `PINNED_DOCS_CAPTURED_UTC = 2026-12-27T00:00:00Z`, 86400s window) while keeping static curated documentation readable for `#343` backward compatibility.
     - **Local fixture conformance mode** (`crust_farm_evidence` with `fixture_id`): **fails closed** on stale data (`status="refused_stale"`, `error_code="STALE_EVIDENCE"`, `evidence=[]`) and clock skew (`status="refused_clock_skew"`, `error_code="CLOCK_SKEW"`, `evidence=[]`), never presenting expired or future-dated fixture evidence as current.
   - Missing or unverifiable fields explicitly report `"unknown"` — never fabricated and never inherited from previous calls (verified by cross-call isolation tests).
3. **Deterministic Local Fixture Matrix (`fixtures/local_fixtures.json`)**:
   - Pinned reference clock: `2026-12-28T00:00:00Z`, TTL `86400`s.
   - Covers: fresh fixtures (`fresh_raydium`, `fresh_orca`), exact 24h cutoff (`exact_cutoff_raydium`), stale data (`stale_raydium` → `STALE_EVIDENCE`), clock behind capture time (`clock_skew_orca` → `CLOCK_SKEW`), missing evidence (`missing_evidence_raydium` → `MISSING_EVIDENCE` + `"unknown"` provenance), tampered evidence (`altered_evidence_orca` → `ALTERED_EVIDENCE`), and offline failure (`offline_provider_raydium` → `OFFLINE_FAILURE`).
4. **Independent Zero-Import Conformance Runner (`independent_runner.py` + `stdio_bridge.py`)**:
   - `independent_runner.py` imports **zero** modules from `studio.*` or `crustcli.*` (Python stdlib only).
   - Communicates exclusively over line-delimited JSON-RPC 2.0 stdio with `stdio_bridge.py`.
   - Includes **4 intentional broken negative-control servers** (`stale_as_fresh`, `silent_unknown_provider`, `fabricated_missing_hash`, `state_leak`) and asserts every broken server is caught and rejected.

## 2. Reproducible Verification Commands

Tested on Python 3.12 (stdlib only; zero third-party packages required):

```bash
# 1. Run backward-compatibility + DEFAI-06 unit & conformance tests
python -m unittest tests/test_farm_preview.py tests/test_defai_mcp_conformance.py -v

# 2. Run independent stdio conformance runner + 4 broken-server negative controls
python research/defai/mcp-conformance/independent_runner.py --with-negative-controls
```

## 3. Pass / Fail / Not-Run Summary

| Check | Status | Notes |
| --- | --- | --- |
| `tests/test_farm_preview.py` (3 original `#343` tests) | **PASS** | 100% backward compatible |
| `tests/test_defai_mcp_conformance.py` (8 DEFAI-06 tests) | **PASS** | Contracts + 1:1 schema parity, provenance, docs vs. fixture freshness, stale, clock skew, missing/altered, offline, cross-call isolation |
| `independent_runner.py` target server (12 stdio checks) | **PASS** | Zero `studio` imports, includes exact runtime-to-schema parity |
| `independent_runner.py` negative controls (4 broken servers) | **PASS** | All 4 broken servers caught |
| Live Devnet / Mainnet RPC calls | **NOT RUN** | Explicitly out of scope (offline local fixtures only) |
| Order placement / signing / wallet credentials | **NOT RUN** | Explicitly forbidden by DEFAI-06 scope |

## 4. Pinned Evidence Hashes (`SHA256SUMS`)

| File | SHA-256 |
| --- | --- |
| `schemas/tool-contracts.schema.json` | `f5b3427ca31bbaf880ade9d01c60209762b4e4819cbd25158bbc8d9458c84f95` |
| `fixtures/local_fixtures.json` | `7f202132698b7edd9d2c895395611044a1a5f4d7d1df6485568484197cdb97e3` |
| `stdio_bridge.py` | `d4470424f64693c6e2e857c2def8af48704f316fba742ed4ece40cf6cb6fe3cd` |
| `independent_runner.py` | `5a20fc6d19fad6c33679a1f1b0ecdbe6ec7ffb87b52a8495c8d233fc460619b9` |

## 5. Scope, Limitations & AI Disclosure

- **Limitations**: All fixtures are synthetic local snapshots. This package does not verify live Raydium/Orca pool state, APY/TVL, account permissions, or on-chain program security. Hosted MCP infrastructure is untouched.
- **License**: Apache-2.0 (`SPDX-License-Identifier: Apache-2.0`).
- **AI Assistance Disclosure**: AI coding assistance was used to draft schemas, fixtures, implementation, and tests; all code, hashes, and test outputs were reviewed and verified locally before submission.
