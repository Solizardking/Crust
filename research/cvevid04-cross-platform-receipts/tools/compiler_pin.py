"""Compare the compiler digest our receipts record with the digest recorded in the repository at
an earlier documentary pin.

    python3 compiler_pin.py <checkout> [<earlier-commit>]

The two receipts in this folder carry toolchain.compiler_sha256. That value also appears in
research/crust-client/journal-runner/receipt.json at
b6eef0ba8b5986554607b7ad6329877c53449d0d, which the replay README names as the commit the replay
came from. Comparing the two is a documentary check: it shows the digest is the same value in both
places, not that the compiler binary was rebuilt or that the value was independently derived.

The earlier commit is read with `git show <commit>:<path>` from the checkout, so a full clone that
contains that commit is enough; nothing is fetched.

Exit codes: 0 the three values agree; 1 they disagree or a value is missing; 2 the checkout or the
commit cannot be read.
"""
from __future__ import annotations

import json
import os
import subprocess
import sys

EARLIER = "b6eef0ba8b5986554607b7ad6329877c53449d0d"
REPO_RECEIPT = "research/crust-client/journal-runner/receipt.json"


def digest(doc):
    return (doc.get("toolchain") or {}).get("compiler_sha256")


def main(argv):
    if len(argv) not in (1, 2):
        print("usage: python3 compiler_pin.py <checkout> [<earlier-commit>]", file=sys.stderr)
        return 2
    root = argv[0]
    commit = argv[1] if len(argv) == 2 else EARLIER
    here = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))

    try:
        raw = subprocess.run(["git", "-C", root, "show", f"{commit}:{REPO_RECEIPT}"],
                             capture_output=True, text=True, check=True).stdout
    except (subprocess.CalledProcessError, FileNotFoundError) as exc:
        print(f"CANNOT READ {commit}:{REPO_RECEIPT} from {root}: {exc}", file=sys.stderr)
        return 2
    try:
        earlier = digest(json.loads(raw))
    except json.JSONDecodeError as exc:
        print(f"CANNOT PARSE {commit}:{REPO_RECEIPT}: {exc}", file=sys.stderr)
        return 2

    print(f"== compiler digest recorded in {REPO_RECEIPT} at {commit}")
    print(f"repository   {earlier}")
    problems = 0
    if not earlier:
        print("MISSING the repository receipt carries no toolchain.compiler_sha256")
        problems += 1
    for side in ("mac", "linux"):
        path = os.path.join(here, "evidence", f"receipt-{side}.json")
        try:
            value = digest(json.load(open(path, encoding="utf-8")))
        except (OSError, json.JSONDecodeError) as exc:
            print(f"CANNOT READ {path}: {exc}", file=sys.stderr)
            return 2
        print(f"receipt-{side:<5} {value}")
        if not value or value != earlier:
            problems += 1

    print()
    if problems:
        print(f"{problems} digest(s) differ - NOT THE SAME COMPILER DIGEST")
        return 1
    print("all three record the same compiler digest (documentary match, not a rebuild)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
