"""Read-only MCP evidence tools: Percolator oracle, Observer, Validator, Launchpad, Leaderboard.

Strict boundaries:
- Read-only only; no signing, voting, trading, deploying, claiming, or caller-supplied URLs.
- Only fixed allowlisted public GET endpoints (observer.crust.trade and bounty.crust.trade),
  with no redirects, bounded response size, short timeout, and thread-safe 60s TTL cache.
- Never fabricates prices, consensus, or live status when an endpoint is down or stale.
"""
from __future__ import annotations

import json
import re
import threading
import time
import urllib.error
import urllib.request
from datetime import datetime, timezone
from pathlib import Path

from studio.stack_status import bank, observed

ROOT = Path(__file__).resolve().parents[1]
OBSERVER_STATUS_URL = "https://observer.crust.trade/status.json"
OBSERVER_HEALTH_URL = "https://observer.crust.trade/health"
LEADERBOARD_URL = "https://bounty.crust.trade/api/contributors"
ALLOWLISTED_URLS = frozenset({OBSERVER_STATUS_URL, OBSERVER_HEALTH_URL, LEADERBOARD_URL})

MAX_BYTES = 512_000
TIMEOUT_SECONDS = 4
CACHE_SECONDS = 60
HANDLE_RE = re.compile(r"^[A-Za-z0-9][A-Za-z0-9-]{0,38}$")

_CACHE: dict[str, dict] = {}
_LOCK = threading.Lock()


class _NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, *args, **kwargs):
        return None


def _now_iso() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def _fetch_json(url: str):
    if url not in ALLOWLISTED_URLS:
        raise ValueError(f"URL not in fixed MCP allowlist: {url}")
    req = urllib.request.Request(url, headers={"User-Agent": "crust-mcp", "Accept": "application/json"})
    with urllib.request.build_opener(_NoRedirect()).open(req, timeout=TIMEOUT_SECONDS) as resp:
        status = getattr(resp, "status", 200)
        body = resp.read(MAX_BYTES + 1)
    if len(body) > MAX_BYTES:
        raise ValueError("Response exceeds bounded MCP size limit")
    return status, json.loads(body.decode("utf-8"))


def _cached_fetch(url: str, fetcher=_fetch_json):
    now = time.monotonic()
    with _LOCK:
        hit = _CACHE.get(url)
        if hit and (now - hit["at"]) < CACHE_SECONDS:
            return hit["result"]
    try:
        status, data = fetcher(url)
        result = {"ok": True, "http_status": status, "data": data, "fetched_at": _now_iso(), "error": None}
    except urllib.error.HTTPError as exc:
        result = {"ok": False, "http_status": exc.code, "data": None, "fetched_at": _now_iso(),
                  "error": f"HTTP {exc.code}: {exc.reason}"}
    except Exception as exc:
        result = {"ok": False, "http_status": None, "data": None, "fetched_at": _now_iso(),
                  "error": str(exc)[:200]}
    with _LOCK:
        _CACHE[url] = {"at": time.monotonic(), "result": result}
    return result


def oracle_status() -> dict:
    """Actual Percolator oracle qualification status. Never fabricates a live price."""
    return {
        "schema": "crust/mcp-oracle-status/v1",
        "read_only": True,
        "status": "local_private_only",
        "public_qualified": False,
        "qualified_for_live_execution": False,
        "live_price_available": False,
        "latest_milestone": {
            "id": "M26",
            "pr": "https://github.com/Solizardking/Crust/pull/1246",
            "state": "draft",
            "scope": "Private/local cluster Devnet release rehearsal only; no public deployment.",
        },
        "open_blockers": [
            "Stale-source and fallback policy unresolved.",
            "Independent ARM64 replay evidence pending.",
            "No public deployment or live qualified price feed.",
        ],
        "limits": [
            "Source authentication, runtime clock check, arithmetic proof, and market execution are separate evidence stages.",
            "Stale or unverified oracle observations are unavailable for qualified use.",
        ],
    }


def observer_status(fetcher=_fetch_json) -> dict:
    """Read-only status of fixed https://observer.crust.trade/status.json and /health."""
    health = _cached_fetch(OBSERVER_HEALTH_URL, fetcher=fetcher)
    status = _cached_fetch(OBSERVER_STATUS_URL, fetcher=fetcher)
    payload = status["data"] if status["ok"] and isinstance(status["data"], dict) else {}
    healthy = bool(health["ok"] and health["http_status"] == 200 and status["ok"] and status["http_status"] == 200)
    return {
        "schema": "crust/mcp-observer-status/v1",
        "read_only": True,
        "endpoint": OBSERVER_STATUS_URL,
        "health_endpoint": OBSERVER_HEALTH_URL,
        "status": "ok" if healthy else "degraded",
        "checked_at": status["fetched_at"],
        "health_http_status": health["http_status"],
        "status_http_status": status["http_status"],
        "last_stored_block": payload.get("slot"),
        "lag_seconds": payload.get("seconds_since_block"),
        "reading": observed(payload, status["fetched_at"]),
        "error": None if healthy else (health["error"] or status["error"] or "observer unhealthy"),
        "trust_model": "rpc_observer_not_independent_consensus",
        "limits": [
            "Observer reads from a configured RPC provider; it is not independent validator consensus.",
            "An HTTP 503 or RPC HTTP 402 indicates stale/unavailable observation, not chain halt.",
        ],
    }


