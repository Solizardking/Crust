#!/usr/bin/env python3
# SPDX-License-Identifier: Apache-2.0
"""Deterministic replay for MPL-01: inert registration-field schema.

Runs schema.crust on both Crust backends (interpreter and generated Python),
compares every result against a hand-written table, checks that out-of-range
inputs are refused, and checks that deliberate source mutations are detected.

Usage (from the repository root):
    python3 -B research/crust-metaplex-agents/registration-schema/replay.py
    python3 -B research/crust-metaplex-agents/registration-schema/replay.py --record

Without --record the run must reproduce the same receipt as receipt.json by
parsed-JSON equality (json.loads(receipt) == result, not a byte comparison);
any difference raises ValueError("receipt mismatch"). receipt.json is written
by --record with LF line endings.
"""
import hashlib
import json
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
REPO = HERE.parents[2]
sys.path.insert(0, str(REPO))

from compiler import codegen_py, ir  # noqa: E402
from compiler.interp import call, load_module  # noqa: E402

MODEL = HERE / "schema.crust"
RECEIPT = HERE / "receipt.json"

LABELS = ["-", "Atlas", "Boreal", "Cinder"]
SERVICES = ["-", "web", "A2A", "MCP", "OASF"]
TRUSTS = ["-", "reputation", "crypto-economic"]

# Hand-written table: (id, label_idx, service_idx, trust_idx). Independent of the
# model's mixed-radix formula, so a formula error cannot hide itself.
TABLE = [
    (0, 0, 0, 0),
    (1, 1, 0, 0), (2, 1, 0, 1), (3, 1, 0, 2),
    (4, 1, 1, 0), (5, 1, 1, 1), (6, 1, 1, 2),
    (7, 1, 2, 0), (8, 1, 2, 1), (9, 1, 2, 2),
    (10, 1, 3, 0), (11, 1, 3, 1), (12, 1, 3, 2),
    (13, 1, 4, 0), (14, 1, 4, 1), (15, 1, 4, 2),
    (16, 2, 0, 0), (17, 2, 0, 1), (18, 2, 0, 2),
    (19, 2, 1, 0), (20, 2, 1, 1), (21, 2, 1, 2),
    (22, 2, 2, 0), (23, 2, 2, 1), (24, 2, 2, 2),
    (25, 2, 3, 0), (26, 2, 3, 1), (27, 2, 3, 2),
    (28, 2, 4, 0), (29, 2, 4, 1), (30, 2, 4, 2),
    (31, 3, 0, 0), (32, 3, 0, 1), (33, 3, 0, 2),
    (34, 3, 1, 0), (35, 3, 1, 1), (36, 3, 1, 2),
    (37, 3, 2, 0), (38, 3, 2, 1), (39, 3, 2, 2),
    (40, 3, 3, 0), (41, 3, 3, 1), (42, 3, 3, 2),
    (43, 3, 4, 0), (44, 3, 4, 1), (45, 3, 4, 2),
]

# Inputs that must be refused (Crust assert/trap) by every backend.
REFUSALS = [
    ("record_id", (0, 1, 0)),   # nothing published cannot carry a service
    ("record_id", (0, 0, 1)),   # nothing published cannot carry a trust entry
    ("record_id", (4, 0, 0)),   # label out of range
    ("record_id", (1, 5, 0)),   # service out of range
    ("record_id", (1, 0, 3)),   # trust out of range
    ("label_of", (46,)),        # id out of range
    ("service_of", (46,)),
    ("trust_of", (46,)),
    ("xref_fields", (46,)),
]

# Negative controls: (name, before, after). Exactly one occurrence each.
MUTATIONS = [
    ("label_of off-by-one", "(id - 1) / 15 + 1", "(id - 1) / 15"),
    ("service_of wrong radix", "((id - 1) % 15) / 3", "((id - 1) % 15) / 4"),
    ("trust_of wrong modulus", "(id - 1) % 3", "(id - 1) % 2"),
    ("record_id drops null assert", "assert(service == 0 && trust == 0);\n", ""),
    ("xref_fields wrong trust count", "if trust_of(id) > 0 { 3 }", "if trust_of(id) > 0 { 4 }"),
    ("record_id swaps service/trust",
     "((label - 1) * 5 + service) * 3 + trust\n",
     "((label - 1) * 5 + trust) * 3 + service\n"),
]


