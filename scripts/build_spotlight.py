#!/usr/bin/env python3
"""Build site/spotlight.json: public GitHub evidence for the Creator Spotlight.

The Creator Spotlight (site/hall-of-fame.js) ranks contributors from the canonical
live source https://bounty.crust.trade/api/contributors, falling back to the dated
repository snapshot site/contributors.json. This file only *enriches* those rows
with per-slot public evidence: track, acceptance date, linked implementation PR and
whether GitHub reports that PR as merged.

Inputs (all public, no secrets, no token):
  bounties/ledger.json              canonical ledger (slot status, dates, pr_url)
  site/contributors.json            generated public directory (allowlisted links)
  https://api.github.com            unauthenticated REST, bounded + cached

Only public fields are copied. Wallets, X handles, notes, claim stages, payout
fields and transaction signatures are never written. Output is deterministic for
the same inputs and GitHub cache, apart from the recorded fetch timestamps.

Usage:
  python3 scripts/build_spotlight.py            # refresh GitHub cache if older than --max-age-hours, write
  python3 scripts/build_spotlight.py --offline  # never touch the network; reuse the cache
  python3 scripts/build_spotlight.py --check    # offline; exit 1 if site/spotlight.json is stale
"""
from pathlib import Path
from datetime import datetime, timezone
from urllib.parse import urlparse
from urllib.request import Request, urlopen
from urllib.error import HTTPError, URLError
import argparse
import hashlib
import json
import re
import sys
import time

ROOT = Path(__file__).resolve().parents[1]
HANDLE = re.compile(r"[A-Za-z0-9][A-Za-z0-9-]{0,38}")
PUBLIC_REPOS = {"crust", "crust-svm", "percolator-crust", "pqai", "crypto-notes", "cuda-crust"}
PR_RE = re.compile(r"^https://github\.com/(Solizardking)/([\w.-]+)/pull/([0-9]+)$", re.I)
ISSUE_URL_RE = re.compile(r"^https://github\.com/([\w.-]+/[\w.-]+)/issues/\d+$")
STATUSES = {"paid", "accepted", "active", "conditional"}
API = "https://api.github.com"
MAX_PAGES_PER_REPO = 15
MAX_REQUESTS = 40
CACHE_PATH = ROOT / "contributors" / "spotlight-github-cache.json"
OUT_PATH = ROOT / "site" / "spotlight.json"

# Track labels are derived from the slot_id prefix only. Unknown prefixes are
# shown as "Other" rather than guessed.
TRACKS = {
    "CV": "Validator", "STK": "Validator", "SVM": "Validator", "SVMN": "Validator", "DEFAI": "Validator",
    "PO": "Oracle", "PL": "Oracle", "GOV": "Oracle", "PERPS": "Oracle", "R3": "Oracle",
    "CC": "Compiler", "COMP": "Compiler", "CPP": "Compiler", "PERF": "Compiler", "CA": "Compiler",
    "DOCS": "Documentation", "R17": "Documentation", "WINDOWS": "Documentation",
    "PQ": "Post-quantum", "BTC": "Bitcoin", "CL": "Bitcoin", "CUDA": "GPU",
    "MB": "Ecosystem", "MPL": "Ecosystem", "PUMP": "Ecosystem", "JUP": "Ecosystem", "MET": "Ecosystem",
    "RAY": "Ecosystem", "LIB": "Ecosystem",
    "CQ": "Query", "BOT": "Tooling", "BUILD": "Tooling", "RC1": "Tooling", "ACT": "Tooling",
    "IMP": "Research", "BS": "Research", "RERUN": "Research",
    "SB": "Benchmarks", "DGP": "Benchmarks",
}


def public_link(value):
    """Same allowlist as scripts/build_contributors.py."""
    if not isinstance(value, str):
        return None
    u = urlparse(value)
    if u.scheme != "https" or u.netloc != "github.com" or u.query:
        return None
    m = re.fullmatch(r"/Solizardking/([\w.-]+)/(issues|pull)/[0-9]+", u.path, re.I)
    if not m or m.group(1).lower() not in PUBLIC_REPOS:
        return None
    if u.fragment and not re.fullmatch(r"issuecomment-[0-9]+", u.fragment):
        return None
    return value


def public_pr(value):
    if not isinstance(value, str):
        return None
    m = PR_RE.match(value)
    if not m or m.group(2).lower() not in PUBLIC_REPOS:
        return None
    return "https://github.com/Solizardking/%s/pull/%s" % (m.group(2), m.group(3))


