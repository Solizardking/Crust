"""Try a program on the 38 race cases, untimed, and compare its output with pinned jq.

    KOVA_REPO=/path/to/kova python3 coverage.py --jq /path/to/jq-1.8.2 -- /path/to/cq
"""
import argparse
import collections
import hashlib
import json
import os
import sys
import tempfile
from pathlib import Path

sys.path[:0] = [str(Path(os.environ["KOVA_REPO"]).resolve() / "bench")]
from build_vs_run import checks  # noqa: E402

parser = argparse.ArgumentParser(description=__doc__)
parser.add_argument("--jq", required=True)
parser.add_argument("program", nargs="+")
options = parser.parse_args()
with tempfile.TemporaryDirectory() as temp, checks.one_cpu():
    result = {}
    for key, case in checks.filters(Path(temp)).items():
        # jq cannot parse `defs`; the right answer is success with no output.
        want = hashlib.sha256(b"").hexdigest() if key == "defs" else checks.answer([options.jq], case)
        got = checks.answer(options.program, case)
        result[key] = "correct" if got == want else got if len(got) != 64 else "other output"
print(json.dumps({"correct": sum(v == "correct" for v in result.values()), "of": len(result),
                  "outcomes": dict(collections.Counter(result.values())), "cases": result}, indent=2))