def expected_xref(service, trust):
    if trust > 0:
        return 3
    if service > 0:
        return 2
    return 1


def backends(source):
    module = load_module(source)
    ir.lower_module(module, {})
    ns = {}
    code = codegen_py.generate_python(module, {})
    exec(compile(code, "<generated>", "exec"), ns)
    return {
        "interpreter": lambda name, *args: call(module, name, *args),
        "generated": lambda name, *args: ns[name](*args),
    }


def observe(run):
    """Run every positive check through one backend; return the observed rows."""
    seen_ids = []
    rows = []
    for (rid, label, service, trust) in TABLE:
        if run("record_id", label, service, trust) != rid:
            raise AssertionError("record_id mismatch for %r" % ((label, service, trust),))
        if run("label_of", rid) != label:
            raise AssertionError("label_of mismatch for id %d" % rid)
        if run("service_of", rid) != service:
            raise AssertionError("service_of mismatch for id %d" % rid)
        if run("trust_of", rid) != trust:
            raise AssertionError("trust_of mismatch for id %d" % rid)
        want = 0 if rid == 0 else expected_xref(service, trust)
        if run("xref_fields", rid) != want:
            raise AssertionError("xref_fields mismatch for id %d" % rid)
        seen_ids.append(rid)
        rows.append([rid, label, service, trust, want])
    if seen_ids != list(range(len(TABLE))):
        raise AssertionError("ids are not a bijection onto 0..45")
    return rows


def refusals(run):
    caught = 0
    for name, args in REFUSALS:
        try:
            run(name, *args)
        except Exception:
            caught += 1
        else:
            raise AssertionError("expected refusal: %s%r" % (name, args))
    return caught


def digest(obj):
    blob = json.dumps(obj, sort_keys=True, separators=(",", ":")).encode("ascii")
    return hashlib.sha256(blob).hexdigest()


def run_source(source):
    out = {}
    for name, run in backends(source).items():
        rows = observe(run)
        caught = refusals(run)
        out[name] = {"rows": len(rows), "refusals": caught, "rows_sha256": digest(rows)}
    return out


def replay_all(source):
    base = run_source(source)
    muts = {}
    detected = {}
    for name, before, after in MUTATIONS:
        if source.count(before) != 1:
            raise ValueError("mutation anchor not unique: %s" % name)
        mutated = source.replace(before, after)
        hits = {}
        for backend, run in backends(mutated).items():
            try:
                observe(run)
                refusals(run)
                hits[backend] = False
            except Exception:
                hits[backend] = True
        muts[name] = hits
        for backend, hit in hits.items():
            detected[backend] = detected.get(backend, 0) + (1 if hit else 0)
    detected["total"] = len(MUTATIONS)
    return {
        "model_sha256": hashlib.sha256(source.encode("utf-8")).hexdigest(),
        "fixture_sha256": digest(TABLE),
        "interpreter": base["interpreter"],
        "generated": base["generated"],
        "refusals_per_backend": {k: base[k]["refusals"] for k in ("interpreter", "generated")},
        "mutations_detected_per_backend": detected,
    }


def main(argv):
    source = MODEL.read_text(encoding="utf-8")
    result = replay_all(source)
    if "--record" in argv:
        RECEIPT.write_text(json.dumps(result, indent=2, sort_keys=True) + "\n",
                           encoding="utf-8", newline="\n")
        print(json.dumps(result["mutations_detected_per_backend"], sort_keys=True))
        print("recorded", RECEIPT.name)
        return 0
    if json.loads(RECEIPT.read_text(encoding="utf-8")) != result:
        raise ValueError("receipt mismatch")
    print(json.dumps(result["mutations_detected_per_backend"], sort_keys=True))
    print("receipt matches")
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
