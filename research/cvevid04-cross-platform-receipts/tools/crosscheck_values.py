"""Cross-check the numbers in two captured evidence files that were produced by different readers.

    python3 crosscheck_values.py evidence/replay-numbers.txt evidence/receipt-values.txt

replay-numbers.txt comes from compare_receipts.py; receipt-values.txt comes from
read_receipt_values.py, which reads the receipts directly with json.load. If the comparison tool is
doctored to report a number the receipts do not contain, the two files disagree and this check
says so. Each file alone would still look consistent with its own generator, which is exactly why
this comparison exists.

The limit is real and is stated in the README: if both readers are doctored together, nothing
inside this folder can tell. The root of truth is the receipt JSON, which is bound to the pinned
commit by sha256, and a reviewer who wants certainty reads one number in evidence/receipt-mac.json
themselves.

Exit codes: 0 the two files agree on every field; 1 they disagree or a field is missing; 2 a file
cannot be read.
"""
from __future__ import annotations

import re
import sys

# "SAME  main_stream_10000.records  left=10000  right=10000"
COMPARE_LINE = re.compile(r"^(SAME|DIFF)\s+(\S+)\s+left=(\S+)\s+right=(\S+)$")
# "AGREE    main_stream_10000.records  macos=10000  linux=10000"
READER_LINE = re.compile(r"^(AGREE|DISAGREE)\s+(\S+)\s+macos=(\S+)\s+linux=(\S+)$")

# The two readers name two of the same quantities differently. Without these aliases those two
# numbers would never be compared, and a doctored tool could change them unnoticed.
ALIASES = {
    "main_stream_10000.two_phase_restart_points": "main_stream_10000.two_phase_restarts_byte_identical",
    "negative_controls.cases": "negative_controls.rejected",
}

# every number the claim table's replay row states must be compared
REQUIRED = [
    "main_stream_10000.records",
    "main_stream_10000.mismatches",
    "main_stream_10000.two_phase_restart_points",
    "multi_stream_suite.total_records",
    "multi_stream_suite.streams",
    "negative_controls.cases",
]


def parse_compare(path):
    values = {}
    for line in open(path, encoding="utf-8"):
        m = COMPARE_LINE.match(line.strip())
        if m:
            values[m.group(2)] = (m.group(3), m.group(4))
    return values


def parse_reader(path):
    values = {}
    for line in open(path, encoding="utf-8"):
        m = READER_LINE.match(line.strip())
        if m:
            values[m.group(2)] = (m.group(3), m.group(4))
    return values


def main(argv):
    if len(argv) != 2:
        print("usage: python3 crosscheck_values.py <replay-numbers.txt> <receipt-values.txt>",
              file=sys.stderr)
        return 2
    try:
        compare = parse_compare(argv[0])
        reader = parse_reader(argv[1])
    except OSError as exc:
        print(f"CANNOT READ: {exc}", file=sys.stderr)
        return 2

    if not compare or not reader:
        print("CANNOT READ: one of the files carries no values in the expected form",
              file=sys.stderr)
        return 2

    print("== the comparison tool and the direct reader must agree")
    problems = 0
    pairs = []
    for field in sorted(reader):
        source = ALIASES.get(field, field)
        if source in compare:
            pairs.append((field, source))
    compared = []
    for field, source in pairs:
        c_left, c_right = compare[source]
        r_left, r_right = reader[field]
        compared.append(field)
        if c_left == r_left and c_right == r_right:
            print(f"OK   {field}  compare={c_left}/{c_right}  reader={r_left}/{r_right}")
        else:
            print(f"FAIL {field}  compare={c_left}/{c_right}  reader={r_left}/{r_right}")
            problems += 1
    missing = [f for f in REQUIRED if f not in compared]
    if missing:
        print(f"FAIL not compared, so not proven equal: {', '.join(missing)}")
        problems += 1
    else:
        print(f"(all {len(REQUIRED)} numbers the claim table states were compared)")

    print()
    if problems:
        print(f"{problems} disagreement(s) between the two readers - EVIDENCE NOT CONSISTENT")
        return 1
    print("both readers agree on every field")
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
