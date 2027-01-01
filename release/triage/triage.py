#!/usr/bin/env python3
"""Sorts every open pull request, every open issue and every bounty row by rules, from one saved snapshot. It changes nothing on GitHub.

    sh release/triage/fetch.sh OWNER/REPO SNAPSHOT
    python3 release/triage/triage.py SNAPSHOT OUT --at 2027-01-01T05:30Z [--related owner/repo=FILE.json]

The rules see facts that a machine can check. They do not judge whether the work is good: READY FOR REVIEW means that nothing here stands in
the way of a reviewer, not that a review happened.
"""
import argparse
from collections import Counter
import csv
import glob
import json
from pathlib import Path
import re
import subprocess

ROOT = Path(__file__).resolve().parents[2]
REPO = "https://github.com/Solizardking/Crust"
#: Read on the issues and written down, with a link to each comment. Nothing in these two files is a finding of the rules.
NOTES = json.loads((Path(__file__).resolve().parent / "notes.json").read_text())
HOLD = json.loads((Path(__file__).resolve().parent / "hold.json").read_text())
AREAS = (("validator", r"^research/(cv|cv_|afterglow|votor|tower|readiness)|crust-svm|validator"), ("oracle and markets", r"percolator|oracle|amm|perps|imperial"), ("security and release", r"^\.github|SECURITY|install\.sh|^release|factory|e2b"),
         ("compiler, SDK and prover", r"^(compiler|sdk|prover|verify|lean|native|stdlib|crustcli|crust|tools)(/|\.|_)|^core\.py"), ("site, Studio and MCP", r"^(site|studio|bounty-site|plugins)"), ("bounties", r"^(bount|BOUNTIES|contributors)"))
PRIORITY = {"validator": "P0", "oracle and markets": "P0", "security and release": "P0", "compiler, SDK and prover": "P1", "site, Studio and MCP": "P1"}


def load(path):
    return json.loads(Path(path).read_text())


def area(files):
    """The area of most files, where tests and documents do not count unless there is nothing else."""
    names = [f for f, *_ in files if not re.search(r"^(tests|docs)/|\.md$", f)] or [f for f, *_ in files]
    found = Counter(next((name for name, pattern in AREAS if re.search(pattern, f)), "docs and research") for f in names)
    return found.most_common(1)[0][0] if found else "docs and research"


def checks(folder, n):
    runs, why = load(folder / "checks" / f"{n}.json"), folder / "why" / f"{n}.json"
    said = Counter(r[3] or r[2] for r in runs)
    if not runs:
        return "none started"
    if said["failure"]:
        # Only the first failure of each pull request was read.
        return "blocked by the billing lock" if why.exists() and any("locked due to a billing issue" in m for m in load(why)) else "failed"
    return "passed" if set(said) <= {"success", "skipped", "neutral"} else "not finished"


