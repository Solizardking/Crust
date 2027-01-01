"""Every program, library file and specification of this repository, with the evidence it has and the evidence it lacks.

    python3 catalog.py check     compile everything again and compare with catalog.json. Seconds
    python3 catalog.py prove     the same, and prove every program and specification again. Needs Z3 and Lean. Minutes
    python3 catalog.py write     do all of it and write catalog.json and README.md
    python3 catalog.py find WORD programs and library functions with this word in the name, group, words or instructions
"""
import hashlib
import json
from pathlib import Path
import re
import subprocess
import sys
import tempfile

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
sys.path[:0] = [str(ROOT), str(ROOT / "sdk/python")]
URL = "https://github.com/Solizardking/Crust/blob/main/"
GROUPS = {
    "People and work": ("attendance", "classroom_poll", "library_loan", "lab_quota", "two_person_rule", "task_status", "ticket_reservation"),
    "Scores and games": ("score_card", "set_scoreboard", "tournament"),
    "Records and proofs": ("document_versions", "evidence_status", "key_vault", "shrincs_signer"),
    "Counting and arithmetic": ("counter", "piggy_bank", "price_quote", "unit_converter", "swap_pool"),
    "Money, on a test network only": ("agent_budget", "escrow", "token_escrow", "pay_once", "launch_curve", "rescue_refund"),
}
ABOUT = {
    "attendance": "Each person checks in once per session, and never more than the seats",
    "classroom_poll": "One wallet, one ballot, and the three sums are always all ballots. Not for elections",
    "counter": "Counts up. Only its owner can, and a reset is counted too",
    "document_versions": "The newest hash of a text. Nobody overwrites a version they did not see",
    "evidence_status": "Recorded, repeated or withdrawn. The author can never be the reviewer",
    "lab_quota": "Minutes on a shared machine, never more than the cap in one window",
    "library_loan": "One thing that is with one person or with nobody",
    "price_quote": "Amount times price, rounded down and up. No orders, no market",
    "score_card": "Count, sum, best, worst and mean of some marks. Fictional",
    "tournament": "A knockout for four. Only winners get to the last match",
    "two_person_rule": "Nothing is agreed until a second person says yes to the same text",
    "unit_converter": "Changes the decimals of an amount, and keeps what does not fit",
    "agent_budget": "An AI agent can never spend more than its owner allowed",
    "escrow": "SOL goes to the seller, or back to the buyer",
    "key_vault": "Remembers the post-quantum keys of a wallet. No number works twice",
    "launch_curve": "A token launch with a price curve",
    "pay_once": "A fund that pays each invoice once",
    "piggy_bank": "Add coins, but never past the cap you chose",
    "rescue_refund": "A refund: not too early, the exact sum, at most once",
    "set_scoreboard": "Who won the set? Two points ahead, and then nothing changes",
    "shrincs_signer": "A counter for a signer that may never use a number twice",
    "swap_pool": "The books of a swap pool. It holds no tokens",
    "task_status": "A task moves from draft to done, and only along allowed steps",
    "ticket_reservation": "Seats held and sold never exceed the hall",
    "token_escrow": "The escrow for USDC and other SPL tokens",
    "agent_permit": "May this helper act for this agent right now?",
    "api_call": "An API call that needs a fitting payment",
    "delivery_vs_payment": "Asset against money, both or neither",
    "tokenized_asset": "Only listed parties may hold the asset",
    "usdc_checkout": "A checkout that takes one exact USDC payment",
    "x402_release": "When an x402 escrow may be paid out",
    "x402_settlement": "When an x402 payment may be made, paid back or noted",
    "amounts": "Checked sums, and ranges",
    "bounded_state": "Limits, hundredths of a percent, quotas and epochs",
    "chains": "One set of words for several chains",
    "math": "Whole-number math for money",
    "policy": "Exactly one combination may be chosen",
    "pq": "What a post-quantum check has to say",
    "pq_registry": "The verdict for an intent in the key registry",
    "receipt": "The fixed parts of a verification receipt",
    "solana_types": "Solana units and sizes",
    "token": "Token arithmetic for transfers",
    "token_supply": "Token arithmetic for mint and burn",
}


