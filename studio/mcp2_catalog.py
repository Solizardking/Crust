"""Versioned MCP 2.0 capability manifest, bounded stack status & ecosystem discovery.

All tools here are strictly read-only. They never accept caller-supplied URLs,
filesystem paths, shell commands, or arbitrary source/code to execute.
External observations use fixed HTTPS allowlisted origins, refuse redirects,
cap response size and timeout, and treat stale/unknown data as non-fresh.
"""
from __future__ import annotations

from datetime import datetime, timezone
import hashlib
import json
from pathlib import Path
import time
import urllib.error
import urllib.request

ROOT = Path(__file__).resolve().parents[1]
BASE_MAIN_PIN = "31c35699e5093505beaadfaff3e763d7faff19b1"
MAX_FETCH_BYTES = 256_000
FETCH_TIMEOUT_SEC = 5
STALE_GUARD_SECONDS = 30
CACHE_TTL_SECONDS = 15

ALLOWED_ORIGINS = frozenset({
    "https://crust.trade",
    "https://studio.crust.trade",
    "https://observer.crust.trade",
    "https://percolator.crust.trade",
    "https://amm.crust.trade",
    "https://benchmarks.crust.trade",
    "https://launch.crust.trade",
    "https://bounty.crust.trade",
})

VALID_STATUSES = frozenset({
    "deployed",
    "local_only",
    "draft",
    "unsupported",
    "degraded",
    "not_checked",
})

VALID_CATEGORIES = frozenset({
    "compiler",
    "verification",
    "markets",
    "chain_evidence",
    "ecosystem",
    "discovery",
})

# Pinned repository evidence files (server-owned paths only).
REPO_ARTIFACTS = {
    "program-proofs": "verify/receipts/program-proofs.json",
    "finance-proofs": "verify/receipts/finance-proofs.json",
    "cv17-receipt": "research/cv17/receipt.json",
    "cv17-state-integration": "research/cv17/state-integration-receipt.json",
    "amm-pool": "site/amm-pool.json",
    "amm-evidence": "site/amm-evidence.json",
}

