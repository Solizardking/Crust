"""Offline accounting only. Read local Git blobs as bytes, never import the subject."""
import argparse
import csv
import hashlib
import json
import os
from pathlib import Path
import subprocess

HERE = Path(__file__).resolve().parent
FORMS = "d65be91303d8499be817a065eadd712f7ed24eaf7310b93be8e3c6d1eae5c0c1"
SOURCES = "b41777e3fdf4a6fce9a12d32fe41ce72535ddee035b49cb1ec06bf21ffe65743"
FIELDS = ("frozen_cv14", "bounded_cv16", "direct", "mixed_eligible",
          "right_slots", "pair_slots", "fixed_tx", "early_bank_tx")


def same(label, actual, expected):
    if actual != expected:
        raise SystemExit(f"{label}: got {actual!r}, expected {expected!r}")


def document(name, digest):
    # Permit CRLF in this review checkout only. Pinned Git blobs use raw bytes.
    data = (HERE / name).read_bytes().replace(b"\r\n", b"\n")
    same(name, hashlib.sha256(data).hexdigest(), digest)
    return data.decode("ascii").splitlines()


def read_receipt(pins):
    env = dict(os.environ, GIT_ALLOW_PROTOCOL="", GIT_NO_LAZY_FETCH="1",
               GIT_NO_REPLACE_OBJECTS="1", GIT_TERMINAL_PROMPT="0")
    receipt = None
    for line in pins:
        digest, spec = line.split()
        blob = subprocess.run(["git", "--no-lazy-fetch", "cat-file", "blob", spec],
                              cwd=HERE, env=env, capture_output=True)
        if blob.returncode:
            raise SystemExit(f"Cannot read local {spec}. Check Git version and PR objects. "
                             + blob.stderr.decode(errors="replace").strip())
        same(spec, hashlib.sha256(blob.stdout).hexdigest(), digest)
        if spec.endswith(":research/cv16/receipt.json"):
            receipt = json.loads(blob.stdout)
    if receipt is None:
        raise SystemExit("Missing receipt pin")
    return receipt


def count_forms():
    rows = list(csv.DictReader(document("forms.csv", FORMS)))
    same("distinct forms", len({r["opcode"] for r in rows}), 113)
    groups = {}
    old_direct, early_overlap, excluded = 0, [], []
    for row in rows:
        family = row["family"]
        old, run, direct, mixed, rights, pairs, tx, early = values = [
            int(row[key]) for key in FIELDS]
        label = row["opcode"]
        same(label + " support", run, int(family != "calls"))
        same(label + " sweep", direct, int(family.startswith(("alu", "branches", "byte_"))))
        skipped = row["operation"] in ("div", "mod") and row["mode"] == "reg"
        same(label + " eligible", mixed, int(direct and not skipped))
        same(label + " samples", (tx, pairs), (12 * direct, 12 * rights))
        old_direct += old * direct
        if direct and not mixed:
            excluded.append(label)
        if early:
            same(label + " preview", (family, old, direct), ("alu64", 0, 1))
            # Source reading: 15 recurs on the right, only 65535 is absent on the left.
            early_overlap.append(early - 1)
        groups.setdefault(family, []).append([1, *values])
    same("frozen in sweep", old_direct, 17)
    same("mixed exclusions", excluded, ["0x3c", "0x3f", "0x9c", "0x9f"])
    same("preview intersections", sorted(early_overlap), [3] * 6 + [5] * 6)
    same("recurring triples", sum(early_overlap), 48)

    report = (HERE / "README.md").read_text(encoding="utf-8").splitlines()
    totals = {}
    groups["Total"] = [row for group in groups.values() for row in group]
    for family, entries in groups.items():
        counts = [sum(col) for col in zip(*entries)]
        line = "| " + " | ".join(map(str, [family, *counts])) + " |"
        same("README row " + family, report.count(line), 1)
        totals[family] = counts
    return totals, report, old_direct, sum(early_overlap)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--pins", action="store_true", help="also require all 16 local Git blobs")
    args = parser.parse_args()
    pins = document("sources.sha256", SOURCES)
    totals, report, old_direct, overlap = count_forms()
    all_forms, frozen, bounded, direct, mixed, rights, pairs, fixed, preview = totals.pop("Total")
    same("scope", (all_forms, frozen, bounded, direct, mixed), (113, 32, 111, 96, 92))
    # Independent family-level count of right-operand positions.
    common = 7 * (13 + 20) + 1
    same("ALU32", totals["alu32"][5], common + 3 * (32 + 40) + 2 * (12 + 17))
    same("ALU64", totals["alu64"][5], common + 3 * (64 + 70) + 2 * (12 + 19))
    same("rights", rights, 506 + 696 + 2 * 11 * (13 + 20) + 2 * 3)
    same("early cases per platform", preview, 6 * 4 + 6 * 6)
    programs = (256 + 1) * 7 * 7 * 13 + 8 + 1
    random_runs = 200 * 3
    tx = fixed + random_runs
    sizes = [min(100, tx - start) for start in range(0, tx, 100)]
    accounts = sum(size + 1 for size in sizes)
    same("batches", sizes, [100] * 17 + [52])
    for label, start, stop in [("1–11", 0, 11), ("12", 11, 12), ("13–17", 12, 17),
                               ("18", 17, 18), ("Total", 0, 18)]:
        count = sum(sizes[start:stop])
        direct_tx = max(0, min(count, fixed - sum(sizes[:start])))
        payers = stop - start
        cells = (direct_tx, count - direct_tx, payers, count + payers)
        line = f"| {label} | " + " | ".join(f"{n:,}" for n in cells) + " |"
        same("README blocks " + label, report.count(line), 1)
    print(f"preview triples {overlap}/{preview}, frozen in sweep {old_direct}, "
          f"outside frozen {direct - old_direct}")
    print(f"forms {bounded}/{all_forms}, frozen {frozen}, direct {direct}, mixed eligible {mixed}")
    print(f"verifier inputs {programs}, pair slots {pairs}, tx {fixed}+{random_runs}={tx}, "
          f"block-end observations {accounts}")
    if not args.pins:
        print("Tables only. Source blobs and receipt NOT checked. Use --pins for reconciliation.")
        return

    receipt = read_receipt(pins)
    inv, ver, ordinary = (receipt[key] for key in ("inventory", "verifier", "ordinary"))
    keys = ("accepted", "run_by_cv14", "run_by_cv16")
    same("families", inv["families"], {k: dict(zip(keys, v[:3])) for k, v in totals.items()})
    same("inventory", (inv["accepted_by_reference"], inv["run_by_cv14"], inv["run_by_cv16"]),
         (all_forms, frozen, bounded))
    same("verifier", (ver["programs"], ver["accepted"] + ver["refused"],
                      ver["instructions_accepted"]), (programs, programs, all_forms))
    same("ordinary", (ordinary["instructions"], ordinary["operand_pairs"], ordinary["random_programs"],
                      ordinary["transactions"], ordinary["accounts_compared"]),
         (direct, pairs, 200, tx, accounts))
    same("author platform", (receipt["platform"], receipt["rust"]), ("linux-x86_64", "1.99.1"))
    for record in (inv, ordinary):
        same("runtime", record["full_runtime_execution"], False)
        same("voting", record["voting"], False)
    same("signatures", ordinary["signatures_checked"], False)
    print(f"{len(pins)} raw blobs matched. Receipt counts agree. No execution results reproduced.")


if __name__ == "__main__":
    main()
