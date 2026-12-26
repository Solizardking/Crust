#!/usr/bin/env python3
"""Differential replay: native Crust model vs independent Python reference.

The native side is not a hand transcription: this script parses
``pump_lifecycle.crust`` and executes each instruction's own ``require``
clauses, assignments and ``ensure`` clauses (in source order) over the
same bounded lifecycle fixtures that ``reference.py`` defines. After every
step it compares, between the two sides:

- the verdict (accepted vs rejected), and
- the full account state (all reserve counters, offsets, flags).

Results are reported per path (create/buy/sell/migrate x outcome, with
completing buys and idempotent repeat migrates broken out).

This differential evidence is separate from the proof receipt
(``pump_lifecycle.proof.json``): the receipt records what the Crust
toolchain proved about the compiled model; this file records that the
native model's transitions and the independent reference agree on these
bounded fixtures. Neither one substitutes for the other.

Offline and synthetic only. Run: python3 differential.py
Writes differential.json next to this script; exit 0 only if every
verdict and state comparison matches.
"""

import hashlib
import json
import re
import sys
from pathlib import Path
from types import SimpleNamespace

import reference
from reference import Launch, Rejected

HERE = Path(__file__).resolve().parent
CRUST_SOURCE = HERE / "pump_lifecycle.crust"

FIELDS = [
    "virtual_token", "virtual_sol", "real_token", "real_sol",
    "total_supply", "initial_real_token", "token_offset", "sol_offset",
    "complete", "migrated",
]


class NativeRejected(Exception):
    pass


def translate(expr):
    """Translate a Crust expression to an equivalent Python expression."""
    expr = expr.strip()
    # `if cond { a } else { b }` -> `(a if cond else b)`
    m = re.fullmatch(r"if\s+(.+?)\s*\{\s*(.+?)\s*\}\s*else\s*\{\s*(.+?)\s*\}", expr)
    if m:
        expr = f"({translate(m.group(2))} if {translate(m.group(1))} else {translate(m.group(3))})"
    # Crust `old(record.field)` -> Python `old(record).field`
    expr = re.sub(r"old\(record\.(\w+)\)", r"old(record).\1", expr)
    expr = expr.replace("&&", " and ").replace("||", " or ")
    expr = re.sub(r"\btrue\b", "True", expr)
    expr = re.sub(r"\bfalse\b", "False", expr)
    return expr


def parse_instructions(source):
    """Extract {name: [(kind, lhs_or_None, expr), ...]} from the .crust file."""
    # Strip line comments so they cannot confuse statement splitting.
    source = re.sub(r"//[^\n]*", "", source)
    instructions = {}
    for m in re.finditer(r"instruction\s+(\w+)\s*\(([^)]*)\)\s*\{", source):
        name, params = m.group(1), m.group(2)
        depth, i = 1, m.end()
        while depth:
            if source[i] == "{":
                depth += 1
            elif source[i] == "}":
                depth -= 1
            i += 1
        body = source[m.end():i - 1]
        param_names = []
        for p in params.split(","):
            p = p.strip()
            if not p:
                continue
            param_names.append(p.split(":")[0].strip().split()[-1])
        statements = []
        for stmt in body.split(";"):
            stmt = stmt.strip()
            if not stmt:
                continue
            if stmt.startswith("require "):
                statements.append(("require", None, stmt[len("require "):]))
            elif stmt.startswith("ensure "):
                statements.append(("ensure", None, stmt[len("ensure "):]))
            else:
                lhs, _, rhs = stmt.partition("=")
                statements.append(("assign", lhs.strip(), rhs.strip()))
        instructions[name] = (param_names, statements)
    return instructions


class NativeModel:
    """Executes the .crust instructions' own clauses over a state record."""

    def __init__(self, instructions):
        self.instructions = instructions
        self.record = SimpleNamespace(creator=None, **{f: 0 for f in FIELDS})

    def state(self):
        return tuple(getattr(self.record, f) for f in FIELDS)

    def run(self, name, args):
        param_names, statements = self.instructions[name]
        # First parameter is the record account; the rest bind positionally.
        env = dict(zip(param_names[1:], args))
        old = SimpleNamespace(**vars(self.record))
        env["record"] = self.record
        env["old"] = lambda rec: old
        snapshot = dict(vars(self.record))
        try:
            for kind, lhs, expr in statements:
                if kind == "assign":
                    value = eval(translate(expr), {"__builtins__": {}}, env)
                    setattr(self.record, lhs.split(".")[-1], value)
                else:
                    ok = eval(translate(expr), {"__builtins__": {}}, env)
                    if not ok:
                        raise NativeRejected(f"{name}: {kind} failed: {expr}")
        except NativeRejected:
            # A rejected instruction leaves the account unchanged.
            vars(self.record).update(snapshot)
            raise


def reference_state(launch):
    return tuple(getattr(launch, f) for f in FIELDS)


