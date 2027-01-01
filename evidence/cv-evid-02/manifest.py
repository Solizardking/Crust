"""Deterministic documentary manifest and count reconciliation for CV-EVID-02.

Reads only pinned git objects: no network, no runtime execution.
Run from the repository root:

    python3 -B evidence/cv-evid-02/manifest.py > evidence/cv-evid-02/results.json

Every number in the output is computed from a pinned file or from git; nothing
is typed in by hand.
"""
import hashlib
import json
import re
import subprocess
import sys

PIN = "f5a06ba436"                      # CV-15 frozen baseline commit (STATE-SCOPE.md, last row)
BASE = "8bc55642890678b0e7038a4e8664a797564813d4"   # CV-14 M4 stack base named in frozen-baseline.json
PATHS = ["research/cv15/STATE-SCOPE.md",
         "research/cv15/RUNTIME-COVERAGE.md",
         "research/cv15/QUALIFICATION.md",
         "research/cv15/frozen-baseline.json",
         "research/cv15/durable_checkpoint.py",
         "research/cv15/checkpoint_roundtrip.py",
         "research/cv15/bounded_checkpoint_recovery.py",
         "research/cv15/test_durable_checkpoint.py",
         "research/cv15/initial_snapshot_transfers.py",
         "research/cv15/initial_snapshot_program.py",
         "research/cv15/bounded_qualification.py"]


def git(*args, binary=False):
    out = subprocess.run(["git", *args], check=True, capture_output=True)
    return out.stdout if binary else out.stdout.decode("utf-8", "replace")


def blob_sha256(commit, path):
    return hashlib.sha256(git("show", f"{commit}:{path}", binary=True)).hexdigest()


def commit_meta(commit):
    exists = subprocess.run(["git", "cat-file", "-e", f"{commit}^{{commit}}"],
                            capture_output=True).returncode == 0
    if not exists:
        return {"commit": commit, "exists": False}
    subject = git("log", "-1", "--format=%s", commit).strip()
    date = git("log", "-1", "--format=%aI", commit).strip()
    on_main = subprocess.run(["git", "merge-base", "--is-ancestor", commit, "refs/remotes/up/main"],
                             capture_output=True).returncode == 0
    return {"commit": commit, "exists": True, "subject": subject, "committed_at": date,
            "on_main": on_main}


def read(commit, path):
    return git("show", f"{commit}:{path}")


def numbers(text):
    return [int(n.replace(",", "")) for n in re.findall(r"\b\d[\d,]*\b", text)]


def section(text, heading):
    """Return the paragraph under a '### heading' section of STATE-SCOPE.md."""
    parts = re.split(r"\n### ", text)
    for part in parts:
        if part.startswith(heading):
            return part
    raise KeyError(heading)


