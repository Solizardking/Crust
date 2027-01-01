#!/usr/bin/env python3
"""TEMPLATE — BUILD-* example evidence harness (not yet instantiated).

This is the shared template factored out of the BUILD-06 ticket
reservation package in PR #890 (examples/ticket-reservation/). It is NOT
a completed example and records no results for any slot.

A BUILD-* example ships, alongside its program:

  * one positive program that must prove,
  * four deliberately broken variants that keep the stated rules and
    break one mechanism each, which the prover must refuse
    (tools/negative_tests.py, declared in tools/negative-tests.json),
  * an independent Python reference for the same rules,
  * named cases plus a bounded exhaustive sweep whose results are
    pinned in expected_results.json and byte-compared on every run.

This harness is the reference-replay half of that pattern (the prover
half is the repo's own tools/negative_tests.py; see README.md). It:

  1. refuses to run while any template placeholder remains (exit 2);
  2. replays the named cases and the sweep against the independent
     reference, requiring that a refused step never changes state and
     that the reference's invariants hold after every step;
  3. byte-compares the canonical serialization of the replayed results
     against the pinned expected_results.json;
  4. checks every broken variant: it differs from the positive program,
     it keeps every stated rule (`always` / `ensure` line) of the
     positive program verbatim, and its pinned expected refusal
     (broken/<variant>.expected.json) names the flaw and the first
     broken rule the prover must report.

Usage (from the instantiated package directory):

    python3 replay.py            # same as --check
    python3 replay.py --check    # replay + byte-compare + variant checks
    python3 replay.py --pin      # write expected_results.json from this run
    python3 replay.py --check --write-receipt
                                 # also write receipt.json (see RECEIPT.md)

Exit codes: 0 every check passed, 1 a check failed, 2 the template is
not instantiated or the package is malformed. Standard library only.
Everything is offline and fictional: no network, keys, signing,
transactions, or live accounts are involved.

Scope: this harness compares a reference model against pinned expected
results and checks variant structure. It adds no evidence of its own
and widens no claim: the evidence is model/program-level, exactly as
the instantiated example's own README labels it — never a bytecode or
on-chain claim made by this harness.
"""
import hashlib
import importlib.util
import itertools
import json
import re
import sys
from datetime import datetime, timezone
from pathlib import Path

# ---------------------------------------------------------------------------
# CONFIG — fill in every value; any "<...>" placeholder aborts the run.
# These values must match the instantiated package's README.
# ---------------------------------------------------------------------------
CONFIG = {
    "template": True,  # set False only after the configuration is complete
    "slot": "<BUILD-NN>",                                      # e.g. "BUILD-07"
    "example": "<example-slug>",                               # e.g. "pantry-counter"
    "issue": "<https://github.com/Solizardking/Crust/issues/NNN>",
    # Positive program, relative to this package directory. The canonical
    # layout keeps it in examples/programs/, i.e. "../programs/<name>.crust"
    # from examples/<example-slug>/; while drafting inside the package,
    # "program.crust" is fine — but say which in the README.
    "program_path": "program.crust",
    # The independent reference, relative to this package directory.
    # It must define new_state(case), apply_step(state, step),
    # snapshot(state) and invariants(state); see reference/reference.py.
    "reference_path": "reference/reference.py",
    # Exactly four broken variants, in the pattern's canonical order:
    # each breaks one mechanism and keeps the stated rules. The flaw and
    # the expected first broken rule live in each variant's
    # broken/<variant>.expected.json, not here.
    "variants": [
        "broken/broken_01.crust",
        "broken/broken_02.crust",
        "broken/broken_03.crust",
        "broken/broken_04.crust",
    ],
    # Bounded exhaustive sweep, or None for no sweep. "case" is a case
    # dict as in cases.json; "alphabet" is the step list; every sequence
    # of "length" steps over the alphabet runs on a fresh state.
    "sweep": {
        "case": {"owner": "<owner>", "capacity": 0},
        "alphabet": [{"op": "<op>"}],
        "length": 3,
    },
}

HERE = Path(__file__).resolve().parent


def expected_rel_for(variant_rel: str) -> str:
    """broken/broken_01.crust -> broken/broken_01.expected.json"""
    path = Path(variant_rel)
    return str(path.parent / (path.stem + ".expected.json"))


MARKER = "BUILD-TEMPLATE-PLACEHOLDER"
EXPECTED_SCHEMA = "build-example-expected/v1"
CASES_SCHEMA = "build-example-cases/v1"


