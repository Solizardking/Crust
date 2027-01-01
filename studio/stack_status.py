"""Unified Stack panel data: read-only, fixed upstreams, honest stale/unknown states.

The browser only talks to this server (Studio's CSP allows connect-src 'self'). This module
reads a fixed list of public HTTPS endpoints, never a caller-supplied URL, never follows a
redirect, caps bytes and time, caches briefly, and reports unknown instead of guessing.
No price is shown unless the upstream reading is fresh; there is no fallback price.
"""
from __future__ import annotations

import hashlib
import json
import threading
import time
import urllib.error
import urllib.request
from datetime import datetime, timezone
from pathlib import Path

from studio import reading

ROOT = Path(__file__).resolve().parents[1]
STACK_STATUS_URL = "https://crust-stack-status-production.up.railway.app/api/stack/status"
STACK_COMPONENTS_URL = "https://crust-stack-status-production.up.railway.app/api/stack/components"
OBSERVER_STATUS_URL = "https://observer.crust.trade/status.json"
OBSERVER_HEALTH_URL = "https://observer.crust.trade/health"
CONTRIBUTORS_URL = "https://bounty.crust.trade/api/contributors"
ALLOWLIST = frozenset({STACK_STATUS_URL, STACK_COMPONENTS_URL, OBSERVER_STATUS_URL, OBSERVER_HEALTH_URL,
                       CONTRIBUTORS_URL})
MAX_BYTES = 512_000
TIMEOUT_SECONDS = 4
CACHE_SECONDS = 30
RATE_PER_MINUTE = 120

_CACHE: dict[str, dict] = {}
_LOCK = threading.Lock()
_CALLS: list[float] = []


class _NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, *args, **kwargs):
        return None


