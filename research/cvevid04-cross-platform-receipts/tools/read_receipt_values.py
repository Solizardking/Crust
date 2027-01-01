"""Read the headline replay numbers straight out of the two receipts, with no help from the
comparison tool.

    python3 read_receipt_values.py evidence/receipt-mac.json evidence/receipt-linux.json

compare_receipts.py is the tool under review when a claim is about the receipts; if the only
reader of a number is the tool that compares them, a doctored tool can make the number say
anything and every check still passes. This reader takes the five values directly from the JSON
with json.load and prints them per side, so the comparison tool has to agree with an independent
reader.

Exit codes: 0 both receipts were read and every value is present; 1 a value is missing or the two
sides disagree; 2 a file cannot be read.
"""
from __future__ import annotations

import json
import sys

# (label, dotted path or count-expression)
FIELDS = [
    ("main_stream_10000.records", ("main_stream_10000", "records")),
    ("main_stream_10000.mismatches", ("main_stream_10000", "mismatches")),
    ("main_stream_10000.two_phase_restart_points", ("main_stream_10000", "two_phase_restart_points")),
    ("multi_stream_suite.total_records", ("multi_stream_suite", "total_records")),
    ("multi_stream_suite.streams", ("multi_stream_suite", "streams")),
    ("negative_controls.cases", ("negative_controls", "cases")),
]


def get(doc, path):
    cur = doc
    for part in path:
        if not isinstance(cur, dict) or part not in cur:
            return None
        cur = cur[part]
    return cur


def show(value):
    if isinstance(value, list):
        return str(len(value))
    return str(value)


def main(argv):
    if len(argv) != 2:
        print("usage: python3 read_receipt_values.py <receipt-mac.json> <receipt-linux.json>",
              file=sys.stderr)
        return 2
    docs = []
    for path in argv:
        try:
            with open(path, encoding="utf-8") as fh:
                docs.append(json.load(fh))
        except (OSError, json.JSONDecodeError) as exc:
            print(f"CANNOT READ {path}: {exc}", file=sys.stderr)
            return 2

    print("== values read directly from the receipts, not through compare_receipts.py")
    problems = 0
    for label, path in FIELDS:
        left = show(get(docs[0], path))
        right = show(get(docs[1], path))
        if left == "None" or right == "None":
            print(f"MISSING  {label}  left={left}  right={right}")
            problems += 1
        elif left == right:
            print(f"AGREE    {label}  macos={left}  linux={right}")
        else:
            print(f"DISAGREE {label}  macos={left}  linux={right}")
            problems += 1

    print()
    if problems:
        print(f"{problems} problem(s) in the receipts themselves")
        return 1
    print("both receipts carry the same values, read without the comparison tool")
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
