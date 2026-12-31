"""Shared read-only benchmark freshness for dashboard and MCP; fixed public sources."""
from __future__ import annotations

import copy
from datetime import datetime, timezone
import json
import math
import re
import threading
import time
import urllib.request

ROOT = "https://github.com/Solizardking/Crust"
FEED = "https://raw.githubusercontent.com/Solizardking/Crust/benchmark-data/latest.json"
WORKFLOW = "https://api.github.com/repos/Solizardking/Crust/actions/workflows/benchmark-loop.yml/runs?branch=main&per_page=1"
TTL_SECONDS = 120
MAX_RECEIPT_AGE_SECONDS = 7 * 3600
MAX_BYTES = 512_000
TIMEOUT_SECONDS = 4
_LOCK = threading.Lock()
_CACHE = None
_CACHE_AT = 0.0


class NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, *args, **kwargs):
        return None


def fetch(url):
    if url not in (FEED, WORKFLOW):
        raise ValueError("not an approved benchmark source")
    req = urllib.request.Request(url, headers={"Accept": "application/json", "User-Agent": "crust-benchmark-status"})
    with urllib.request.build_opener(NoRedirect()).open(req, timeout=TIMEOUT_SECONDS) as response:
        data = response.read(MAX_BYTES + 1)
    if len(data) > MAX_BYTES:
        raise ValueError("benchmark response too large")
    return json.loads(data)


def _int(value, minimum=0):
    if type(value) is not int or value < minimum or value > 2**53 - 1:
        raise ValueError("invalid count")
    return value


def _date(value, now):
    if not isinstance(value, str) or not value.endswith("Z"):
        raise ValueError("invalid timestamp")
    stamp = datetime.fromisoformat(value[:-1] + "+00:00")
    age = (now - stamp).total_seconds()
    if age < -60:
        raise ValueError("future timestamp")
    return max(0, int(age))


def _sha(value):
    if not isinstance(value, str) or not re.fullmatch(r"[0-9a-f]{40}", value):
        raise ValueError("invalid commit")
    return value


def receipt(data, now):
    if data["schema"] != "crust/bench-feed/v1" or type(data["passed"]) is not bool:
        raise ValueError("invalid receipt schema")
    run = data["run"]
    run_id, num = _int(run["run_id"], 1), _int(run["run_number"], 1)
    age = _date(run["date"], now)
    lanes = {}
    if not isinstance(data["load"], dict) or not data["load"] or len(data["load"]) > 32:
        raise ValueError("invalid lanes")
    for name, lane in data["load"].items():
        if not re.fullmatch(r"[a-z0-9-]{1,64}", name):
            raise ValueError("invalid lane")
        values = {k: _int(lane[k]) for k in ("transactions", "accepted", "rejected", "mismatches", "cu_max")}
        if values["accepted"] + values["rejected"] != values["transactions"] or values["mismatches"] > values["transactions"]:
            raise ValueError("inconsistent lane counts")
        mean = lane["cu_mean"]
        if type(mean) not in (int, float) or not math.isfinite(mean) or not 0 <= mean <= values["cu_max"]:
            raise ValueError("invalid CU mean")
        values["cu_mean"] = mean
        lanes[name] = values
    total = _int(data["transactions"], 1)
    wrong = sum(v["mismatches"] for v in lanes.values())
    if total != sum(v["transactions"] for v in lanes.values()) or (data["passed"] and wrong):
        raise ValueError("inconsistent receipt totals")
    return {"run_id": run_id, "run_number": num, "commit": _sha(run["commit"]), "date": run["date"],
            "passed": data["passed"], "transactions": total, "wrong_results": wrong, "shards": _int(data["shards"], 1),
            "lanes": lanes, "age_seconds": age, "url": f"{ROOT}/actions/runs/{run_id}"}


def workflow(data, now):
    run = data["workflow_runs"][0]
    if run["head_branch"] != "main" or run["path"] != ".github/workflows/benchmark-loop.yml":
        raise ValueError("wrong workflow")
    status, conclusion = run["status"], run["conclusion"]
    if status not in ("queued", "in_progress", "completed", "waiting", "requested", "pending") or conclusion not in (None, "success", "failure", "cancelled", "action_required", "timed_out", "skipped", "neutral", "stale", "startup_failure"):
        raise ValueError("unknown workflow state")
    rid = _int(run["id"], 1)
    _date(run["updated_at"], now)
    return {"run_id": rid, "run_number": _int(run["run_number"], 1), "commit": _sha(run["head_sha"]),
            "status": status, "conclusion": conclusion, "updated_at": run["updated_at"], "url": f"{ROOT}/actions/runs/{rid}"}


def build_status(fetcher=fetch, now=None):
    now = now or datetime.now(timezone.utc)
    recent, latest = None, None
    try:
        recent = receipt(fetcher(FEED), now)
    except Exception:
        pass
    try:
        latest = workflow(fetcher(WORKFLOW), now)
    except Exception:
        pass
    if recent is None or latest is None:
        status = "unavailable"
    elif recent["age_seconds"] > MAX_RECEIPT_AGE_SECONDS or recent["run_number"] != latest["run_number"] or recent["run_id"] != latest["run_id"] or recent["commit"] != latest["commit"] or latest["status"] != "completed" or latest["conclusion"] != "success" or not recent["passed"]:
        status = "stale"
    else:
        status = "current"
    return {"schema": "crust/benchmark-status/v1", "checked_at": now.isoformat().replace("+00:00", "Z"),
            "status": status, "refresh_seconds": TTL_SECONDS, "receipt_max_age_seconds": MAX_RECEIPT_AGE_SECONDS,
            "latest_published_receipt": recent, "latest_workflow": latest, "feed_url": FEED,
            "workflow_url": ROOT + "/actions/workflows/benchmark-loop.yml", "dashboard": "https://benchmarks.crust.trade",
            "note": "Published local synthetic runtime receipt, not a live network measurement or proof. Current requires matching successful workflow and recent receipt; newer failed or unpublished runs never inherit an old pass."}


def status():
    global _CACHE, _CACHE_AT
    # One refresh per process/TTL even for concurrent dashboard and MCP callers.
    with _LOCK:
        now = time.monotonic()
        if _CACHE is None or now - _CACHE_AT >= TTL_SECONDS:
            _CACHE = build_status()
            _CACHE_AT = time.monotonic()
        return copy.deepcopy(_CACHE)
