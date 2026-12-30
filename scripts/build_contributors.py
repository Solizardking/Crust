"""Build a public-only contributor directory from the approved ledger."""
from pathlib import Path
import argparse
import html
import json
import re
from urllib.parse import urlparse

ROOT = Path(__file__).resolve().parents[1]
esc = html.escape
HANDLE = re.compile(r"[A-Za-z0-9][A-Za-z0-9-]{0,38}")
REPO_RE = re.compile(r"[A-Za-z0-9._-]+/[A-Za-z0-9._-]+")
PUBLIC_REPOS = {"crust", "crust-svm", "percolator-crust", "pqai", "crypto-notes", "cuda-crust"}

def _is_public_repo(repo_str):
    if not isinstance(repo_str, str) or not REPO_RE.fullmatch(repo_str):
        return False
    owner, name = repo_str.lower().split("/", 1)
    return owner == "solizardking" and name in PUBLIC_REPOS

def public_link(value):
    if not isinstance(value, str):
        return None
    u = urlparse(value)
    if u.scheme != "https" or u.netloc.lower() != "github.com" or u.query:
        return None
    match = re.fullmatch(r"/Solizardking/([A-Za-z0-9._-]+)/(issues|pull)/([1-9][0-9]*)", u.path, re.I)
    if not match or match.group(1).lower() not in PUBLIC_REPOS:
        return None
    if u.fragment and not re.fullmatch(r"issuecomment-[0-9]+", u.fragment):
        return None
    return value

def resolve_public_issue_url(slot, ledger_repo="Solizardking/Crust"):
    """Fail-closed public visibility check matching bounty-site/contributors.mjs."""
    raw_repo = slot.get("issue_repo")
    raw_url = slot.get("issue_url")
    has_repo = raw_repo is not None and raw_repo != ""
    has_url = raw_url is not None and raw_url != ""

    repo_from_field = None
    if has_repo:
        if not isinstance(raw_repo, str) or not REPO_RE.fullmatch(raw_repo):
            return None
        repo_from_field = raw_repo.lower()

    repo_from_url = None
    num_from_url = None
    if has_url:
        if not isinstance(raw_url, str) or "#" in raw_url:
            return None
        safe_url = public_link(raw_url)
        if not safe_url:
            return None
        m = re.fullmatch(r"/([A-Za-z0-9._-]+/[A-Za-z0-9._-]+)/(?:issues|pull)/([1-9][0-9]*)", urlparse(safe_url).path, re.I)
        if not m:
            return None
        repo_from_url = m.group(1).lower()
        num_from_url = int(m.group(2))

    if repo_from_field and repo_from_url and repo_from_field != repo_from_url:
        return None

    slot_issue = slot.get("issue")
    if num_from_url is not None and slot_issue is not None and slot_issue != "":
        try:
            if isinstance(slot_issue, bool) or int(slot_issue) != num_from_url:
                return None
        except (TypeError, ValueError):
            return None

    effective_repo = repo_from_field or repo_from_url or ledger_repo or "Solizardking/Crust"
    if not _is_public_repo(effective_repo):
        return None

    if has_url:
        return raw_url
    if slot_issue is None or isinstance(slot_issue, bool):
        return None
    try:
        issue_num = int(slot_issue)
    except (TypeError, ValueError):
        return None
    if issue_num <= 0:
        return None
    return public_link(f"https://github.com/{effective_repo}/issues/{issue_num}")