def pulls(folder, commit):
    tree = {}
    for line in subprocess.run(["git", "ls-tree", "-r", commit], cwd=ROOT, capture_output=True, text=True, check=True).stdout.splitlines():
        meta, path = line.split("\t", 1)
        tree[path] = meta.split()[2]
    found = {int(n): load(folder / "pr" / f"{n}.json") for n in (folder / "numbers").read_text().split()}
    heads = {d["head"]["ref"]: n for n, d in found.items() if (d["head"]["repo"] or {}).get("full_name") == d["base"]["repo"]["full_name"]}
    rows = []
    for n, d in sorted(found.items(), reverse=True):
        files = load(folder / "files" / f"{n}.json")
        same = sum(f not in tree if how == "removed" else tree.get(f) == blob for f, how, blob in files)
        unsigned = sum(not signed for _, signed, parents in load(folder / "commits" / f"{n}.json") if parents < 2)
        base, blockers = d["base"]["ref"], []
        if d["mergeable"] is False:
            blockers.append("conflict with its base")
        if base != "main" and base not in heads:
            blockers.append(f"its base {base} has no open pull request")
        if base in heads:
            blockers.append(f"after #{heads[base]}")
        if unsigned:
            blockers.append(f"{unsigned} commits without a sign-off")
        state = checks(folder, n)
        if state == "failed":
            blockers.append("a check failed")
        if str(n) in HOLD:
            verdict, action = "HOLD", HOLD[str(n)]
        elif files and same == len(files) == d["changed_files"]:
            verdict, action = "DUPLICATE/SUPERSEDED", "Every file is on main already, byte for byte. The owner or author can close it."
        elif any(b.startswith(("conflict", "its base", "a check")) for b in blockers):
            verdict, action = "NEEDS CORRECTION", "Author: bring it up to date or fix the check."
        elif base in heads:
            verdict, action = "BLOCKED", f"Decide #{heads[base]} first."
        elif unsigned:
            verdict, action = "BLOCKED", "Author: sign off the commits (DCO). Nobody else can."
        else:
            verdict, action = "READY FOR REVIEW", "A reviewer who did not write it."
        where = area(files)
        rows.append({"number": n, "url": f"{REPO}/pull/{n}", "title": HOLD.get(f"{n} title", d["title"]), "author": d["user"]["login"], "draft": d["draft"], "verdict": verdict, "priority": PRIORITY.get(where, "P2"), "area": where,
                     "head": d["head"]["sha"], "base": base, "after": heads.get(base, ""), "files": d["changed_files"], "files_same_as_main": same if len(files) == d["changed_files"] else "",
                     "unsigned_commits": unsigned, "mergeable": {True: "yes", False: "no"}.get(d["mergeable"], "GitHub did not say"), "checks": state, "blockers": "; ".join(blockers), "next_action": action, "updated": d["updated_at"][:10]})
    return rows


def everything(folder):
    return {x["number"]: x for f in glob.glob(str(folder / "all*.json")) for x in load(f)}


def merged(x):
    return bool((x.get("pull_request") or x).get("merged_at"))


def bounties(ledger, known, related, at):
    rows = []
    for s in ledger["slots"]:
        where = re.match(r"https://github.com/([^/]+/[^/]+)/", s.get("issue_url") or "")
        where = where[1] if where else s.get("issue_repo") or ledger["repo"]
        pool = known if where == ledger["repo"] else related.get(where, {})
        issue = pool.get(s["issue"]) if where == ledger["repo"] else None
        mention = re.compile(rf"(?<![\w-]){re.escape(s['slot_id'])}(?![\w-])|(?:#|issues/){s['issue']}\b", re.I)
        who = (s.get("contributor") or "").lower()
        by_name = re.compile(rf"(?<![\w-]){re.escape(s['slot_id'])}(?![\w-])", re.I)         # in another repository the same issue number is another issue
        prs = [x for name, p in {ledger["repo"]: known, **related}.items() for x in p.values() if ("pull_request" in x or "merged_at" in x) and who and x["user"]["login"].lower() == who
               and (mention if name == where else by_name).search(f"{x['title']}\n{x.get('body') or ''}")]
        named = {int(m) for m in re.findall(r"(?:#|pull/)(\d+)", " ".join(str(s.get(k) or "") for k in ("pr_url", "note", "title")))}
        proof = {n: x for n in named if n != s["issue"] and (x := pool.get(n)) and ("pull_request" in x or "merged_at" in x)}
        text = lambda xs: " ".join(f"{x['html_url']} ({'merged' if merged(x) else x['state']})" for x in sorted(xs, key=lambda x: x["number"]))  # noqa: E731
        late = bool(s.get("deadline")) and s["deadline"] < at[:10]
        if s["status"] == "accepted":
            ok = s.get("acceptance_comment_url") or proof or prs
            verdict = "ACCEPTED, NOT PAID" if not s.get("paid_at") else "PAID"
            action, edge = ("Nothing to build. The contributor claims, the owner pays." if ok else "The row names no pull request and no acceptance comment. Find the evidence before a payment."), "owner: payment"
            if not ok:
                verdict = "ACCEPTED, EVIDENCE LINK MISSING"
        elif s["status"] == "open":
            verdict, action, edge = "OPEN", "Nobody has it. No new commitment while funding is unresolved.", "owner: activation"
        elif any(x["state"] == "open" for x in prs):
            verdict, action, edge = "DELIVERED, WAITS FOR REVIEW", "Review the open pull request against the scope in the issue.", "independent reviewer, then owner: acceptance"
        elif any(merged(x) for x in prs):
            verdict, action, edge = "MERGED, WAITS FOR A DECISION", "Compare the merged work with the scope, then accept it or say what is missing.", "owner: acceptance"
        elif prs:
            verdict, action, edge = "CLOSED WITHOUT MERGE", "Ask the contributor whether they go on.", "contributor"
        else:
            verdict, action, edge = "NO PULL REQUEST FOUND", "Past its deadline. The owner decides: extend or release." if late else "The contributor's turn. Do not do it in their name.", "owner: extend or release" if late else "contributor"
        note = NOTES.get(s["slot_id"], {})
        verdict, action, edge = note.get("verdict", verdict), note.get("action", action), note.get("approval", edge)
        rows.append({"slot": s["slot_id"], "verdict": verdict, "stage": s["stage"], "issue": s.get("issue_url") or f"https://github.com/{where}/issues/{s['issue']}", "issue_state": issue["state"] if issue else "not read",
                     "title": s["title"], "contributor": s.get("contributor") or "", "reward_sol": s["reward_sol"], "deadline": s.get("deadline") or "", "accepted_at": s.get("accepted_at") or "",
                     "pull_requests_by_the_contributor": text(prs), "named_in_the_ledger": text(proof.values()), "comments": " ".join(note.get("links", [])), "next_action": action, "approval": edge})
    return rows