def is_public(slot, ledger):
    from_url = None
    if isinstance(slot.get("issue_url"), str):
        m = ISSUE_URL_RE.match(slot["issue_url"])
        from_url = m.group(1) if m else None
    repo = str(slot.get("issue_repo") or from_url or ledger.get("repo") or "Solizardking/Crust").lower().split("/")
    return len(repo) == 2 and repo[0] == "solizardking" and repo[1] in PUBLIC_REPOS


def public_ledger_version(ledger):
    """Hash only public slot evidence fields; never claim/payout secrets.
    Canonical UTF-8 compact JSON of sorted arrays, mirrored by contributors.mjs.
    """
    fields = ("slot_id", "contributor", "accepted_at", "title", "issue")
    rows = []
    for slot in ledger.get("slots", []):
        login = slot.get("contributor")
        if not isinstance(login, str) or not HANDLE.fullmatch(login) or slot.get("status") not in ("active", "accepted", "paid") or not is_public(slot, ledger):
            continue
        status = slot["status"]
        if status == "active" and slot.get("stage") == "activation_requested":
            status = "conditional"
        scalar = [slot.get(k) if isinstance(slot.get(k), (str, int)) and not isinstance(slot.get(k), bool) else None for k in fields]
        rows.append([*scalar, status, *[public_link(slot.get(k)) for k in ("issue_url", "pr_url", "acceptance_comment_url", "activation_comment_url", "report_comment_url")]])
    rows.sort(key=lambda row: row[0] or "")
    encoded = json.dumps(rows, separators=(",", ":"), ensure_ascii=False).encode("utf-8")
    return hashlib.sha256(encoded).hexdigest()


def iso_date(value):
    if not isinstance(value, str) or not value:
        return None
    try:
        datetime.fromisoformat(value.replace("Z", "+00:00"))
    except ValueError:
        return None
    return value


def now_iso():
    return datetime.now(timezone.utc).replace(microsecond=0).isoformat().replace("+00:00", "Z")


class Fetcher:
    """Bounded, unauthenticated GitHub reader with backoff. Never sends credentials."""

    def __init__(self, max_requests=MAX_REQUESTS, opener=None, sleep=time.sleep):
        self.requests = 0
        self.max_requests = max_requests
        self.opener = opener or urlopen
        self.sleep = sleep
        self.log = []

    def get(self, url):
        assert url.startswith(API + "/repos/Solizardking/"), url
        delay = 2.0
        for attempt in range(3):
            if self.requests >= self.max_requests:
                raise RuntimeError("request budget exhausted")
            self.requests += 1
            req = Request(url, headers={"Accept": "application/vnd.github+json",
                                        "User-Agent": "crust-creator-spotlight-generator",
                                        "X-GitHub-Api-Version": "2022-11-28"})
            try:
                with self.opener(req, timeout=20) as resp:
                    body = resp.read(8 * 1024 * 1024)
                    remaining = resp.headers.get("X-RateLimit-Remaining")
                    self.log.append({"url": url, "status": resp.status})
                    data = json.loads(body)
                    if remaining is not None and remaining.isdigit() and int(remaining) <= 1:
                        raise RuntimeError("rate limit nearly exhausted")
                    return data
            except HTTPError as e:
                self.log.append({"url": url, "status": e.code})
                if e.code in (403, 429) and attempt < 2:
                    ra = e.headers.get("Retry-After") if e.headers else None
                    wait = min(60.0, float(ra)) if ra and ra.isdigit() else delay
                    self.sleep(wait)
                    delay *= 2
                    continue
                raise
            except (URLError, TimeoutError) as e:
                self.log.append({"url": url, "status": "network-error"})
                if attempt < 2:
                    self.sleep(delay)
                    delay *= 2
                    continue
                raise
        raise RuntimeError("unreachable")


