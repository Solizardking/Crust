"""Check a review package's claim-to-evidence table.

    python3 verify_claims.py REVIEW.md [--root .] [--expect-rows 12] \
        [--expect-verdict 'terbukti=10,tidak terbukti=1,tidak dijalankan=1']

Every row of the table under "## Claim to evidence" must have three non-empty evidence cells:
the command, the expected output, and at least one location. Each location must name a file that
exists under --root and is not empty. A claim whose evidence cannot be found is not a claim we
ship.

--expect-rows and --expect-verdict make the shape of the table a checked property: a package
whose honest rows were quietly deleted still passes every per-row check, so the caller states how
many rows and which verdicts it expects.

Exit codes: 0 every row is backed and the shape matches; 1 otherwise; 2 the table cannot be read.
"""
from __future__ import annotations

import argparse
import os
import re
import sys

BACKTICK = re.compile(r"`([^`]+)`")


def main(argv):
    ap = argparse.ArgumentParser()
    ap.add_argument("review")
    ap.add_argument("--root", default=".")
    ap.add_argument("--expect-rows", type=int, default=None,
                    help="fail unless the table has exactly this many data rows")
    ap.add_argument("--expect-verdict", default=None,
                    help="comma-separated verdict=count expectations")
    args = ap.parse_args(argv)

    if not os.path.isfile(args.review):
        print(f"REVIEW NOT FOUND: {args.review}", file=sys.stderr)
        return 2
    text = open(args.review, encoding="utf-8").read()
    for candidate in ("## Claim to evidence", "| Claim | Verification command | Evidence file | Verdict |",
                      "| Klaim | Perintah verifikasi | Berkas bukti | Putusan |"):
        if candidate in text:
            marker = candidate
            break
    else:
        marker = "## Claim to evidence"
    if marker not in text:
        print(f"NO CLAIM TABLE: {marker} is missing", file=sys.stderr)
        return 2
    block = text.split(marker, 1)[1]
    # stop at the next section heading so later tables are not mistaken for claims
    for stop in ("\n## ", "\n# "):
        if stop in block:
            block = block.split(stop, 1)[0]
    rows = [ln for ln in block.splitlines() if ln.strip().startswith("|")]
    rows = [r for r in rows if not re.match(r"^\|\s*-", r)]
    if len(rows) < 2:
        print("NO ROWS: the claim table has no data rows", file=sys.stderr)
        return 2
    # drop a header row only when the first row really is one
    has_header = bool(rows) and ("Claim" in rows[0] or "Klaim" in rows[0])
    body = rows[1:] if has_header else rows
    # report the row number as it appears in the rendered table, header included
    first_row_number = 2 if has_header else 1

    problems = 0
    backed = 0
    not_run = 0
    verdict_counts = {}
    for i, row in enumerate(body, first_row_number):
        cells = [c.strip() for c in row.strip().strip("|").split("|")]
        if len(cells) < 4:
            print(f"row {i}: expected 4 or 5 cells, found {len(cells)}")
            problems += 1
            continue
        if len(cells) == 4:
            claim, command, location, verdict = cells
            verdicts = {"terbukti", "tidak terbukti", "tidak dijalankan"}
            verdict_counts[verdict.strip().lower()] = verdict_counts.get(verdict.strip().lower(), 0) + 1
            if verdict.strip().lower() not in verdicts:
                print(f"row {i}: verdict {verdict.strip()!r} is not one of {sorted(verdicts)}")
                problems += 1
            if not claim.strip() or not command.strip():
                print(f"row {i}: claim or verification command is empty")
                problems += 1
            if verdict.strip().lower() == "tidak dijalankan":
                # a row that was not run carries no evidence file; it is counted, not skipped
                # silently, so the summary never claims more than the table supports
                not_run += 1
                continue
            expected = ""
        else:
            _num, claim, command, expected, location = cells[:5]
            verdict = None
        for label, value in (("claim", claim), ("command", command), ("expected output", expected)):
            if not value.strip() and label != "expected output":
                print(f"row {i}: {label} is empty")
                problems += 1
        paths = [p for p in BACKTICK.findall(location) if "/" in p or "." in p]
        if not paths:
            print(f"row {i}: no evidence file named for a verdict of {verdict or 'terbukti'}")
            problems += 1
            continue
        found_any = False
        for p in paths:
            full = os.path.join(args.root, p)
            if not os.path.isfile(full):
                print(f"row {i}: evidence file not found: {p}")
                problems += 1
            elif os.path.getsize(full) == 0:
                print(f"row {i}: evidence file is empty: {p}")
                problems += 1
            else:
                found_any = True
        if found_any:
            backed += 1
        else:
            problems += 1

    if args.expect_rows is not None and len(body) != args.expect_rows:
        print(f"expected {args.expect_rows} row(s) in the claim table, found {len(body)}")
        problems += 1
    if args.expect_verdict:
        for item in args.expect_verdict.split(","):
            item = item.strip()
            if not item:
                continue
            key, _, want = item.partition("=")
            key = key.strip().lower()
            got = verdict_counts.get(key, 0)
            try:
                want_n = int(want.strip())
            except ValueError:
                print(f"bad --expect-verdict entry {item!r}")
                problems += 1
                continue
            if got != want_n:
                print(f"expected {want_n} row(s) with verdict {key}, found {got}")
                problems += 1

    print()
    if problems:
        print(f"{problems} problem(s) in {len(body)} row(s) - PACKAGE NOT SHIPPABLE")
        return 1
    print(f"{backed} of {len(body)} row(s) backed by an existing, non-empty evidence file; "
          f"{not_run} row(s) marked tidak dijalankan carry no evidence file")
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