def sha(data):
    return hashlib.sha256(data).hexdigest()


def program(path, prove):
    from compiler.program import parse_program
    from compiler.program_sbpf import compile_program
    text, name = path.read_text(encoding="utf-8"), path.stem
    builds = {mode: compile_program(text, "both", mode == "optimized").elf for mode in ("plain", "optimized")}
    row = {"kind": "program", "compiled": {m: {"bytes": len(e), "sha256": sha(e)} for m, e in builds.items()}, "instructions": [i.name for i in parse_program(text).instructions]}
    cases = [c for c in json.loads((ROOT / "tools/negative-tests.json").read_text())["cases"] if c["good"]["path"] == str(path.relative_to(ROOT))]
    lives = {(p["program"], p["elf_sha256"]): p for p in json.loads((HERE / "lives.json").read_text())["programs"]}
    found = [lives.get((name, sha(e))) for e in builds.values()]
    row["broken_copies"] = sum(len(c["variants"]) for c in cases)
    row["whole_lives"] = sum(p["calls"] for p in found if p and not p["different"])
    guards = json.loads((HERE / "guards.json").read_text())["programs"].get(name, {})
    row["checks"] = {"in_the_source": guards["checks"], "a_rule_notices": guards["checks"] - len(guards["not_noticed"])} if guards.get("source_sha256") == sha(text.encode()) else "not run"
    row["group"] = next(g for g, names in GROUPS.items() if name in names)
    replays = json.loads((ROOT / "evidence/passports/replays.json").read_text())["replays"]
    row["repeated"] = [{"by": r["by"], "where": r["platform"], "what": r["matched"], "review": r["review_url"]} for r in replays if r["artifact_sha256"] in {sha(e) for e in builds.values()} and not r["withdrawn"]]
    if prove:
        from verify.program import prove_program
        row["proof"] = {"checker": "Z3, on the compiled bytes"}
        for mode in ("plain", "optimized") if row["whole_lives"] else ("plain",):
            got = prove_program(text, jobs=3, optimize=mode == "optimized")
            assert got["elf_sha256"] == row["compiled"][mode]["sha256"]
            row["proof"][mode] = {"status": got["status"], "rules": len(got["rules"])}
        if cases:
            row["proof"]["broken_copies_refused"] = all(subprocess.run([sys.executable, "-B", "tools/negative_tests.py", "--case", c["name"]], cwd=ROOT, capture_output=True, timeout=900).returncode == 0 for c in cases)
    return row


def specification(path, prove):
    row = {"kind": "specification"}
    if prove:
        with tempfile.TemporaryDirectory() as folder:
            out = Path(folder) / "receipt.json"
            subprocess.run([sys.executable, "-B", "crust", "prove", str(path.relative_to(ROOT)), "--out", str(out)], cwd=ROOT, capture_output=True, timeout=600)
            got = json.loads(out.read_text())["summary"]
        row["proof"] = {"checker": "Lean, about a model of the chain", "model": {"status": "proved" if got["verified"] else "not proved", "rules": got["proved"]}}
    return row


def library(path, _):
    from compiler.parser import parse_source
    text = path.read_text(encoding="utf-8")
    parse_source(text)
    return {"kind": "library", "functions": re.findall(r"^\s*(?:pub\s+)?fn (\w+)", text, re.M), "tests": sorted(t.name for t in (ROOT / "tests").glob("test_*.py") if re.search(rf"stdlib\W{{1,8}}{path.stem}\.crust|load_stdlib\(\"{path.stem}\"", t.read_text(encoding="utf-8")))}


PLACES = (("examples/programs/*.crust", program), ("examples/programs/set_scoreboard/set_scoreboard.crust", program), ("chains/demos/*.crust", specification), ("stdlib/*.crust", library))


