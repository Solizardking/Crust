"""Versioned MCP 2.0 capability manifest, bounded stack status & ecosystem discovery.

All tools here are strictly read-only. They never accept caller-supplied URLs,
filesystem paths, shell commands, or arbitrary source/code to execute.
What is merged, hosted or recorded comes from ``studio.release_inventory``, not from text typed here.
External observations use fixed HTTPS allowlisted origins, refuse redirects,
cap response size and timeout, and treat stale/unknown data as non-fresh.
"""
from __future__ import annotations

from datetime import datetime, timezone
import hashlib
import json
import math
from pathlib import Path
import time
import urllib.error
import urllib.request

from studio import evidence, release_inventory

ROOT = Path(__file__).resolve().parents[1]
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

CAPABILITY_CATALOG = [
    {
        "id": "compiler-sbpf",
        "category": "compiler",
        "network": "none",
        "components": [],
        "tools": ["crust_targets", "crust_example", "crust_check", "crust_compile", "crust_compiler_info", "crust_compute_profile"],
        "notes": "Bounded .crust syntax/type check and sBPF compilation (16,384 char cap).",
    },
    {
        "id": "formal-verification",
        "category": "verification",
        "network": "devnet, read only",
        "components": ["proof-studio"],
        "tools": ["crust_devnet_programs", "crust_devnet_compare", "crust_benchmarks", "crust_verification_targets", "crust_program_evidence",
                  "crust_verify_receipt", "crust_lean_check_receipt", "crust_verify_solana_program", "crust_verification_catalog",
                  "crust_artifact_integrity", "crust_program_proof_lookup", "crust_verification_workflow"],
        "notes": "Committed Z3 sBPF receipts and pinned Lean theorem sources; abstract model proof != compiled ELF proof.",
    },
    {
        "id": "proof-passports",
        "category": "verification",
        "network": "none; recorded public evidence",
        "components": [],
        "tools": ["crust_passport_search", "crust_passport_get", "crust_passport_verify", "crust_passport_receipt", "crust_passport_reproduce_plan", "crust_passport_card"],
        "notes": "Read-only canonical passport evidence and hash-checked card previews. No proof execution or NFT issuance.",
    },
    {
        "id": "verification-jobs",
        "category": "verification",
        "network": "none",
        "components": [],
        "tools": ["crust_verify_prepare", "crust_verify_job_status", "crust_verify_artifact"],
        "notes": "Only in a local Studio, never in the hosted list. No worker is connected, so a job has checked nothing.",
    },
    {
        "id": "markets-devnet",
        "category": "markets",
        "network": "devnet (mainnet NO-GO)",
        "components": ["percolator-m31"],
        "tools": ["crust_market_overview", "crust_oracle_status", "crust_perps_evidence", "crust_amm_pool", "crust_amm_quote", "crust_amm_build"],
        "notes": "Devnet SOL/USD test market with 30s freshness guard and Devnet AMM test tokens. Unsigned Devnet transactions only.",
    },
    {
        "id": "chain-and-stake-evidence",
        "category": "chain_evidence",
        "network": "public RPC observer, and recorded files",
        "components": ["epoch-stakes"],
        "tools": ["crust_observer_status", "crust_validator_capabilities", "crust_epoch_stakes_evidence"],
        "notes": "RPC observations are NOT Solana consensus. Ask crust_observer_status for the observer's state. Voting is NO-GO.",
    },
    {
        "id": "chain-index",
        "category": "chain_evidence",
        "network": "none",
        "components": ["lean-indexer"],
        "tools": list(release_inventory.COMPONENTS["lean-indexer"]["tools"]),
        "notes": "A recorded capture with Merkle witnesses. A root covers this dataset only; it is not a bank hash or finality.",
    },
    {
        "id": "ecosystem-discovery",
        "category": "ecosystem",
        "network": "none",
        "components": sorted(release_inventory.COMPONENTS),
        "tools": ["crust_capabilities", "crust_stack_status", "crust_stack_evidence", "crust_ecosystem_discovery", "crust_launchpad_status",
                  "crust_launch_discovery", "crust_developer_leaderboard", "crust_farm_discover", "crust_farm_permissions", "crust_farm_evidence",
                  "crust_farm_simulate", "crust_imp_schema", "crust_imp_evidence"],
        "notes": "Read-only discovery. Each component answers separately for source, deployment, evidence, network and freshness.",
    },
    {
        "id": "bot-hub",
        "category": "ecosystem",
        "network": "devnet or edgenet, for the faucet",
        "components": [],
        "tools": ["crust_hub_bots", "crust_hub_register_bot", "crust_hub_receipts", "crust_hub_publish_receipt", "crust_hub_github_feed",
                  "crust_faucet_claim"],
        "notes": "The only tools that change something: a public bot card or receipt summary, and test SOL from the faucet. Cards are self-reported.",
    },
    {
        "id": "research-and-bounties",
        "category": "discovery",
        "network": "none",
        "components": [],
        "tools": ["crust_evidence", "crust_research_list", "crust_research_search", "crust_research_get", "crust_research_evidence", "crust_research_status", "crust_bounty_list", "crust_bounty_status", "crust_bounty_overview", "crust_bounty_detail", "crust_bounty_tracks",
                  "crust_svm_research_wave", "crust_bounties", "crust_contributor_guide", "crust_install_guide"],
        "notes": "Canonical public ledger only; no wallet collection, no claim approval or payout invocation.",
    },
]