def issues(known, ledger):
    slots = {}
    for s in ledger["slots"]:
        if (s.get("issue_url") or ledger["repo"]).find("crust-svm") < 0:
            slots.setdefault(s["issue"], []).append(s)
    out = []
    for n, x in sorted(known.items(), reverse=True):
        if "pull_request" in x or x["state"] != "open":
            continue
        mine = slots.get(n, [])
        state = Counter(s["status"] for s in mine)
        kind = "bounty" if mine else "not in the ledger"
        action = ("Work goes on in the bounty rows." if state["active"] or state["open"] else "Every row is accepted. It can close when they are paid.") if mine else "Needs a person to read it: answer, schedule or close."
        out.append({"number": n, "url": x["html_url"], "title": x["title"], "author": x["user"]["login"], "kind": kind, "rows": " ".join(f"{s['slot_id']}:{s['status']}" for s in mine), "labels": " ".join(l["name"].replace(" ", "-") for l in x["labels"]),
                    "comments": x["comments"], "updated": x["updated_at"][:10], "next_action": action})
    return out


def write(path, rows):
    with path.open("w", newline="") as f:
        out = csv.DictWriter(f, rows[0], lineterminator="\n")
        out.writeheader()
        # A cell that starts like a formula is text, also in a spreadsheet.
        out.writerows({k: f"'{v}" if isinstance(v, str) and v.startswith(("=", "+", "-", "@")) else v for k, v in row.items()} for row in rows)


def table(head, rows):
    clean = lambda v: str(v).replace("|", "\\|").replace("\n", " ").replace("<", "&lt;")  # noqa: E731
    return "\n".join(["| " + " | ".join(head) + " |", "|" + "---|" * len(head), *("| " + " | ".join(clean(v) for v in r) + " |" for r in rows)])