ECOSYSTEM_COMPONENTS = {
    "sdk": {
        "component": "sdk",
        "title": "Crust Python & TypeScript SDK",
        "status": "deployed",
        "source_pr": "#1295 (merged)",
        "cluster": "devnet / local",
        "scope": "Typed client helpers, address validation, and read-only evidence wrappers.",
        "caveats": ["No custody or automatic signing; callers control their own wallets."],
    },
    "proof-studio": {
        "component": "proof-studio",
        "title": "Crust Proof Studio",
        "status": "deployed",
        "source_pr": "#1304 (merged)",
        "cluster": "local / hosted studio.crust.trade",
        "scope": "Committed .crust starter templates, compile/check/replay, and pinned Lean scope.",
        "caveats": ["Model proofs are not automatically compiled-ELF equivalence proofs."],
    },
    "agent-kit": {
        "component": "agent-kit",
        "title": "Crust Agent Kit (M0/M2 research)",
        "status": "local_only",
        "source_pr": "#1282 / #1288 (research)",
        "cluster": "local",
        "scope": "Solana-native agent kit combining Lean and .crust constitution models.",
        "caveats": ["Research prototype; local CLI only, not a hosted signing agent."],
    },
    "crust-das": {
        "component": "crust-das",
        "title": "crustDAS (SPL Token & Token-2022 vertical slice)",
        "status": "draft",
        "source_pr": "#1370 (draft, owner-signed c616e475)",
        "cluster": "local offline",
        "scope": "Offline SPL Token and Token-2022 mints/accounts; 17 tests and 14 Lean theorems.",
        "caveats": [
            "Draft PR only; not merged or deployed.",
            "Metaplex Token Metadata/Core and Bubblegum are not yet included.",
        ],
    },
    "privacy-rings": {
        "component": "privacy-rings",
        "title": "Crust Privacy Rings (reference model)",
        "status": "draft",
        "source_pr": "#1371 (draft, owner-signed 316eb689)",
        "cluster": "local offline",
        "scope": "Scoped asset membership, bounded balance threshold, policy authorization; 18 tests and 12 Lean theorems.",
        "caveats": [
            "Draft PR only; not merged or deployed.",
            "Non-ZK reference model only — privacy hashes are NOT zero-knowledge proofs.",
        ],
    },
    "defai-connect": {
        "component": "defai-connect",
        "title": "DeFAI CONNECT (C0/C1 unsigned action plans)",
        "status": "draft",
        "source_pr": "#1373 (draft, owner-signed 557a1e28)",
        "cluster": "local offline",
        "scope": "Read-only asset/stake discovery, DEFAI-01/02/04/05 checks, unsigned action plan previews; 22 tests and 11 Lean theorems.",
        "caveats": [
            "Draft PR only; not merged or deployed.",
            "Produces unsigned action previews only — never builds, signs, or broadcasts transactions.",
            "Oracle M30 attachment is REFERENCE_ONLY.",
        ],
    },
    "pq-verifier": {
        "component": "pq-verifier",
        "title": "Post-Quantum Verifier Gates",
        "status": "local_only",
        "source_pr": "main (verify/pq_gate.py, verify/pq_registry_gate.py)",
        "cluster": "local",
        "scope": "Local verification gate checks for post-quantum registry receipts.",
        "caveats": ["Local receipt verification only; not an on-chain mainnet verifier deployment."],
    },
    "firecrust": {
        "component": "firecrust",
        "title": "Firecrust / Crust Crawler Evidence",
        "status": "draft",
        "source_pr": "#1337 (merged hardening) / #1345 (draft F4 offline journal)",
        "cluster": "local offline",
        "scope": "Read-only crawler evidence discovery.",
        "caveats": [
            "Public arbitrary URL crawl/extract is disabled pending separate SSRF and resource review.",
        ],
    },
    "lean-indexer": {
        "component": "lean-indexer",
        "title": "Crust Lean Indexer (I0-I2 vertical slice)",
        "status": "draft",
        "source_pr": "#1378 (M0 draft) / MCP 2.0 I0-I2 stack",
        "cluster": "local offline",
        "scope": "Offline block/transaction index over pinned CV-STATE-01 68-block fixture (162 included txs, 6 excluded simulations).",
        "caveats": [
            "Index Merkle root is NOT Solana consensus.",
            "CV-STATE-01 capture used confirmed commitment and omitted previousBlockhash (labeled confirmed-local).",
        ],
    },
    "launchpad": {
        "component": "launchpad",
        "title": "Crust Launchpad (Devnet test fair-launch)",
        "status": "deployed",
        "source_pr": "#1271 (merged)",
        "cluster": "devnet (mainnet NO-GO)",
        "scope": "Devnet test-only fair-launch discovery and research .crust artifacts.",
        "caveats": ["Devnet test tokens only; mainnet is NO-GO; no signing or custody."],
    },
}