def placeholders_left(cfg) -> list:
    """Collect any unfilled "<...>" placeholders in CONFIG."""
    found = []

    def walk(v, path):
        if isinstance(v, str) and re.search(r"<[^<>]+>", v):
            found.append(f"{path} = {v}")
        elif isinstance(v, dict):
            for k, x in v.items():
                walk(x, f"{path}.{k}")
        elif isinstance(v, list):
            for i, x in enumerate(v):
                walk(x, f"{path}[{i}]")

    walk(cfg, "CONFIG")
    return found


def marker_files(cfg) -> list:
    """Package files (other than this harness) still carrying the
    template marker. An instantiated package has none."""
    candidates = [cfg["program_path"], cfg["reference_path"],
                  "cases.json", "expected_results.json",
                  "negative-tests.fragment.json"]
    for rel in cfg["variants"]:
        candidates.append(rel)
        candidates.append(expected_rel_for(rel))
    found = []
    for rel in candidates:
        path = HERE / rel
        if path.is_file() and MARKER in path.read_text(errors="replace"):
            found.append(rel)
    return found


def validate_config(cfg) -> list:
    errors = placeholders_left(cfg)
    if cfg.get("template") is not False:
        errors.append("CONFIG.template must be explicitly False")
    if len(cfg.get("variants", [])) != 4:
        errors.append("CONFIG.variants must declare exactly four broken variants")
    errors.extend(f"template marker left in {rel}" for rel in marker_files(cfg))
    return errors


def canonical_bytes(doc) -> bytes:
    """The pinned serialization: same shape as PR #890's replay.py pin."""
    return (json.dumps(doc, indent=1, sort_keys=True) + "\n").encode()