def path_key(op, verdict, before, after):
    if verdict == "rejected":
        return f"{op}/rejected"
    if op == "buy" and before[FIELDS.index("complete")] == 0 \
            and after[FIELDS.index("complete")] == 1:
        return "buy/ok-completes"
    if op == "migrate" and before[FIELDS.index("migrated")] == 1:
        return "migrate/ok-idempotent-repeat"
    return f"{op}/ok"


def main():
    instructions = parse_instructions(CRUST_SOURCE.read_text())
    assert set(instructions) == {"create", "buy", "sell", "migrate"}, instructions.keys()

    paths = {}
    mismatches = []
    comparisons = 0

    def compare(fixture, step_no, op, native_verdict, ref_verdict,
                native_state, ref_state, before):
        nonlocal comparisons
        comparisons += 1
        key = path_key(op, ref_verdict, before, ref_state)
        entry = paths.setdefault(key, {
            "steps": 0, "verdict_matches": 0, "state_matches": 0})
        entry["steps"] += 1
        if native_verdict == ref_verdict:
            entry["verdict_matches"] += 1
        if native_state == ref_state:
            entry["state_matches"] += 1
        if native_verdict != ref_verdict or native_state != ref_state:
            mismatches.append({
                "fixture": fixture, "step": step_no, "op": op,
                "native_verdict": native_verdict, "reference_verdict": ref_verdict,
                "native_state": list(native_state),
                "reference_state": list(ref_state),
            })

    fixture_count = 0
    # Same bounded lifecycle fixtures as reference.py, replayed from create.
    for name, seed_launch, steps in reference.fixtures():
        fixture_count += 1
        create_args = (seed_launch.virtual_token, seed_launch.virtual_sol,
                       seed_launch.real_token, seed_launch.total_supply)
        native = NativeModel(instructions)
        before = native.state()
        native.run("create", ("fictional-creator",) + create_args)
        ref = Launch(*create_args)
        compare(name, 0, "create", "ok", "ok",
                native.state(), reference_state(ref), before)
        for step_no, (op, args) in enumerate(steps, start=1):
            before = reference_state(ref)
            try:
                native.run(op, args)
                native_verdict = "ok"
            except NativeRejected:
                native_verdict = "rejected"
            try:
                getattr(ref, op)(*args)
                ref_verdict = "ok"
            except Rejected:
                ref_verdict = "rejected"
            compare(name, step_no, op, native_verdict, ref_verdict,
                    native.state(), reference_state(ref), before)

    # Bounded create-rejection fixtures (invalid initial configurations).
    invalid_creates = [
        ("create-reject-zero-real-token", (100, 10, 0, 100)),
        ("create-reject-real-above-supply", (100, 10, 101, 100)),
        ("create-reject-virtual-below-real", (50, 10, 60, 100)),
        ("create-reject-zero-virtual-sol", (100, 0, 60, 100)),
    ]
    for name, create_args in invalid_creates:
        fixture_count += 1
        native = NativeModel(instructions)
        before = native.state()
        try:
            native.run("create", ("fictional-creator",) + create_args)
            native_verdict = "ok"
        except NativeRejected:
            native_verdict = "rejected"
        try:
            ref = Launch(*create_args)
            ref_verdict, ref_state = "ok", reference_state(ref)
        except Rejected:
            ref_verdict, ref_state = "rejected", before
        compare(name, 0, "create", native_verdict, ref_verdict,
                native.state(), ref_state, before)

    summary = {
        "schema": "pump02/differential-evidence/v1",
        "separate_from": "pump_lifecycle.proof.json (toolchain proof receipt); "
                         "this file is bounded-fixture differential evidence only",
        "native_source": "pump_lifecycle.crust",
        "native_source_sha256": hashlib.sha256(CRUST_SOURCE.read_bytes()).hexdigest(),
        "reference": "reference.py",
        "reference_sha256": hashlib.sha256((HERE / "reference.py").read_bytes()).hexdigest(),
        "method": "native require/assign/ensure clauses parsed from the .crust "
                  "source and executed per step; verdict and full state compared "
                  "against the independent reference after every step",
        "fixtures": fixture_count,
        "step_comparisons": comparisons,
        "per_path_verdicts": dict(sorted(paths.items())),
        "mismatches": mismatches,
        "verdict": "all verdicts and states match" if not mismatches else "MISMATCH",
        "commands": [
            "python3 reference.py",
            "python3 differential.py",
        ],
    }
    (HERE / "differential.json").write_text(
        json.dumps(summary, indent=2, sort_keys=True) + "\n")
    print(json.dumps({k: summary[k] for k in
                      ("fixtures", "step_comparisons", "per_path_verdicts", "verdict")},
                     indent=2, sort_keys=True))
    return 0 if not mismatches else 1


if __name__ == "__main__":
    sys.exit(main())
