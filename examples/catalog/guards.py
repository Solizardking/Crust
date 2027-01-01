"""Does a rule notice when a check is missing?

Every program refuses wrong calls with `require`. This takes out one `require` at a time and asks the prover again. If
all rules still hold, no rule speaks about that check: the program may be right, but its proof would not notice if the
check was lost.

    python3 guards.py NAME ...     look at these programs and print the result. Needs Z3
    python3 guards.py write        look at all of them and write guards.json. Long
"""
import hashlib
import json
from pathlib import Path
import re
import sys

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
sys.path[:0] = [str(ROOT)]
CHECK = re.compile(r"^[ \t]*(require\b[^;]*;)", re.M)
SKIP = {"launch_curve": "one proof of it takes minutes, and it has many checks"}


def plain(text):
    """The text with every comment blanked out, so that a word in a comment is not taken for a check."""
    return re.sub(r"//[^\n]*", lambda m: " " * len(m[0]), text)


def without(text):
    """Every check, with the program without it."""
    for found in CHECK.finditer(plain(text)):
        a, b = found.span(1)
        yield " ".join(text[a:b].split()), text[:a] + re.sub(r"[^\n]", " ", text[a:b]) + text[b:]


def look(text, jobs=3):
    from verify.program import prove_program
    row = {"source_sha256": hashlib.sha256(text.encode()).hexdigest(), "whole": prove_program(text, jobs=jobs)["status"], "checks": 0, "noticed_with_an_input": 0, "noticed_without_an_input": [], "not_noticed": []}
    for check, broken in without(text):
        got = prove_program(broken, jobs=jobs)
        row["checks"] += 1
        if got["status"] == "proved":
            row["not_noticed"].append(check)
        elif any(r["status"] == "broken" for r in got["rules"]):
            row["noticed_with_an_input"] += 1
        else:
            row["noticed_without_an_input"].append(check)
    return row


def files():
    return {p.stem: p for p in [*sorted((ROOT / "examples/programs").glob("*.crust")), ROOT / "examples/programs/set_scoreboard/set_scoreboard.crust"]}


def main(words):
    found = files()
    if words != ["write"]:
        for name in words:
            print(json.dumps({name: look(found[name].read_text(encoding="utf-8"))}, indent=1), flush=True)
        return 0
    path = HERE / "guards.json"
    old = json.loads(path.read_text())["programs"] if path.is_file() else {}
    rows = {}
    for name, source in found.items():
        text = source.read_text(encoding="utf-8")
        same = old.get(name, {}).get("source_sha256") == hashlib.sha256(text.encode()).hexdigest()
        rows[name] = {"not_run": SKIP[name]} if name in SKIP else old[name] if same else look(text)
        print(name, rows[name], file=sys.stderr, flush=True)
        path.write_text(json.dumps({"schema": "crust/program-guards/v1", "programs": {**old, **rows}}, indent=1) + "\n")
    path.write_text(json.dumps({"schema": "crust/program-guards/v1", "programs": rows}, indent=1) + "\n")
    return 0


if __name__ == "__main__":
    if not sys.argv[1:]:
        raise SystemExit(__doc__)
    raise SystemExit(main(sys.argv[1:]))