def collect(prove):
    rows = []
    for pattern, kind in PLACES:
        for path in sorted(ROOT.glob(pattern)):
            text = path.read_bytes()
            rows.append({"name": path.stem, "file": str(path.relative_to(ROOT)), "about": ABOUT[path.stem], "source_sha256": sha(text), **kind(path, prove)})
            print(rows[-1]["name"], rows[-1].get("proof", ""), file=sys.stderr, flush=True)
    return rows


def page(rows):
    link = lambda r: f"[{r['name']}]({'../../' + r['file']})"
    lines = [(HERE / "top.md").read_text(), "## Programs"]
    for group in GROUPS:
        lines += ["", f"### {group}", "", "| | | Proved rules | Checks a rule notices | Broken copies refused | Calls in whole lives | Repeated by somebody else | Bytes |", "|---|---|---:|---:|---:|---:|---|---:|"]
        for r in rows:
            if r["kind"] == "program" and r["group"] == group:
                proof, lives = r["proof"]["plain"], f"{r['whole_lives']:,}" if r["whole_lives"] else "not run"
                others = ", ".join(f"[{x['by']}]({x['review']})" for x in r["repeated"]) or "no record"
                checks = r["checks"] if r["checks"] == "not run" else f"{r['checks']['a_rule_notices']} of {r['checks']['in_the_source']}"
                lines.append(f"| {link(r)} | {r['about']} | {proof['rules'] if proof['status'] == 'proved' else '**not proved**'} | {checks} | "
                             f"{r['broken_copies'] if r['proof'].get('broken_copies_refused') else 'none'} | {lives} | {others} | {r['compiled']['plain']['bytes']:,} |")
    lines += ["", "## Specifications", "", "Rules about a model of a chain, checked by Lean. They say nothing about compiled bytes.", "", "| | | Proved statements |", "|---|---|---:|"]
    lines += [f"| {link(r)} | {r['about']} | {r['proof']['model']['rules'] if r['proof']['model']['status'] == 'proved' else '**not proved**'} |" for r in rows if r["kind"] == "specification"]
    lines += ["", "## Library", "", "Small functions to use in your own program. They have no proof of their own. A program that uses one is proved together with it.", "", "| | | Functions | Files in tests/ that read it |", "|---|---|---:|---:|"]
    lines += [f"| {link(r)} | {r['about']} | {len(r['functions'])} | {len(r['tests']) or '**none**'} |" for r in rows if r["kind"] == "library"]
    return "\n".join(lines) + "\n"


def without_proof(rows):
    return [{k: v for k, v in r.items() if k != "proof"} for r in rows]


def find(word):
    rows = json.loads((HERE / "catalog.json").read_text())["programs"]
    hits = [r for r in rows if word.lower() in json.dumps([r["name"], r["about"], r.get("group"), r.get("instructions"), r.get("functions")]).lower()]
    for r in hits:
        print(f"{r['file']}  ({r.get('group', r['kind'])})\n    {r['about']}")
    return 0 if hits else print("nothing found") or 1


def main(word):
    new = collect(word != "check")
    if word == "write":
        (HERE / "catalog.json").write_text(json.dumps({"schema": "crust/program-catalog/v1", "security_review": "none", "on_a_network": "not checked here", "programs": new}, indent=1) + "\n")
        (HERE / "README.md").write_text(page(new))
        return 0
    old = json.loads((HERE / "catalog.json").read_text())["programs"]
    bad = [] if (without_proof(new) == without_proof(old) if word == "check" else new == old) else ["catalog.json is out of date"]
    bad += [] if (HERE / "README.md").read_text() == page(old) else ["README.md is not what catalog.json gives"]
    print("\n".join(bad) or f"{len(old)} entries are right" + (". Nothing was proved again" if word == "check" else ", and proved again"))
    return len(bad)


if __name__ == "__main__":
    if sys.argv[1:2] == ["find"] and len(sys.argv) == 3:
        raise SystemExit(find(sys.argv[2]))
    if sys.argv[1:] not in (["check"], ["prove"], ["write"]):
        raise SystemExit(__doc__)
    raise SystemExit(main(sys.argv[1]))