def summary(at, commit, prs, todo, slots):
    link = lambda r: f"[#{r['number']}]({r['url']})"  # noqa: E731
    verdicts, kinds = Counter(r["verdict"] for r in prs), Counter(r["verdict"] for r in slots)
    pick = lambda v: [r for r in prs if r["verdict"] == v]  # noqa: E731
    roots = Counter(r["after"] for r in prs if r["after"])
    sol = lambda rows: sum(r["reward_sol"] for r in rows)  # noqa: E731
    paid = [r for r in slots if r["verdict"] == "PAID"]
    accepted = [r for r in slots if r["stage"].startswith("accepted")]
    return f"""# Everything that is open, {at}

From main `{commit[:12]}`. Made by [triage.py](../triage.py) from one snapshot. **The rules check facts, not quality. READY FOR REVIEW means that nothing here stands in a reviewer's way.** Nothing was closed, merged, accepted or paid for this.

[STATUS.md](STATUS.md) says what is go or no-go and what the owner has to decide. A person writes that one.

| File | Rows |
|---|---:|
| [pull-requests.csv](pull-requests.csv) | {len(prs)} open pull requests |
| [issues.csv](issues.csv) | {len(todo)} open issues |
| [bounties.csv](bounties.csv) | {len(slots)} bounty rows |

## Pull requests

{table(("Verdict", "How many", "P0", "P1", "P2"), [(v, n, *(sum(r["verdict"] == v and r["priority"] == p for r in prs) for p in ("P0", "P1", "P2"))) for v, n in verdicts.most_common()])}

Checks: {", ".join(f"{n} {k}" for k, n in Counter(r["checks"] for r in prs).most_common())}. A check that the billing lock stopped says nothing about the code. {sum(r["unsigned_commits"] > 0 for r in prs)} pull requests have commits without a sign-off, {sum(r["unsigned_commits"] > 0 and r["author"] == "Solizardking" for r in prs)} of them under the owner's account.

### Ready for a reviewer

{table(("", "Title", "Author", "Priority", "Checks"), [(link(r), r["title"], r["author"], r["priority"], r["checks"]) for r in pick("READY FOR REVIEW")])}

### Can close: every file is on main already

{table(("", "Title", "Files"), [(link(r), r["title"], r["files"]) for r in pick("DUPLICATE/SUPERSEDED")])}

### Needs correction

{table(("", "Title", "Author", "Why"), [(link(r), r["title"], r["author"], r["blockers"]) for r in pick("NEEDS CORRECTION")])}

### What unblocks the most

{table(("Decide first", "Title", "Directly behind it"), [(link(r), r["title"], n) for m, n in roots.most_common(12) for r in prs if r["number"] == m])}

### On hold

{table(("", "Why"), [(link(r), r["next_action"]) for r in pick("HOLD")])}

## Bounties

{len(slots)} rows, {sol(slots)} SOL equivalent. Accepted {len(accepted)} ({sol(accepted)}), paid {len(paid)}. Accepted is not paid.

{table(("State", "Rows", "SOL equivalent"), [(v, n, sol([r for r in slots if r["verdict"] == v])) for v, n in kinds.most_common()])}

### Rows that are not accepted yet

{table(("Row", "Title", "Contributor", "State", "Pull requests", "Deadline"), [(f"[{r['slot']}]({r['issue']})", r["title"], r["contributor"], r["verdict"], r["pull_requests_by_the_contributor"], r["deadline"]) for r in slots if not r["stage"].startswith("accepted")])}

A pull request counts for a row only if the row's contributor opened it and it names the row or its issue. So NO PULL REQUEST FOUND can also mean that it names neither.

## Issues

{sum(r["kind"] == "bounty" for r in todo)} belong to bounty rows. {sum(r["kind"] != "bounty" for r in todo)} do not, and need a person to read them:

{table(("", "Title", "Author", "Last change"), [(link(r), r["title"], r["author"], r["updated"]) for r in todo if r["kind"] != "bounty"])}
"""


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("snapshot", type=Path)
    parser.add_argument("out", type=Path)
    parser.add_argument("--at", required=True)
    parser.add_argument("--related", action="append", default=[])
    args = parser.parse_args()
    commit, known = (args.snapshot / "main.sha").read_text().strip(), everything(args.snapshot)
    ledger = json.loads(subprocess.run(["git", "show", f"{commit}:bounties/ledger.json"], cwd=ROOT, capture_output=True, text=True, check=True).stdout)
    related = {name: {x["number"]: x for x in load(file)} for name, file in (r.split("=", 1) for r in args.related)}
    prs, todo, slots = pulls(args.snapshot, commit), issues(known, ledger), bounties(ledger, known, related, args.at)
    args.out.mkdir(parents=True, exist_ok=True)
    for name, rows in (("pull-requests", prs), ("issues", todo), ("bounties", slots)):
        write(args.out / f"{name}.csv", rows)
    (args.out / "README.md").write_text(summary(args.at, commit, prs, todo, slots))
    print(Counter(r["verdict"] for r in prs), Counter(r["verdict"] for r in slots), len(todo), sep="\n")


if __name__ == "__main__":
    main()