def _capability(item: dict) -> dict:
    """One group of tools. The states come from the registry and the running commit."""
    hosted, running = release_inventory.tool_names()[0], evidence.commit()
    on_server = all(name in hosted for name in item["tools"])
    return {**item, "status": "deployed" if on_server and running else "local_only", "cluster": item["network"],
            "source_pin": f"running commit {running}" if running else "unknown: this server doesn't know its commit",
            "deployment": {"state": "tools_on_this_server" if on_server else "local_studio_only", "running_commit": running}}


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
            "What this server offers, grouped: its tools, the commit it runs, and whether each named pull request was merged. Merged is not deployed, and neither means verified.",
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
            "Read-only Crust Stake (epoch-stakes S0-S6) evidence separating structural canonical checks from runtime authentication; voting NO-GO.",
        ),
        make_tool(
            "crust_ecosystem_discovery",
            "Crust's components (SDK, Proof Studio, Agent Kit, crustDAS, non-ZK privacy rings, DeFAI connect, PQ verifier, Firecrust, Lean Indexer, epoch stakes, Percolator M31, Launchpad), each with separate source, deployment, evidence, network and freshness.",
            {
                "component": {
                    "type": "string",
                    "enum": sorted(release_inventory.COMPONENTS),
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
        item for item in map(_capability, CAPABILITY_CATALOG)
        if (status_filter is None or item["status"] == status_filter)
        and (category_filter is None or item["category"] == category_filter)
    ]
    hosted, local = release_inventory.tool_names()
    pulls = [release_inventory.pull(n) for n in sorted({n for c in release_inventory.COMPONENTS.values() for n in c["pulls"]})]
    return {
        "schema": "crust/mcp-capabilities/v1",
        "read_only": True,
        "generated_at": _now_iso(),
        "base_main_commit": evidence.commit(),
        "registered_tool_count": len(toolchain.TOOLS),
        "hosted_tool_count": len(hosted),
        "local_studio_only_tools": local,
        "tools_that_write": release_inventory.writing_tools(),
        "pull_requests": pulls,
        # Kept for v1 clients. The name is old: most of these are merged, as each one says.
        "reconciled_drafts": {f"#{p['number']}": {"status": p["state"], "head": p["head"], "merge_commit": p["merge_commit"]} for p in pulls},
        "capabilities": items,
        "non_claims": [
            "An index Merkle root is not Solana consensus.",
            "A Lean model proof is not automatically an executable sBPF ELF proof.",
            "An unsigned preview is not a signed or broadcast transaction.",
            "A Devnet test market is not an audited mainnet product.",
            "RPC status responses are observations, not consensus finality.",
        ],
    }


def _whole(value) -> int | None:
    """A plain non-negative whole number, or None. True, 1.5, NaN and "5" are not ages."""
    return value if type(value) is int and value >= 0 else None


def _market(seen: dict, now: datetime | None = None) -> dict:
    """The Devnet market's freshness. The price's age counts from when the overview was made until now, cached or not."""
    out = {"status": "unknown", "cluster": "devnet", "observed_at": seen.get("observed_at"), "freshness_guarded": True,
           "source": "https://crust.trade/api/market-overview"}
    if not seen.get("ok"):
        return {**out, "error": seen.get("error", "observation unavailable")}
    age = None
    try:
        data = seen["data"]
        market = data["markets"]["percolator"]
        stated = _whole(market["price_age_seconds"])
        waited = ((now or datetime.now(timezone.utc)) - datetime.fromisoformat(data["checked_at"].replace("Z", "+00:00"))).total_seconds()
        if stated is not None and waited >= -2 and market["status"] == "open":
            age = stated + max(0, math.ceil(waited))  # rounded up, so 30.9 is never shown or judged as 30
    except (KeyError, TypeError, ValueError, AttributeError):
        pass
    if age is not None and age <= STALE_GUARD_SECONDS:
        return {**out, "status": "observed_fresh", "age_seconds": age}
    return {**out, "status": "stale_or_unknown", "age_seconds": age, "note": "The age is missing or above the 30s guard, or the market is not open; price withheld."}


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
            "status": "not_checked",
            "note": "RPC observer observations are not Solana consensus. Call with include_live=true or use crust_observer_status.",
        },
    }

    if include_live:
        market_obs = fetcher("https://crust.trade/api/market-overview")
        observations["markets"] = _market(market_obs)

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
        "base_main_commit": evidence.commit(),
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
    part = release_inventory.component("epoch-stakes")
    return {
        "schema": "crust/mcp-epoch-stakes-evidence/v1",
        "read_only": True,
        "generated_at": _now_iso(),
        "status": part["status"],
        "voting_qualification": "NO-GO",
        "live_voting_enabled": False,
        "source": part["source"],
        "deployment": part["deployment"],
        "execution_evidence": part["execution_evidence"],
        # Kept for v1 clients: the pull requests that are still not merged.
        "draft_stack": [p for p in part["source"]["pull_requests"] if p["state"] != "merged"],
        "structural_vs_runtime_distinction": {
            "structural_canonical_checks": "Compared offline with a reference on generated and truncated inputs; exact u64 threshold arithmetic. The receipts have the counts.",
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
    if comp is not None and (type(comp) is not str or comp not in release_inventory.COMPONENTS):
        raise ValueError("Unknown ecosystem component.")
    items = [release_inventory.component(name) for name in ([comp] if comp else release_inventory.COMPONENTS)]
    return {
        "schema": "crust/mcp-ecosystem-discovery/v1",
        "read_only": True,
        "generated_at": _now_iso(),
        "base_main_commit": evidence.commit(),
        "count": len(items),
        "components": items,
        "non_claims": [
            "A merged pull request is not a deployment, and a deployment is not a verification.",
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