CAPABILITY_CATALOG = [
    {
        "id": "compiler-sbpf",
        "category": "compiler",
        "status": "deployed",
        "cluster": "hosted / local",
        "source_pin": f"main@{BASE_MAIN_PIN[:8]}",
        "tools": ["crust_targets", "crust_example", "crust_check", "crust_compile", "crust_compiler_info", "crust_compute_profile"],
        "notes": "Bounded .crust syntax/type check and sBPF compilation (16,384 char cap).",
    },
    {
        "id": "formal-verification",
        "category": "verification",
        "status": "local_only",
        "cluster": "local / Proof Studio (#1304)",
        "source_pin": f"main@{BASE_MAIN_PIN[:8]}",
        "tools": ["crust_devnet_programs", "crust_devnet_compare", "crust_benchmarks"],
        "notes": "Committed Z3 sBPF receipts and pinned Lean theorem sources; abstract model proof != compiled ELF proof.",
    },
    {
        "id": "markets-devnet",
        "category": "markets",
        "status": "deployed",
        "cluster": "devnet (mainnet NO-GO)",
        "source_pin": f"main@{BASE_MAIN_PIN[:8]} (#1320, #1331)",
        "tools": ["crust_market_overview", "crust_oracle_status", "crust_amm_pool", "crust_amm_quote", "crust_amm_build"],
        "notes": "Devnet SOL/USD test market with 30s freshness guard and Devnet AMM test tokens. Existing unsigned Devnet build preserved; no new transaction capability.",
    },
    {
        "id": "chain-and-stake-evidence",
        "category": "chain_evidence",
        "status": "draft",
        "cluster": "observer / local replay",
        "source_pin": "main + drafts #1374/#1376/#1378",
        "tools": ["crust_observer_status", "crust_validator_capabilities", "crust_epoch_stakes_evidence"],
        "notes": "RPC observations are NOT Solana consensus. Observer currently degraded/stalled upstream (HTTP 402 at last check). Voting is NO-GO.",
    },
    {
        "id": "ecosystem-discovery",
        "category": "ecosystem",
        "status": "deployed",
        "cluster": "mixed (see per-component status)",
        "source_pin": f"main@{BASE_MAIN_PIN[:8]} + signed drafts #1370/#1371/#1373",
        "tools": ["crust_capabilities", "crust_stack_status", "crust_ecosystem_discovery", "crust_launchpad_status", "crust_developer_leaderboard"],
        "notes": "Unified read-only discovery with explicit deployed/local_only/draft/degraded labels.",
    },
    {
        "id": "research-and-bounties",
        "category": "discovery",
        "status": "deployed",
        "cluster": "public ledger",
        "source_pin": f"main@{BASE_MAIN_PIN[:8]}",
        "tools": ["crust_evidence", "crust_research_list", "crust_research_search", "crust_research_get", "crust_research_evidence", "crust_research_status", "crust_bounty_list", "crust_bounty_status", "crust_bounty_overview", "crust_bounty_detail", "crust_bounty_tracks"],
        "notes": "Canonical public ledger only; no wallet collection, no claim approval or payout invocation.",
    },
]

_CACHE: dict[str, tuple[float, dict]] = {}


class _NoRedirectHandler(urllib.request.HTTPRedirectHandler):
    """Fail closed on any HTTP redirect so allowlisted origins cannot bounce elsewhere."""

    def redirect_request(self, req, fp, code, msg, headers, newurl):
        raise urllib.error.HTTPError(req.full_url, code, "Redirects are refused.", headers, fp)


def _now_iso() -> str:
    return datetime.now(timezone.utc).replace(microsecond=0).isoformat().replace("+00:00", "Z")


def _sha256_file(rel_path: str) -> dict:
    full = ROOT / rel_path
    try:
        if full.resolve() != full or not full.is_file():
            return {"path": rel_path, "state": "unavailable", "sha256": None, "bytes": None}
        raw = full.read_bytes()
        return {
            "path": rel_path,
            "state": "available",
            "sha256": hashlib.sha256(raw).hexdigest(),
            "bytes": len(raw),
        }
    except OSError:
        return {"path": rel_path, "state": "unavailable", "sha256": None, "bytes": None}