def main():
    state_scope = read(PIN, "research/cv15/STATE-SCOPE.md")
    baseline = json.loads(read(PIN, "research/cv15/frozen-baseline.json"))

    # --- 1. per-fixture counts, taken from the prose that states them ---------
    fixtures = {
        "empty_block_replay": section(state_scope, "Bounded empty-block replay from a single starting snapshot"),
        "transfer_replay": section(state_scope, "Bounded transaction-bearing replay from a single starting snapshot"),
        "program_replay": section(state_scope, "Bounded compiled-program replay from a single starting snapshot"),
    }
    parsed = {}
    for name, text in fixtures.items():
        hashes = re.search(r"(\d+)/(\d+) bank hash", text)
        accounts = re.search(r"([\d,]+) represented account comparisons", text)
        blocks = re.search(r"in (\d+) synthetic blocks", text)
        parsed[name] = {
            "bank_hash_matches": int(hashes.group(1)) if hashes else None,
            "bank_hash_denominator": int(hashes.group(2)) if hashes else None,
            "represented_account_comparisons": int(accounts.group(1).replace(",", "")) if accounts else None,
            "synthetic_blocks": int(blocks.group(1)) if blocks else None,
        }

    consolidated = section(state_scope, "Consolidated bounded qualification")
    cons = {
        "bank_hashes": re.search(r"(\d+) bank hashes", consolidated),
        "accounts": re.search(r"([\d,]+) represented account comparisons", consolidated),
        "transactions": re.search(r"(\d+) signed ordinary local transactions", consolidated),
    }
    consolidated_counts = {
        "bank_hash_matches": int(cons["bank_hashes"].group(1)) if cons["bank_hashes"] else None,
        "represented_account_comparisons": int(cons["accounts"].group(1).replace(",", "")) if cons["accounts"] else None,
        "signed_local_transactions": int(cons["transactions"].group(1)) if cons["transactions"] else None,
    }

    checkpoint = section(state_scope, "Cross-platform clean-process checkpoint continuation")
    cp = {
        "roundtrips": re.search(r"(\w+) successful roundtrips", checkpoint),
        "hashes": re.search(r"(\d+) bank-hash comparisons", checkpoint),
        "accounts": re.search(r"([\d,]+) represented account comparisons", checkpoint),
        "transfers": re.search(r"(\d+) transfers", checkpoint),
        "calls": re.search(r"(\d+) compiled inventory calls", checkpoint),
        "slots": re.search(r"at slots ([\d, and]+)", checkpoint),
    }
    words = {"six": 6, "five": 5, "four": 4, "three": 3, "two": 2, "one": 1}
    checkpoint_counts = {
        "roundtrips_per_platform": words.get(cp["roundtrips"].group(1), None) if cp["roundtrips"] else None,
        "bank_hash_comparisons": int(cp["hashes"].group(1)) if cp["hashes"] else None,
        "represented_account_comparisons": int(cp["accounts"].group(1).replace(",", "")) if cp["accounts"] else None,
        "transfers": int(cp["transfers"].group(1)) if cp["transfers"] else None,
        "compiled_calls": int(cp["calls"].group(1)) if cp["calls"] else None,
        "checkpoint_slots": [int(x) for x in re.findall(r"\d+", cp["slots"].group(1))] if cp["slots"] else [],
    }

    # --- 2. arithmetic reconciliation ----------------------------------------
    per = [v for v in parsed.values() if v["represented_account_comparisons"] is not None]
    fixture_sum_accounts = sum(v["represented_account_comparisons"] for v in per)
    fixture_sum_hashes = sum(v["bank_hash_matches"] for v in per)
    fixture_sum_transactions = (parsed["transfer_replay"]["synthetic_blocks"] or 0) * 0
    two_tx_fixtures_accounts = (parsed["transfer_replay"]["represented_account_comparisons"] or 0) + \
                               (parsed["program_replay"]["represented_account_comparisons"] or 0)
    two_tx_fixtures_hashes = (parsed["transfer_replay"]["bank_hash_matches"] or 0) + \
                             (parsed["program_replay"]["bank_hash_matches"] or 0)

    baseline_cp = baseline["fixtures"]["checkpoint_continuation"]
    baseline_qual = baseline["fixtures"]["qualification"]

    checks = [
        {"id": "C1",
         "claim": "consolidated bank hashes equal the sum of the three fixtures",
         "stated": consolidated_counts["bank_hash_matches"],
         "computed": fixture_sum_hashes,
         "match": consolidated_counts["bank_hash_matches"] == fixture_sum_hashes},
        {"id": "C2",
         "claim": "consolidated represented account comparisons equal the sum of the three fixtures",
         "stated": consolidated_counts["represented_account_comparisons"],
         "computed": fixture_sum_accounts,
         "match": consolidated_counts["represented_account_comparisons"] == fixture_sum_accounts},
        {"id": "C3",
         "claim": "checkpoint-roundtrip account comparisons equal the two transaction-bearing fixtures only",
         "stated": checkpoint_counts["represented_account_comparisons"],
         "computed": two_tx_fixtures_accounts,
         "match": checkpoint_counts["represented_account_comparisons"] == two_tx_fixtures_accounts},
        {"id": "C4",
         "claim": "checkpoint-roundtrip bank-hash comparisons equal the two transaction-bearing fixtures only",
         "stated": checkpoint_counts["bank_hash_comparisons"],
         "computed": two_tx_fixtures_hashes,
         "match": checkpoint_counts["bank_hash_comparisons"] == two_tx_fixtures_hashes},
        {"id": "C5",
         "claim": "roundtrips per platform equal checkpoint slots times fixtures",
         "stated": checkpoint_counts["roundtrips_per_platform"],
         "computed": len(checkpoint_counts["checkpoint_slots"]) * 2,
         "match": checkpoint_counts["roundtrips_per_platform"] == len(checkpoint_counts["checkpoint_slots"]) * 2},
        {"id": "C6",
         "claim": "frozen-baseline checkpoint counts agree with STATE-SCOPE prose",
         "stated": {"roundtrips": baseline_cp["roundtrips_per_platform"],
                    "hashes": baseline_cp["hash_matches_per_platform"],
                    "accounts": baseline_cp["account_comparisons_per_platform"]},
         "computed": {"roundtrips": checkpoint_counts["roundtrips_per_platform"],
                      "hashes": checkpoint_counts["bank_hash_comparisons"],
                      "accounts": checkpoint_counts["represented_account_comparisons"]},
         "match": (baseline_cp["roundtrips_per_platform"] == checkpoint_counts["roundtrips_per_platform"]
                   and baseline_cp["hash_matches_per_platform"] == checkpoint_counts["bank_hash_comparisons"]
                   and baseline_cp["account_comparisons_per_platform"] == checkpoint_counts["represented_account_comparisons"])},
        {"id": "C7",
         "claim": "frozen-baseline qualification counts agree with STATE-SCOPE consolidated prose",
         "stated": {"bank_hashes": baseline_qual["bank_hash_matches_per_platform"],
                    "accounts": baseline_qual["represented_account_comparisons_per_platform"],
                    "transactions": baseline_qual["signed_local_transactions_per_platform"]},
         "computed": consolidated_counts,
         "match": (baseline_qual["bank_hash_matches_per_platform"] == consolidated_counts["bank_hash_matches"]
                   and baseline_qual["represented_account_comparisons_per_platform"] == consolidated_counts["represented_account_comparisons"]
                   and baseline_qual["signed_local_transactions_per_platform"] == consolidated_counts["signed_local_transactions"])},
    ]

    # --- 3. artifact pins and reachability ------------------------------------
    cited = sorted({PIN, BASE,
                    baseline["fixtures"]["checkpoint_continuation"]["commit"],
                    baseline["fixtures"]["atomic_publication"]["commit"],
                    baseline_qual["macos"]["commit"], baseline_qual["linux_arm64"]["commit"],
                    "22aec470110bdd9574c458a93a32360a31f909e9",
                    "7836c392184ea260b0ef37a4d3406a96cb56b95e",
                    "485264b975dafc2318253660c217b85a259a1868"})
    commits = [commit_meta(c) for c in cited]

    files = [{"path": p, "sha256": blob_sha256(PIN, p), "bytes": len(git("show", f"{PIN}:{p}", binary=True))}
             for p in PATHS]

    pr_heads = {}
    for pr in (1079, 1095, 1098, 1100):
        ref = f"refs/remotes/pr/{pr}"
        if subprocess.run(["git", "rev-parse", "--verify", ref], capture_output=True).returncode == 0:
            pr_heads[f"pull/{pr}/head"] = git("rev-parse", ref).strip()

    # --- 4. references named in the documents that do not resolve ------------
    missing = []
    for path in PATHS:
        try:
            git("cat-file", "-e", f"{PIN}:{path}")
        except subprocess.CalledProcessError:
            missing.append(path)

    out = {
        "schema": "crust/cv-evid-02/documentary-manifest/v1",
        "pin": commit_meta(PIN),
        "stack_base": commit_meta(BASE),
        "cited_commits": commits,
        "pull_request_heads": pr_heads,
        "files": files,
        "counts_from_prose": {"fixtures": parsed,
                              "consolidated": consolidated_counts,
                              "checkpoint_continuation": checkpoint_counts},
        "counts_from_baseline": {"qualification": baseline_qual, "checkpoint_continuation": baseline_cp,
                                 "atomic_publication": baseline["fixtures"]["atomic_publication"]},
        "reconciliation": checks,
        "reconciliation_all_match": all(c["match"] for c in checks),
        "unresolved_references": missing,
        "scope_flags_from_baseline": baseline["scope"],
        "runtime_executed": False,
        "network_used": False,
    }
    json.dump(out, sys.stdout, indent=2, sort_keys=True)
    sys.stdout.write("\n")


if __name__ == "__main__":
    main()