def load_reference(cfg):
    path = HERE / cfg["reference_path"]
    spec = importlib.util.spec_from_file_location("build_example_reference", path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    for name in ("new_state", "apply_step", "snapshot", "invariants"):
        if not callable(getattr(module, name, None)):
            raise SystemExit(f"reference {cfg['reference_path']} must define {name}()")
    return module


def run_case(ref, case):
    state = ref.new_state(case)
    rows = []
    for index, step in enumerate(case["steps"]):
        before = ref.snapshot(state)
        code = ref.apply_step(state, step)
        after = ref.snapshot(state)
        if code is not None and before != after:
            raise SystemExit(
                f"refusal changed state in {case['name']} step {index}")
        invariants = ref.invariants(state)
        if not all(invariants.values()):
            raise SystemExit(
                f"invariant broken in {case['name']} step {index}: {invariants!r}")
        rows.append({"step": index, "op": step["op"],
                     "status": "refused" if code else "accepted",
                     "refusal": code, **after})
    return {"name": case["name"], "rows": rows}


def run_sweep(ref, sweep):
    sequences = steps = accepted = refused = 0
    for sequence in itertools.product(sweep["alphabet"], repeat=sweep["length"]):
        sequences += 1
        state = ref.new_state(sweep["case"])
        for step in sequence:
            before = ref.snapshot(state)
            code = ref.apply_step(state, step)
            after = ref.snapshot(state)
            steps += 1
            if code is None:
                accepted += 1
            else:
                refused += 1
                if before != after:
                    raise SystemExit(f"refusal changed state: {step!r}")
            if not all(ref.invariants(state).values()):
                raise SystemExit(f"invariant broken by {step!r} in {sequence!r}")
    return {"sequences": sequences, "steps": steps,
            "accepted": accepted, "refused": refused}


def replay_document(cfg, ref):
    cases_doc = json.loads((HERE / "cases.json").read_text())
    if cases_doc.get("schema") != CASES_SCHEMA:
        raise SystemExit(f"cases.json: schema must be {CASES_SCHEMA!r}")
    cases = cases_doc["cases"]
    if not cases:
        raise SystemExit("cases.json: at least one named case is required")
    doc = {"schema": EXPECTED_SCHEMA,
           "about": (f"Expected results for {cfg['slot']} ({cfg['example']}), "
                     "produced by the independent reference in "
                     f"{cfg['reference_path']}. No Crust import."),
           "cases": [run_case(ref, case) for case in cases]}
    if cfg.get("sweep") is not None:
        doc["sweep"] = run_sweep(ref, cfg["sweep"])
    return doc


def stated_rules(text) -> list:
    """The stated rules of a Crust program: its `always` / `ensure` lines.
    A broken variant must keep every one of them verbatim — a variant that
    edits the rules proves nothing about the mechanism it breaks."""
    return [line.strip() for line in text.splitlines()
            if line.strip().startswith(("always ", "ensure "))]


def check_variant(cfg, program_text, rel) -> dict:
    """Structural check of one broken variant against the pattern."""
    result = {"variant": rel, "pass": False}
    path = HERE / rel
    expected_path = HERE / expected_rel_for(rel)
    if not path.is_file():
        result["detail"] = "variant file missing"
        return result
    if not expected_path.is_file():
        result["detail"] = f"expected-result file missing: {expected_path.name}"
        return result
    try:
        expected = json.loads(expected_path.read_text())
    except (OSError, ValueError) as err:
        result["detail"] = f"expected-result file unreadable: {err}"
        return result
    result["flaw"] = expected.get("flaw")
    if expected.get("expect") != "refused":
        result["detail"] = "expected.expect must be 'refused'"
        return result
    flaw = expected.get("flaw")
    if not flaw or MARKER in flaw or re.search(r"<[^<>]+>", flaw):
        result["detail"] = "expected.flaw must name the one broken mechanism"
        return result
    needle = expected.get("first_broken_contains")
    if not needle:
        result["detail"] = "expected.first_broken_contains is required"
        return result
    result["first_broken_contains"] = needle
    variant_text = path.read_text()
    if variant_text == program_text:
        result["detail"] = "variant is byte-identical to the positive program"
        return result
    missing = [rule for rule in stated_rules(program_text)
               if rule not in variant_text]
    if missing:
        result["detail"] = f"variant edits stated rules: {missing}"
        return result
    core = needle.split(": ", 1)[-1].rstrip(";")
    if needle not in program_text and core not in program_text:
        result["detail"] = (
            f"first_broken_contains {needle!r} is not a stated rule "
            "of the positive program")
        return result
    result["pass"] = True
    return result


def sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def main() -> int:
    mode = sys.argv[1] if len(sys.argv) > 1 else "--check"
    if mode not in ("--check", "--pin"):
        print(__doc__)
        return 2
    write_receipt = "--write-receipt" in sys.argv[2:]

    cfg = CONFIG
    errors = validate_config(cfg)
    if errors:
        print("TEMPLATE NOT INSTANTIATED — the package is not filled in:")
        for item in errors:
            print("  " + item)
        print("Fill in the package (see README.md) before running. "
              "No checks performed.")
        return 2

    program_path = HERE / cfg["program_path"]
    if not program_path.is_file():
        print(f"positive program missing: {cfg['program_path']}")
        return 2
    program_text = program_path.read_text()
    ref = load_reference(cfg)
    doc = replay_document(cfg, ref)
    target = HERE / "expected_results.json"

    if mode == "--pin":
        target.write_bytes(canonical_bytes(doc))
        print("pinned", target)
        if "sweep" in doc:
            print("sweep:", doc["sweep"])
        print(f"cases: {len(doc['cases'])}")
        return 0

    checks = {}
    ok = True

    def record(name, passed, detail):
        nonlocal ok
        checks[name] = {"pass": bool(passed), **detail}
        ok = ok and bool(passed)
        print(f"{'PASS' if passed else 'FAIL'}  {name}: {detail}")

    pinned_bytes = target.read_bytes() if target.is_file() else b""
    record("cases_byte_compare", pinned_bytes == canonical_bytes(doc),
           {"cases": len(doc["cases"]), "bytes": len(pinned_bytes)})
    if "sweep" in doc:
        record("sweep_byte_compare", pinned_bytes == canonical_bytes(doc),
               doc["sweep"])
    for rel in cfg["variants"]:
        result = check_variant(cfg, program_text, rel)
        stem = Path(rel).stem
        record(f"variant_{stem}", result.pop("pass"), result)

    if write_receipt:
        files = [cfg["program_path"], cfg["reference_path"], "cases.json",
                 "expected_results.json"]
        for rel in cfg["variants"]:
            files.append(rel)
            files.append(expected_rel_for(rel))
        receipt = {
            "template": False,
            "slot": cfg["slot"],
            "example": cfg["example"],
            "issue": cfg["issue"],
            "run_utc": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
            "checks": checks,
            "source_sha256": {rel: sha256(HERE / rel) for rel in files},
            "verdict": "pass" if ok else "fail",
        }
        (HERE / "receipt.json").write_text(
            json.dumps(receipt, indent=1, sort_keys=True) + "\n")
        print("wrote receipt.json")
    print("VERDICT:", "pass" if ok else "fail")
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