def safe_fetch_json(url: str) -> dict:
    """Fetch JSON from an allowlisted HTTPS origin only, refusing redirects and capping size."""
    if not isinstance(url, str) or not any(url.startswith(origin + "/") or url == origin for origin in ALLOWED_ORIGINS):
        raise ValueError("URL origin is not on the fixed HTTPS allowlist.")
    now = time.monotonic()
    cached = _CACHE.get(url)
    if cached and (now - cached[0]) < CACHE_TTL_SECONDS:
        return dict(cached[1])
    opener = urllib.request.build_opener(_NoRedirectHandler())
    req = urllib.request.Request(url, headers={"Accept": "application/json", "User-Agent": "CrustMCP/2.0"})
    try:
        with opener.open(req, timeout=FETCH_TIMEOUT_SEC) as resp:
            raw = resp.read(MAX_FETCH_BYTES + 1)
            if len(raw) > MAX_FETCH_BYTES:
                raise ValueError("Upstream response exceeded maximum byte cap.")
            parsed = json.loads(raw.decode("utf-8"))
            if not isinstance(parsed, dict):
                raise ValueError("Expected JSON object from upstream.")
            result = {
                "ok": True,
                "url": url,
                "status_code": getattr(resp, "status", 200),
                "observed_at": _now_iso(),
                "data": parsed,
            }
            _CACHE[url] = (now, result)
            return dict(result)
    except Exception as exc:
        return {
            "ok": False,
            "url": url,
            "status_code": getattr(exc, "code", None),
            "observed_at": _now_iso(),
            "error": str(exc)[:200],
            "data": None,
        }


def tools(make_tool) -> list[dict]:
    return [
        make_tool(
            "crust_capabilities",
            "Versioned MCP 2.0 capability manifest with explicit deployed/local_only/draft/degraded statuses, source pins, and non-claims.",
            {
                "status": {
                    "type": "string",
                    "enum": sorted(VALID_STATUSES),
                    "description": "Optional status filter (deployed, local_only, draft, unsupported, degraded, not_checked).",
                },
                "category": {
                    "type": "string",
                    "enum": sorted(VALID_CATEGORIES),
                    "description": "Optional category filter (compiler, verification, markets, chain_evidence, ecosystem, discovery).",
                },
            },
        ),
        make_tool(
            "crust_stack_status",
            "Unified bounded public stack evidence snapshot with repository artifact digests, observation timestamps, and stale/unknown guards.",
            {
                "include_live": {
                    "type": "boolean",
                    "description": "If true, perform bounded allowlisted read-only observation checks (default false: offline repository snapshot).",
                },
            },
        ),
        make_tool(
            "crust_epoch_stakes_evidence",
            "Read-only Crust Stake (epoch-stakes S0-S3 & draft S5/S6) evidence separating structural canonical checks from runtime authentication; voting NO-GO.",
        ),
        make_tool(
            "crust_ecosystem_discovery",
            "Read-only discovery for SDK, Proof Studio, Agent Kit, crustDAS, privacy rings (non-ZK), DeFAI connect, PQ verifier, Firecrust, Lean Indexer, and Launchpad.",
            {
                "component": {
                    "type": "string",
                    "enum": sorted(ECOSYSTEM_COMPONENTS),
                    "description": "Optional component ID filter.",
                },
            },
        ),
    ]


def capabilities(args: dict) -> dict:
    status_filter = args.get("status")
    category_filter = args.get("category")
    if status_filter is not None and (type(status_filter) is not str or status_filter not in VALID_STATUSES):
        raise ValueError("Invalid status filter.")
    if category_filter is not None and (type(category_filter) is not str or category_filter not in VALID_CATEGORIES):
        raise ValueError("Invalid category filter.")

    from studio import toolchain

    items = [
        item for item in CAPABILITY_CATALOG
        if (status_filter is None or item["status"] == status_filter)
        and (category_filter is None or item["category"] == category_filter)
    ]
    return {
        "schema": "crust/mcp-capabilities/v1",
        "read_only": True,
        "generated_at": _now_iso(),
        "base_main_commit": BASE_MAIN_PIN,
        "registered_tool_count": len(toolchain.TOOLS),
        "reconciled_drafts": {
            "#1352": {"status": "draft_owner_signed", "head": "cb5c4a03", "scope": "M31 local populated two-party lifecycle"},
            "#1361": {"status": "draft_owner_signed", "head": "e86a9d66", "scope": "M31 stale reduce-only local candidate"},
            "#1370": {"status": "draft_owner_signed", "head": "c616e475", "scope": "crustDAS SPL/Token-2022 offline vertical slice"},
            "#1371": {"status": "draft_owner_signed", "head": "316eb689", "scope": "Privacy rings non-ZK reference model"},
            "#1373": {"status": "draft_owner_signed", "head": "557a1e28", "scope": "DeFAI CONNECT C0/C1 unsigned previews"},
            "#1374": {"status": "draft_owner_signed", "head": "1ac5988f", "scope": "Epoch stakes S0/S1 read-only adapter"},
            "#1376": {"status": "draft_owner_signed", "head": "a71c7dac", "scope": "Epoch stakes S2/S3 Lean proofs & offline vote-intent WAL"},
            "#1378": {"status": "draft", "head": "28ecff37", "scope": "Lean indexer M0 offline prototype"},
            "#1380": {"status": "merged", "head": "31c35699", "scope": "Static stack & verification discovery catalog (merged on main)"},
        },
        "capabilities": items,
        "non_claims": [
            "An index Merkle root is not Solana consensus.",
            "A Lean model proof is not automatically an executable sBPF ELF proof.",
            "An unsigned preview is not a signed or broadcast transaction.",
            "A Devnet test market is not an audited mainnet product.",
            "RPC status responses are observations, not consensus finality.",
        ],
    }