def validator_capabilities() -> dict:
    """Current Crust Bank / CV17 validator capability summary and voting NO-GO boundary."""
    return {
        "schema": "crust/mcp-validator-capabilities/v1",
        "read_only": True,
        "voting_status": "NO-GO",
        "reading": bank(),
        "latest_milestone": {
            "id": "CV17",
            "pr": "https://github.com/Solizardking/Crust/pull/1253",
            "head": "fa273a5813e1b076dd96bc84606edc78a9f72ddd",
            "state": "draft",
        },
        "syscalls_supported": 20,
        "syscalls_total": 44,
        "recent_syscalls_added": ["abort", "panic", "Clock", "Rent"],
        "local_matching_transactions": 718,
        "local_blocks": 17,
        "independent_public_sampled_executions": {"matched": 1, "total": 521},
        "devnet_shadow_gaps": {
            "missing_syscall_before": 395,
            "missing_syscall_after": 284,
            "missing_prestate_before": 28,
            "missing_prestate_after": 111,
        },
        "clock_receipt_sha256": "73448e1ceb695632755654dcfe3968303d193356fe64273e5339470f0bbb4098",
        "limits": [
            "One matched public sampled execution is not a validator or snapshot claim.",
            "ARM64 independent replay and hosted CI remain pending.",
            "MCP provides read-only evidence only; no node control, votes, or keys.",
        ],
    }


def launchpad_status() -> dict:
    """Honest Launchpad status separating live Devnet site, research .crust program, and prior mainnet curve."""
    return {
        "schema": "crust/mcp-launchpad-status/v1",
        "read_only": True,
        "mainnet_status": "NO-GO",
        "audited": False,
        "experimental": True,
        "distinct_artifacts": {
            "live_devnet_site": {
                "url": "https://launch.crust.trade",
                "cluster": "devnet",
                "is_crust_research_artifact": False,
                "note": "Live Devnet test-token site; separate from the .crust research program.",
            },
            "crust_research_program": {
                "source": "examples/launchpad/launchpad.crust",
                "scoped_z3_rules": "103/103",
                "pinned_reference_trades": 20000,
                "pinned_trade_diffs": 0,
                "local_steps": 18,
                "local_refusals": 29,
                "edgenet_historical_txs": 127,
                "public_devnet_deployed": False,
                "note": "Previously deployed on EdgeNet (historical); local Devnet rehearsal only, not publicly deployed.",
            },
            "prior_mainnet_curve": {
                "domain": "lean.trading",
                "note": "Separate ABI, graduation, and fee design; do not conflate with launch.crust.trade or launchpad.crust.",
            },
        },
        "limits": [
            "Experimental, unaudited, and strictly NO-GO for mainnet or real funds.",
            "PQ key commitment/verifier protects fee-wallet updates only; not PQ custody.",
        ],
    }


def developer_leaderboard(limit: int = 20, fetcher=_fetch_json) -> dict:
    """Read-only public developer leaderboard from bounty.crust.trade with dated snapshot fallback."""
    if not isinstance(limit, int) or isinstance(limit, bool) or limit < 1 or limit > 50:
        raise ValueError("limit must be an integer between 1 and 50")
    live = _cached_fetch(LEADERBOARD_URL, fetcher=fetcher)
    if live["ok"] and isinstance(live["data"], dict) and isinstance(live["data"].get("contributors"), list):
        raw = live["data"]["contributors"]
        cleaned = []
        for row in raw:
            if not isinstance(row, dict):
                continue
            gh = row.get("github")
            if not isinstance(gh, str) or not HANDLE_RE.fullmatch(gh):
                continue
            item = {
                "github": gh,
                "slots": int(row.get("slots") or 0),
                "paid": int(row.get("paid") or 0),
                "accepted": int(row.get("accepted") or 0),
                "active": int(row.get("active") or 0),
                "conditional": int(row.get("conditional") or 0),
            }
            if isinstance(row.get("github_id"), int) and not isinstance(row.get("github_id"), bool) and row["github_id"] > 0:
                item["github_id"] = row["github_id"]
            cleaned.append(item)
        return {
            "schema": "crust/mcp-developer-leaderboard/v1",
            "read_only": True,
            "status": "live",
            "source": live["data"].get("source", LEADERBOARD_URL),
            "last_sync": live["data"].get("last_sync"),
            "fetched_at": live["fetched_at"],
            "total_contributors": len(cleaned),
            "contributors": cleaned[:limit],
            "note": "Public GitHub accounts from canonical ledger; accepted means approved for payout coordination, not paid.",
        }
    # Dated fallback to committed site/contributors.json
    snap_path = ROOT / "site" / "contributors.json"
    snap = json.loads(snap_path.read_text(encoding="utf-8"))
    rows = []
    for c in snap.get("contributors", []):
        gh = c.get("github")
        if not isinstance(gh, str) or not HANDLE_RE.fullmatch(gh):
            continue
        counts = {"paid": 0, "accepted": 0, "active": 0, "conditional": 0}
        for b in c.get("bounties", []):
            st = b.get("status")
            if st in counts:
                counts[st] += 1
        total = sum(counts.values())
        if not total:
            continue
        item = {"github": gh, "slots": total, **counts}
        if isinstance(c.get("github_id"), int) and not isinstance(c.get("github_id"), bool) and c["github_id"] > 0:
            item["github_id"] = c["github_id"]
        rows.append(item)
    rows.sort(key=lambda r: (-(r["paid"] + r["accepted"]), -r["active"], r["github"].lower()))
    return {
        "schema": "crust/mcp-developer-leaderboard/v1",
        "read_only": True,
        "status": "repository_snapshot",
        "source": "site/contributors.json",
        "snapshot": snap.get("snapshot"),
        "live_error": live["error"],
        "total_contributors": len(rows),
        "contributors": rows[:limit],
        "note": "Dated repository snapshot because live bounty.crust.trade API was unreachable; not live data.",
    }