def build_from_data(ledger, ref):
    accounts = {}
    login_to_key = {}
    ledger_repo = ledger.get("repo") or "Solizardking/Crust"
    for s in ledger.get("slots", []):
        user = s.get("contributor")
        if not isinstance(user, str) or not HANDLE.fullmatch(user) or s.get("status") not in {"active", "accepted", "paid"}:
            continue
        issue = resolve_public_issue_url(s, ledger_repo)
        if not issue:
            continue
        refs = []
        for candidate in (ref.get("bounty_receipts", {}).get(s["slot_id"]), s.get("pr_url"), s.get("report_comment_url"), s.get("acceptance_comment_url"), s.get("activation_comment_url")):
            safe = public_link(candidate)
            if safe and safe not in refs:
                refs.append(safe)
        status = s["status"]
        if status == "active" and s.get("stage") == "activation_requested":
            status = "conditional"
        entry = {"slot_id": s["slot_id"], "title": s["title"], "issue": issue,
                 "status": status, "reward_sol": s["reward_sol"], "references": refs}
        cid = s.get("contributor_id")
        has_numeric_id = isinstance(cid, int) and not isinstance(cid, bool) and cid > 0
        key = f"id:{cid}" if has_numeric_id else f"login:{user.lower()}"
        if key not in accounts:
            rec = {"github": user, "bounties": [], "community_entries": []}
            if has_numeric_id:
                rec["github_id"] = cid
            accounts[key] = rec
        group = accounts[key]
        if has_numeric_id:
            group["github"] = user
        login_to_key[user.lower()] = key
        group["bounties"].append(entry)
    for entry in ref.get("community_entries", []):
        user = entry["github"]
        if not HANDLE.fullmatch(user) or not public_link(entry["receipt"]):
            raise ValueError("Invalid public community reference")
        key = login_to_key.get(user.lower(), f"login:{user.lower()}")
        group = accounts.setdefault(key, {"github": user, "bounties": [], "community_entries": []})
        group["community_entries"].append({k: entry[k] for k in ("title", "receipt", "status")})
    return {"schema": "crust/contributor-directory/v1", "snapshot": ledger.get("updated_at"),
            "contributors": sorted(accounts.values(), key=lambda x: (x["github"].lower(), x.get("github_id", 0)))}

def build():
    ledger = json.loads((ROOT / "bounties/ledger.json").read_bytes())
    ref = json.loads((ROOT / "contributors/public-references.json").read_bytes())
    return build_from_data(ledger, ref)

def render(data):
    cards=[]
    for c in data["contributors"]:
        user=c["github"]; items=[]
        for s in c["bounties"]:
            refs=" ".join(f'<a href="{esc(x)}">Public record ↗</a>' for x in s["references"])
            items.append(f'<li><strong>{esc(s["title"])}</strong><p>{esc(s["status"])} · {s["reward_sol"]:.2f} SOL commitment · <a href="{esc(s["issue"])}">Bounty ↗</a> {refs}</p></li>')
        for e in c["community_entries"]:
            items.append(f'<li><strong>{esc(e["title"])}</strong><p>Community challenge · no prize · <a href="{esc(e["receipt"])}">Review ↗</a></p></li>')
        cards.append(f'<article class="card searchable"><small>GITHUB CONTRIBUTOR</small><h2><a href="https://github.com/{esc(user)}">@{esc(user)} ↗</a></h2><ul>{"".join(items)}</ul></article>')
    return f'''<!doctype html>
<html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1"><title>Crust Contributors</title><link rel="stylesheet" href="/research.css"><script defer src="/research.js"></script></head>
<body><main><nav><a href="https://crust.trade">🦞 CRUST</a><a href="/research.html">Research</a><a href="https://bounty.crust.trade">Bounties</a><a href="https://bounty.crust.trade/contribute">Contribute</a></nav><header><p class="eyebrow">OPEN SOURCE / COMMUNITY</p><h1>Meet the<br><span>Crustaceans.</span></h1><p>{len(data["contributors"])} public contributor accounts across bounty assignments and credited challenge entries. Public records only, not proof certification. Snapshot: {esc(data["snapshot"] or "")}.</p></header><section><h2>Contributor directory</h2><label for="search">Search GitHub accounts and work</label><input id="search" type="search" placeholder="Search contributors or topics"><p id="search-status" aria-live="polite"></p><div class="grid">{"".join(cards)}</div></section><footer>Accepted means approved for payout coordination, not paid. Public records only; no private contact or wallet details. <a href="/contributors.json">Machine-readable directory ↗</a> · <a href="https://bounty.crust.trade">Live board ↗</a></footer></main></body></html><!-- pragma: allowlist secret -->
'''

def outputs():
    data=build()
    return {"contributors.json":json.dumps(data,indent=2,ensure_ascii=False)+"\n","contributors.html":render(data)}, len(data["contributors"])

def main():
    p=argparse.ArgumentParser();p.add_argument("--check",action="store_true");args=p.parse_args()
    files,count=outputs()
    for name, content in files.items():
        path=ROOT/"site"/name
        if args.check:
            if path.read_text(encoding="utf-8")!=content:raise SystemExit("Stale "+name)
        else:path.write_text(content,encoding="utf-8",newline="\n")
    print(count, "public contributor accounts")
if __name__=="__main__":main()