def refresh_cache(repos, fetcher):
    pulls = {}
    complete = True
    errors = []
    for repo in sorted(repos):
        for page in range(1, MAX_PAGES_PER_REPO + 1):
            url = "%s/repos/Solizardking/%s/pulls?state=all&per_page=100&page=%d" % (API, repo, page)
            try:
                rows = fetcher.get(url)
            except Exception as e:  # noqa: BLE001 - record and keep going with partial data
                complete = False
                errors.append("%s page %d: %s" % (repo, page, type(e).__name__))
                break
            if not isinstance(rows, list):
                complete = False
                errors.append("%s page %d: unexpected shape" % (repo, page))
                break
            for pr in rows:
                if not isinstance(pr, dict) or not isinstance(pr.get("number"), int):
                    continue
                key = "Solizardking/%s#%d" % (repo, pr["number"])
                user = pr.get("user") if isinstance(pr.get("user"), dict) else {}
                pulls[key] = {
                    "state": pr.get("state") if pr.get("state") in ("open", "closed") else None,
                    "merged": bool(pr.get("merged_at")),
                    "merged_at": iso_date(pr.get("merged_at")),
                    "draft": bool(pr.get("draft")),
                    "author": user.get("login") if isinstance(user.get("login"), str) and HANDLE.fullmatch(user["login"]) else None,
                }
            if len(rows) < 100:
                break
        else:
            complete = False
            errors.append("%s: page cap reached" % repo)
    return {"schema": "crust/spotlight-github-cache/v1", "fetched_at": now_iso(), "authenticated": False,
            "requests": fetcher.requests, "complete": complete, "errors": errors, "pulls": pulls}


def load_json(path):
    return json.loads(Path(path).read_bytes())


def build(ledger, directory, cache):
    dir_by_slot = {}
    community = {}
    for c in directory.get("contributors", []):
        h = c.get("github")
        if not isinstance(h, str) or not HANDLE.fullmatch(h):
            continue
        for b in c.get("bounties", []):
            if isinstance(b, dict) and isinstance(b.get("slot_id"), str):
                dir_by_slot[b["slot_id"]] = b
        if c.get("community_entries"):
            community[h.lower()] = [e for e in c["community_entries"] if isinstance(e, dict) and public_link(e.get("receipt"))]

    pulls = (cache or {}).get("pulls", {})
    people = {}
    ids = {}
    for s in ledger.get("slots", []):
        login = s.get("contributor")
        if not isinstance(login, str) or not HANDLE.fullmatch(login) or s.get("status") not in ("active", "accepted", "paid"):
            continue
        if not is_public(s, ledger):
            continue
        d = dir_by_slot.get(s.get("slot_id"))
        if d is None:
            continue  # directory is the allowlisted public record; skip anything it does not list
        status = s["status"]
        if status == "active" and s.get("stage") == "activation_requested":
            status = "conditional"
        if d.get("status") in STATUSES:
            status = d["status"]
        prefix = str(s["slot_id"]).split("-")[0]
        pr_url = public_pr(s.get("pr_url"))
        pr = None
        if pr_url:
            m = PR_RE.match(pr_url)
            meta = pulls.get("Solizardking/%s#%s" % (m.group(2), m.group(3)))
            pr = {"url": pr_url, "github": "unknown"}
            if isinstance(meta, dict):
                pr["github"] = "merged" if meta.get("merged") else ("draft" if meta.get("draft") else meta.get("state") or "unknown")
                if meta.get("merged_at"):
                    pr["merged_at"] = meta["merged_at"]
                if meta.get("author"):
                    pr["author"] = meta["author"]
                    pr["author_matches_contributor"] = meta["author"].lower() == login.lower()
        refs = [r for r in d.get("references", []) if public_link(r)]
        entry = {
            "slot_id": s["slot_id"],
            "title": d.get("title") if isinstance(d.get("title"), str) else "",
            "status": status,
            "track": TRACKS.get(prefix, "Other"),
            "issue": public_link(d.get("issue")),
            "accepted_at": iso_date(s.get("accepted_at")) if status in ("accepted", "paid") else None,
            "evidence": "implementation_pr" if pr_url else "documentary",
            "references": refs,
        }
        if pr:
            entry["pr"] = pr
        key = login.lower()
        p = people.setdefault(key, {"github": login, "slots": {}})
        p["slots"].setdefault(s["slot_id"], entry)  # distinct slot ids only
        cid = s.get("contributor_id")
        if isinstance(cid, int) and not isinstance(cid, bool) and cid > 0:
            ids.setdefault(key, set()).add(cid)

    out = []
    for key in sorted(set(people) | set(community)):
        p = people.get(key, {"github": None, "slots": {}})
        handle = p["github"]
        if handle is None:
            for c in directory.get("contributors", []):
                if isinstance(c.get("github"), str) and c["github"].lower() == key:
                    handle = c["github"]
        row = {"github": handle}
        if len(ids.get(key, ())) == 1:
            row["github_id"] = next(iter(ids[key]))
        row["slots"] = sorted(p["slots"].values(), key=lambda e: e["slot_id"])
        row["community_entries"] = [
            {"title": e.get("title", ""), "receipt": e["receipt"], "status": e.get("status", "")}
            for e in community.get(key, [])
        ]
        out.append(row)

    gh = {"source": API, "authenticated": False, "status": "unavailable", "fetched_at": None}
    if cache:
        gh["fetched_at"] = cache.get("fetched_at")
        gh["status"] = "ok" if cache.get("complete") else "partial"
        gh["requests"] = cache.get("requests")
    return {
        "schema": "crust/creator-spotlight/v1",
        "ledger_updated_at": ledger.get("updated_at"),
        "ledger_version": public_ledger_version(ledger),
        "directory_snapshot": directory.get("snapshot"),
        "sources": {
            "canonical_live": "https://bounty.crust.trade/api/contributors",
            "fallback_snapshot": "/contributors.json",
            "ledger": "bounties/ledger.json",
            "github": gh,
        },
        "methodology": {
            "default_rank": "Distinct accepted award slots (paid slots are accepted awards that were later paid, and are shown separately). Ties share a rank (competition ranking: 1, 2, 2, 4).",
            "tie_break_display_order": "More active slots first, then GitHub handle A-Z (case-insensitive). Display order only; tied contributors keep the same rank.",
            "week": "Accepted slots whose ledger accepted_at falls within the 7 days before the data timestamp.",
            "merged_prs": "Distinct linked implementation PRs (ledger pr_url) that GitHub reports as merged.",
            "not_used": "Raw commit counts, stars, followers and X handles are not used.",
        },
        "contributors": out,
    }