def stack_status(args: dict, fetcher=safe_fetch_json) -> dict:
    include_live = args.get("include_live", False)
    if type(include_live) is not bool:
        raise ValueError("include_live must be a boolean.")

    artifacts = {name: _sha256_file(path) for name, path in REPO_ARTIFACTS.items()}
    observations = {
        "mode": "live_bounded_observation" if include_live else "offline_repository_snapshot",
        "stale_guard_seconds": STALE_GUARD_SECONDS,
        "markets": {
            "status": "not_checked",
            "cluster": "devnet",
            "freshness_guarded": True,
            "note": "Call with include_live=true or use crust_market_overview for live Devnet observation; stale prices are never fabricated or reused.",
        },
        "observer": {
            "status": "degraded_last_known",
            "note": "RPC observer observations are not Solana consensus. Last check (Dec 31 10:01 ET) showed upstream HTTP 402 stall with 19 gaps.",
        },
    }

    if include_live:
        market_obs = fetcher("https://crust.trade/api/market-overview")
        if market_obs["ok"] and isinstance(market_obs.get("data"), dict):
            data = market_obs["data"]
            age = data.get("age_seconds")
            if isinstance(age, (int, float)) and age <= STALE_GUARD_SECONDS:
                observations["markets"] = {
                    "status": "observed_fresh",
                    "cluster": "devnet",
                    "observed_at": market_obs["observed_at"],
                    "age_seconds": age,
                    "freshness_guarded": True,
                    "source": "https://crust.trade/api/market-overview",
                }
            else:
                observations["markets"] = {
                    "status": "stale_or_unknown",
                    "cluster": "devnet",
                    "observed_at": market_obs["observed_at"],
                    "age_seconds": age,
                    "freshness_guarded": True,
                    "note": "Observed age missing or exceeds 30s guard; price withheld.",
                }
        else:
            observations["markets"] = {
                "status": "unknown",
                "cluster": "devnet",
                "observed_at": market_obs["observed_at"],
                "freshness_guarded": True,
                "error": market_obs.get("error", "observation unavailable"),
            }

        obs = fetcher("https://observer.crust.trade/api/status")
        observations["observer"] = {
            "status": "observed" if obs["ok"] else "degraded_or_unreachable",
            "observed_at": obs["observed_at"],
            "http_status": obs.get("status_code"),
            "error": obs.get("error"),
            "note": "RPC observer status is an observation, not verified consensus.",
        }

    return {
        "schema": "crust/mcp-stack-status/v1",
        "read_only": True,
        "generated_at": _now_iso(),
        "base_main_commit": BASE_MAIN_PIN,
        "artifacts": artifacts,
        "observations": observations,
        "preserved_existing_tools": [
            "crust_market_overview",
            "crust_oracle_status",
            "crust_observer_status",
            "crust_validator_capabilities",
            "crust_launchpad_status",
            "crust_developer_leaderboard",
            "crust_amm_pool",
            "crust_amm_quote",
            "crust_amm_build",
            "crust_stack_evidence",
            "crust_perps_evidence",
            "crust_verification_catalog",
            "crust_artifact_integrity",
            "crust_program_proof_lookup",
            "crust_verification_workflow",
        ],
    }


