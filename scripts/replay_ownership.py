"""Replay ownership models and exhaustively compare short traces from a fresh owner."""
import hashlib
import itertools
import json
from pathlib import Path
import re
import subprocess
import sys
import tempfile

ROOT = Path(__file__).resolve().parents[1]
MODEL = ROOT / "research/ownership-model"
sys.path.insert(0, str(ROOT))
from crustcli.ownership_model import State, next_state


def output(*args):
    return subprocess.check_output(args, cwd=ROOT, text=True).strip()


def compare(actual, expected):
    if actual != expected:
        raise ValueError("trace comparison failed")


def main():
    lean = sys.argv[1] if len(sys.argv) > 1 else "lean"
    version = output(lean, "--version")
    if not version.startswith("Lean (version 4.36.0,"):
        raise ValueError(version)
    files = [MODEL / name for name in ("Lexical.lean", "Correspondence.lean",
                                       "check_correspondence.py")]
    flags = [lean, "-DwarningAsError=true"]
    audits = {}
    for path in files[:2]:
        lines = output(*flags, path).splitlines()
        for line in lines:
            name = line.split("'")[1]
            deps = re.findall(r"\[(.*)\]", line)
            if not deps and "does not depend on any axioms" not in line:
                raise ValueError(line)
            axioms = deps[0].split(", ") if deps else []
            if set(axioms) - {"propext", "Quot.sound", "Classical.choice"}:
                raise ValueError(line)
            audits[name] = axioms
    if len(audits) != 20:
        raise ValueError("unexpected declaration count")
    baseline = output(sys.executable, files[2], "--lean", lean)
    if not baseline.startswith("PASS 95 "):
        raise ValueError(baseline)
    ops = ("shared", "exclusive", "endShared", "endExclusive", "consume")
    expected = []
    for length in range(6):
        for trace in itertools.product(ops, repeat=length):
            state = State()
            for op in trace:
                state = next_state(state, op)
                if state is None:
                    break
            expected.append("-" if state is None else
                            f"{state.live},{state.readers},{state.writer}".lower())
    extra = """
open CrustOwnershipCorrespondence
def sequences : Nat → List (List Op)
  | 0 => [[]]
  | n+1 => ([.shared, .exclusive, .endShared, .endExclusive, .consume] : List Op).flatMap
      fun op => (sequences n).map (fun tail => op :: tail)
def traceResult (ops : List Op) : String :=
  match CrustOwnershipCorrespondence.run ⟨true, 0, false⟩ ops with
  | none => "-"
  | some s => toString s.live ++ "," ++ toString s.readers ++ "," ++ toString s.writer
#eval IO.println ("TRACE " ++ String.intercalate "|" (((List.range 6).flatMap sequences).map traceResult))
"""
    with tempfile.TemporaryDirectory() as tmp:
        path = Path(tmp) / "Traces.lean"
        path.write_text(files[1].read_text() + "\n" + extra)
        result = output(*flags, path).splitlines()
    actual, = [line[6:].split("|") for line in result if line.startswith("TRACE ")]
    compare(actual, expected)
    try:
        compare(["-"] + actual[1:], expected)
    except ValueError:
        pass
    else:
        raise ValueError("mutated empty trace escaped detection")
    files.extend([ROOT / "crustcli/ownership_model.py", Path(__file__).resolve()])
    print(json.dumps(dict(lean=version, axioms=audits, baseline=baseline,
                          traces=len(actual), rejected=actual.count("-"),
                          accepted=len(actual)-actual.count("-"), max_length=5,
                          mutated_empty_trace_detected=True,
                          sha256={str(p.relative_to(ROOT)): hashlib.sha256(p.read_bytes()).hexdigest()
                                  for p in files}), indent=2, sort_keys=True))


if __name__ == "__main__":
    main()