def _now() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def _iso(ts) -> str | None:
    if type(ts) not in (int, float):
        return None
    try:
        return datetime.fromtimestamp(ts, timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    except (OverflowError, OSError, ValueError):
        return None


def _http(url: str):
    if url not in ALLOWLIST:
        raise ValueError("URL is not on the fixed Studio allowlist.")
    req = urllib.request.Request(url, headers={"User-Agent": "crust-studio-stack", "Accept": "application/json"})
    with urllib.request.build_opener(_NoRedirect()).open(req, timeout=TIMEOUT_SECONDS) as resp:
        body = resp.read(MAX_BYTES + 1)
        status = getattr(resp, "status", 200)
    if len(body) > MAX_BYTES:
        raise ValueError("Upstream answer is larger than the Studio limit.")
    return status, body


def fetch(url: str, getter=_http) -> dict:
    now = time.monotonic()
    with _LOCK:
        hit = _CACHE.get(url)
        if hit and now - hit["at"] < CACHE_SECONDS:
            return dict(hit["result"], cached=True)
        _CALLS[:] = [t for t in _CALLS if now - t < 60]
        if len(_CALLS) >= RATE_PER_MINUTE:
            if hit:
                return dict(hit["result"], cached=True, note="Upstream rate limit reached; showing the last answer.")
            return {"ok": False, "http_status": None, "data": None, "text": None, "fetched_at": _now(),
                    "error": "Upstream rate limit reached.", "cached": False}
        _CALLS.append(now)
    result = {"ok": False, "http_status": None, "data": None, "text": None, "fetched_at": _now(), "error": None}
    try:
        status, body = getter(url)
        result.update(ok=status == 200, http_status=status, text=body.decode("utf-8", "replace"),
                      sha256=hashlib.sha256(body).hexdigest())
        try:
            result["data"] = json.loads(body.decode("utf-8"))
        except ValueError:
            result["data"] = None
        if status != 200:
            result["error"] = f"HTTP {status}"
    except urllib.error.HTTPError as exc:
        result.update(http_status=exc.code, error=f"HTTP {exc.code}")
        try:
            result["text"] = exc.read(2000).decode("utf-8", "replace")
        except Exception:
            pass
    except Exception as exc:
        result["error"] = f"unreachable ({type(exc).__name__})"
    with _LOCK:
        if result["ok"] or url not in _CACHE:
            _CACHE[url] = {"at": time.monotonic(), "result": result}
    return dict(result, cached=False)


def _int_str(v):
    return v if isinstance(v, str) and v.isdigit() else None


def oracle(getter=_http) -> dict:
    got = fetch(STACK_STATUS_URL, getter)
    out = {"id": "oracle", "title": "Percolator oracle market (M28, Devnet test)", "source": STACK_STATUS_URL,
           "fetched_at": got["fetched_at"], "state": "unknown", "mainnet": False,
           "links": [{"text": "Status page source (#1292)", "url": "https://github.com/Solizardking/Crust/pull/1292"}]}
    data = got["data"]
    if not got["ok"] or not isinstance(data, dict) or data.get("schema") != "crust/stack-status/v1":
        out["why"] = got["error"] or "Unexpected answer from the status service."
        out["http_status"] = got["http_status"]
        return out
    market = data.get("market") if isinstance(data.get("market"), dict) else {}
    observed = market.get("observed_at")
    limit = data.get("stale_after_seconds") if type(data.get("stale_after_seconds")) in (int, float) else 60
    age = (time.time() - observed) if type(observed) in (int, float) else None
    state = market.get("state") if market.get("state") in ("open", "stale", "refused", "unknown") else "unknown"
    stale = age is None or age > limit or age < -limit
    if stale:
        state = "unknown"
    src = market.get("source") if isinstance(market.get("source"), dict) else {}
    price = market.get("price_in_force") if isinstance(market.get("price_in_force"), dict) else {}
    window = (data.get("windows") or {}).get("1h") if isinstance(data.get("windows"), dict) else None
    dep = data.get("deployment") if isinstance(data.get("deployment"), dict) else {}
    out.update({
        "state": state, "upstream_state": market.get("state"), "stale": stale,
        "observed_at": _iso(observed), "age_seconds": round(age) if age is not None else None,
        "stale_after_seconds": limit, "network": market.get("network"),
        "price": None if stale else {"value": _int_str(price.get("value")), "decimals": price.get("decimals"),
                                     "age_seconds": market.get("price_age_seconds"),
                                     "limit_seconds": market.get("price_age_limit_seconds"),
                                     "feed": src.get("name"), "confidence": src.get("confidence"),
                                     "confidence_note": src.get("confidence_note")},
        "why": market.get("why") or ("The last reading is older than the freshness limit." if stale else None),
        "program": (market.get("addresses") or {}).get("program") if isinstance(market.get("addresses"), dict) else None,
        "market": (market.get("addresses") or {}).get("market") if isinstance(market.get("addresses"), dict) else None,
        "program_readback": dep.get("status"),
        "elf_sha256": (dep.get("seen") or {}).get("elf_sha256") if isinstance(dep.get("seen"), dict) else None,
        "sampling_1h": {k: window.get(k) for k in ("scheduled", "sampled", "missing", "open", "stale", "refused",
                                                   "unknown", "coverage")} if isinstance(window, dict) else None,
        "service_commit": (data.get("service") or {}).get("commit") if isinstance(data.get("service"), dict) else None,
        "mainnet_ready": False,
        "limits": [x for x in data.get("limits", []) if isinstance(x, str)][:6],
    })
    return out


def observed(data, fetched_at) -> dict:
    """The observer's answer in the form that every reading has, as it stands now. The answer may come from the cache, so its own time counts."""
    at = datetime.strptime(fetched_at, "%Y-%m-%dT%H:%M:%SZ").replace(tzinfo=timezone.utc)
    return reading.shown(reading.from_observer(data, int(at.timestamp())))


def bank() -> dict | None:
    """Our own bank, from the receipt of this revision. None if it is not here."""
    receipt, _ = _repo_json("research/cv17/block-replay-receipt.json")
    try:
        return reading.shown(reading.from_block_replay(receipt))
    except (reading.Bad, KeyError, TypeError):
        return None


def observer(getter=_http) -> dict:
    status = fetch(OBSERVER_STATUS_URL, getter)
    health = fetch(OBSERVER_HEALTH_URL, getter)
    data = status["data"] if isinstance(status["data"], dict) else {}
    ok = status["ok"] and health["ok"] and data.get("healthy") is True
    state = "ok" if ok else ("degraded" if status["http_status"] else "unknown")
    return {"id": "observer", "title": "Observer (RPC observation)", "source": OBSERVER_STATUS_URL,
            "fetched_at": status["fetched_at"], "state": state,
            "status_http": status["http_status"], "health_http": health["http_status"],
            "health_text": (health.get("text") or "")[:40] or None,
            "reading": observed(data, status["fetched_at"]),
            "cluster": data.get("cluster"), "slot": data.get("slot"), "slots_behind": data.get("slots_behind"),
            "seconds_since_block": data.get("seconds_since_block"),
            "last_error": str(data.get("last_error"))[:120] if data.get("last_error") else None,
            "trust_model": "rpc_observer_not_independent_consensus",
            "why": None if ok else (status["error"] or health["error"] or "Observer reports itself unhealthy or stale."),
            "note": "An RPC observer is not independent consensus. Degraded means stale observation, not a chain halt."}


def _components(getter=_http) -> tuple[dict, dict]:
    got = fetch(STACK_COMPONENTS_URL, getter)
    data = got["data"] if got["ok"] and isinstance(got["data"], dict) else {}
    rows = {c.get("id"): c for c in data.get("components", []) if isinstance(c, dict)} if data else {}
    return got, rows


def _repo_json(rel: str):
    path = ROOT / rel
    try:
        raw = path.read_bytes()
        return json.loads(raw), hashlib.sha256(raw).hexdigest()
    except (OSError, ValueError):
        return None, None


def contributors(getter=_http) -> dict:
    got = fetch(CONTRIBUTORS_URL, getter)
    data = got["data"] if got["ok"] and isinstance(got["data"], dict) else None
    out = {"id": "spotlight", "title": "Creator Spotlight / contributors", "source": CONTRIBUTORS_URL,
           "fetched_at": got["fetched_at"],
           "links": [{"text": "Creator Spotlight on crust.trade", "url": "https://crust.trade/contributors.html#hall-of-fame"},
                     {"text": "Contributor directory", "url": "https://crust.trade/contributors.html"},
                     {"text": "Bounty board", "url": "https://bounty.crust.trade"}]}
    if data and isinstance(data.get("contributors"), list):
        rows = [c for c in data["contributors"] if isinstance(c, dict)]
        out.update(state="live", last_sync=data.get("last_sync"), contributors=len(rows),
                   accepted_slots=sum(c.get("accepted", 0) for c in rows if type(c.get("accepted")) is int),
                   paid_slots=sum(c.get("paid", 0) for c in rows if type(c.get("paid")) is int),
                   note="Counts are award slots, not people. Accepted is not paid.")
        return out
    snap, digest = _repo_json("site/contributors.json")
    out.update(state="repository_snapshot" if snap else "unknown", why=got["error"],
               source="site/contributors.json", sha256=digest,
               snapshot=(snap or {}).get("snapshot") if isinstance(snap, dict) else None,
               contributors=len(snap.get("contributors", [])) if isinstance(snap, dict) else None,
               note="Live API unavailable; dated repository snapshot. Accepted is not paid.")
    return out


def _component_card(cid, title, rows, got, links, fallback) -> dict:
    row = rows.get(cid)
    card = {"id": cid, "title": title, "links": links, "source": STACK_COMPONENTS_URL,
            "fetched_at": got["fetched_at"]}
    if row:
        card.update(state="reported", gate=row.get("gate"), evidence=row.get("evidence_text"),
                    summary=row.get("summary"),
                    shown=[{"label": str(s.get("label"))[:60], "value": str(s.get("value"))[:120]}
                           for s in row.get("shown", []) if isinstance(s, dict)][:6],
                    missing=[str(m)[:160] for m in row.get("missing", []) if isinstance(m, str)][:5],
                    commit=row.get("commit"), independent_review=row.get("independent_review", False),
                    mainnet_ready=False)
    else:
        card.update(state="repository_snapshot", why=got["error"] or "Component not listed upstream.", **fallback)
    return card


def validator_evidence() -> dict:
    """CV17 facts from committed receipts on this revision, not from memory."""
    found = {}
    for path in sorted((ROOT / "research").rglob("*replay*.json"))[:400]:
        try:
            if path.stat().st_size > 2_000_000:
                continue
            text = path.read_text(encoding="utf-8")
        except (OSError, UnicodeDecodeError):
            continue
        if '"168"' in text or ": 168" in text:
            found[path.relative_to(ROOT).as_posix()] = hashlib.sha256(text.encode()).hexdigest()
    return found


def payload(getter=_http) -> dict:
    from concurrent.futures import ThreadPoolExecutor
    with ThreadPoolExecutor(max_workers=5) as pool:
        f_oracle = pool.submit(oracle, getter)
        f_obs = pool.submit(observer, getter)
        f_comp = pool.submit(_components, getter)
        f_contrib = pool.submit(contributors, getter)
        o, ob = f_oracle.result(), f_obs.result()
        got, rows = f_comp.result()
        contrib = f_contrib.result()
    cards = [
        o,
        _component_card("amm", "Crust AMM (local research)", rows, got,
                        [{"text": "AMM preview PR #1269", "url": "https://github.com/Solizardking/Crust/pull/1269"},
                         {"text": "AMM speed PR #1258", "url": "https://github.com/Solizardking/Crust/pull/1258"}],
                        {"summary": "Local research AMM. See native/receipts."}),
        ob,
        _component_card("validator", "Crust validator (scoped replay)", rows, got,
                        [{"text": "Combined validator PR #1295", "url": "https://github.com/Solizardking/Crust/pull/1295"}],
                        {"summary": "Scoped local replay against Agave. Not consensus."}),
        _component_card("lean-client", "Lean client checker", rows, got,
                        [{"text": "research/crust-client", "url": "https://github.com/Solizardking/Crust/tree/main/research/crust-client"}],
                        {"summary": "Checks small state changes apart from the code that made them."}),
        _component_card("launchpad", "Launchpad (Devnet test)", rows, got,
                        [{"text": "launch.crust.trade", "url": "https://launch.crust.trade"}],
                        {"summary": "Devnet test tokens. Mainnet refused."}),
        _component_card("agent-kit", "Agent Kit M0-M2 (local)", rows, got,
                        [{"text": "research/agent-kit", "url": "https://github.com/Solizardking/Crust/tree/main/research/agent-kit"}],
                        {"summary": "Local constitution, journal, CLI and stdio MCP."}),
        contrib,
    ]
    for c in cards:
        if c["id"] == "validator":
            c["reading"] = bank()
            c["scope_note"] = ("Scoped replay only: no whole-bank hash, no voting, no consensus. "
                               "Counts come from the linked status component.")
    return {"schema": "crust/studio-stack/v1", "read_only": True, "generated_at": _now(),
            "components_source": {"url": STACK_COMPONENTS_URL, "ok": got["ok"], "error": got["error"],
                                  "reviewed_on": (got["data"] or {}).get("reviewed_on")
                                  if isinstance(got["data"], dict) else None},
            "cards": cards, "mainnet": False,
            "note": "Read-only view. Unknown or stale never counts as open. No live-price fallback."}