def epoch_stakes_evidence() -> dict:
    return {
        "schema": "crust/mcp-epoch-stakes-evidence/v1",
        "read_only": True,
        "generated_at": _now_iso(),
        "status": "draft",
        "voting_qualification": "NO-GO",
        "live_voting_enabled": False,
        "draft_stack": [
            {
                "pr": "#1374",
                "branch": "research/epoch-stakes-s0-s1",
                "head": "1ac5988f",
                "owner_signed": True,
                "scope": "S0 source/ABI/license matrix + S1 strict read-only epoch-stakes adapter (independent build from public ABI; no upstream code copied).",
            },
            {
                "pr": "#1376",
                "branch": "research/epoch-stakes-s2-s3",
                "head": "a71c7dac",
                "owner_signed": True,
                "scope": "S2 Lean 4.36.0 proofs (23 theorems, standard axioms only) + 10,000-case differential + S3 shadow monitor & offline unsigned vote-intent WAL.",
            },
            {
                "pr": "#1377",
                "branch": "research/epoch-stakes-s5-native",
                "head": "8298cad5",
                "owner_signed": False,
                "scope": "Draft S5 native sBPF correspondence & LiteSVM differential (active workstream; not merged).",
            },
            {
                "pr": "#1379",
                "branch": "research/epoch-stakes-s6-observer",
                "head": "1d98303c",
                "owner_signed": False,
                "scope": "Draft S6 Observer SQLite shadow wiring (active workstream; not merged).",
            },
        ],
        "structural_vs_runtime_distinction": {
            "structural_canonical_checks": "Verified offline on 10,000 generated cases and 224 truncated-input refusals; exact u64 threshold arithmetic.",
            "runtime_authenticated_state": "NOT verified. Runtime stake map authentication, Clock sysvar binding, fork hash ancestry, WAL concurrent-writer rollback, and whole-bank consensus parity remain open gates.",
        },
        "remaining_gates": [
            "Runtime stake account and Clock authentication (never accept caller flags as authentication).",
            "Lockout and fork hash ancestry verification.",
            "WAL rollback and concurrent-writer safety.",
            "Whole-bank consensus parity against Agave.",
            "Independent ARM64 macOS reproduction and security review.",
        ],
    }


def ecosystem_discovery(args: dict) -> dict:
    comp = args.get("component")
    if comp is not None and (type(comp) is not str or comp not in ECOSYSTEM_COMPONENTS):
        raise ValueError("Unknown ecosystem component.")
    items = [ECOSYSTEM_COMPONENTS[comp]] if comp else list(ECOSYSTEM_COMPONENTS.values())
    return {
        "schema": "crust/mcp-ecosystem-discovery/v1",
        "read_only": True,
        "generated_at": _now_iso(),
        "base_main_commit": BASE_MAIN_PIN,
        "count": len(items),
        "components": items,
        "non_claims": [
            "Draft PRs are never live or deployed.",
            "Privacy ring hashes are non-ZK reference models, not zero-knowledge proofs.",
            "Identity-only program ports are not full semantic ports.",
            "Abstract Lean model proofs are not compiled sBPF ELF proofs.",
        ],
    }


def call(name: str, args: dict) -> dict:
    if name == "crust_capabilities":
        return capabilities(args)
    if name == "crust_stack_status":
        return stack_status(args)
    if name == "crust_epoch_stakes_evidence":
        return epoch_stakes_evidence()
    if name == "crust_ecosystem_discovery":
        return ecosystem_discovery(args)
    raise ValueError(f"Unknown mcp2_catalog tool: {name}")