def dumps(data):
    return json.dumps(data, indent=1, ensure_ascii=False, sort_keys=False) + "\n"


def cached_evidence(ledger, *, refresh=False, max_age_hours=6.0):
    """Read the committed cache; optionally attempt one bounded public refresh.

    The sync/check path can regenerate ledger evidence entirely offline.
    A failed refresh is recorded as incomplete, never promoted to fresh or complete
    from old data. The public client withholds merge rankings for stale/partial
    caches. Refreshing only after max_age_hours bounds API calls across sync runs.
    """
    cache = load_json(CACHE_PATH) if CACHE_PATH.exists() else None
    if not refresh:
        return cache
    fresh = False
    if cache and cache.get("fetched_at"):
        try:
            age = datetime.now(timezone.utc) - datetime.fromisoformat(cache["fetched_at"].replace("Z", "+00:00"))
            fresh = 0 <= age.total_seconds() < max_age_hours * 3600
        except (ValueError, TypeError):
            pass
    if fresh:
        return cache
    repos = set()
    for s in ledger.get("slots", []):
        pr = public_pr(s.get("pr_url"))
        if pr:
            repos.add(PR_RE.match(pr).group(2))
    f = Fetcher()
    new = refresh_cache(repos, f)
    # Partial responses are honestly incomplete. Don't keep stale old states
    # under a freshly timestamped successful cache or retry on every event.
    content = dumps(new)
    if not CACHE_PATH.exists() or CACHE_PATH.read_text(encoding="utf-8") != content:
        CACHE_PATH.parent.mkdir(parents=True, exist_ok=True)
        CACHE_PATH.write_text(content, encoding="utf-8", newline="\n")
    print("github: %d requests, complete=%s, errors=%s" % (f.requests, new["complete"], new["errors"]))
    return new


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--offline", action="store_true")
    ap.add_argument("--check", action="store_true")
    ap.add_argument("--max-age-hours", type=float, default=6.0)
    args = ap.parse_args(argv)
    ledger = load_json(ROOT / "bounties/ledger.json")
    directory = load_json(ROOT / "site/contributors.json")
    cache = cached_evidence(ledger, refresh=not (args.offline or args.check), max_age_hours=args.max_age_hours)

    data = build(ledger, directory, cache)
    text = dumps(data)
    if args.check:
        current = OUT_PATH.read_text(encoding="utf-8") if OUT_PATH.exists() else ""
        if current != text:
            print("Stale site/spotlight.json", file=sys.stderr)
            return 1
        print("site/spotlight.json is current")
        return 0
    OUT_PATH.write_text(text, encoding="utf-8", newline="\n")
    print("%d contributor accounts enriched" % len(data["contributors"]))
    return 0


if __name__ == "__main__":
    sys.exit(main())
