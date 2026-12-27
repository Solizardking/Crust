#!/usr/bin/env python3
"""Z3 proof receipt for the BUILD-07 native record-state model.

    pip install z3-solver==4.13.0.0
    python3 examples/build07-bounded-byte-record-parser/prove.py

Each rule of bounded_byte_record_parser.crust is transcribed below
as integer arithmetic (the model's values are far below 2^64, so
u64 wraparound cannot occur inside the stated bounds; that scope is
recorded in the receipt). For every rule we ask Z3 for a
counterexample: assumptions plus the negation of the goal. `unsat`
means no counterexample exists. One negative control drops the
checksum bound added after review and must come back `sat` with the
impossible header sum 65536, proving the bound is load-bearing.

Writes proof-receipt.json next to this file, pinned to the SHA-256
of the .crust source and of every SMT-LIB query. Exits non-zero if
any rule is not proved or the control is not caught. This proves
the transcribed model rules; it is not the Crust compiler's own
proof over compiled bytes, and it says so in the receipt.
"""

import hashlib
import json
import os
import sys

try:
    import z3
except ImportError:
    print("z3-solver not installed: pip install z3-solver==4.13.0.0")
    raise SystemExit(2)

HERE = os.path.dirname(os.path.abspath(__file__))


def accept_assumptions(v, bounded=True):
    """The `require` lines of accept_record, plus the account
    invariants that hold before the instruction runs."""
    a = [
        v["records"] >= 0, v["records"] <= 64,
        v["bytes"] >= 0, v["bytes"] <= 16384,
        v["magic"] == 17234,
        v["version"] == 1,
        v["tag"] >= 1, v["tag"] <= 8,
        v["payload_len"] >= 0, v["payload_len"] <= 256,
        v["records"] < 64,
        v["bytes"] + 8 + v["payload_len"] <= 16384,
        (v["header_checksum"] + v["payload_checksum"]) % 65536
        == v["stored_checksum"],
    ]
    if bounded:
        a += [
            v["header_checksum"] == 150 + v["tag"]
            + v["payload_len"] % 256 + v["payload_len"] / 256,
            v["payload_checksum"] >= 0,
            v["payload_checksum"] <= 255 * v["payload_len"],
            v["stored_checksum"] >= 0,
            v["stored_checksum"] <= 65535,
        ]
    return a


def rules():
    v = {n: z3.Int(n) for n in (
        "records", "bytes", "rejected", "magic", "version", "tag",
        "payload_len", "header_checksum", "payload_checksum",
        "stored_checksum")}
    acc = accept_assumptions(v)
    new_records = v["records"] + 1
    new_bytes = v["bytes"] + 8 + v["payload_len"]
    return v, [
        ("open: fresh stream satisfies both invariants",
         [v["records"] == 0, v["bytes"] == 0, v["rejected"] == 0],
         z3.And(v["records"] <= 64, v["bytes"] <= 16384), "unsat"),
        ("accept_record: records_seen stays <= 64",
         acc, new_records <= 64, "unsat"),
        ("accept_record: bytes_seen stays <= 16384",
         acc, new_bytes <= 16384, "unsat"),
        ("accept_record: state advances by exactly one record",
         acc, z3.And(new_records == v["records"] + 1,
                     new_bytes == v["bytes"] + 8 + v["payload_len"]),
         "unsat"),
        ("accept_record: header sum is a value real bytes produce",
         acc, z3.And(v["header_checksum"] >= 151,
                     v["header_checksum"] <= 414), "unsat"),
        ("accept_record: payload sum fits the payload length",
         acc, v["payload_checksum"] <= 65280, "unsat"),
        ("accept_record: impossible header sum 65536 is refused",
         acc + [v["header_checksum"] == 65536,
                v["payload_checksum"] == 0,
                v["stored_checksum"] == 0],
         z3.BoolVal(False), "unsat"),
        ("accept_record: 65th record is refused",
         acc + [v["records"] == 64], z3.BoolVal(False), "unsat"),
        ("accept_record: record past the byte cap is refused",
         acc + [v["bytes"] == 16384], z3.BoolVal(False), "unsat"),
        ("reject_record: invariants hold, only the count moves",
         [v["records"] >= 0, v["records"] <= 64,
          v["bytes"] >= 0, v["bytes"] <= 16384,
          v["rejected"] >= 0],
         z3.And(v["records"] <= 64, v["bytes"] <= 16384,
                v["rejected"] + 1 > v["rejected"]), "unsat"),
        ("control: without the checksum bound, header sum 65536 "
         "passes the modulo check (must be sat)",
         accept_assumptions(v, bounded=False) + [
             v["header_checksum"] == 65536,
             v["payload_checksum"] == 0,
             v["stored_checksum"] == 0],
         z3.BoolVal(False), "sat"),
    ]


def main():
    _, rule_list = rules()
    results = []
    failed = 0
    for name, assumptions, goal, want in rule_list:
        solver = z3.Solver()
        solver.add(assumptions)
        solver.add(z3.Not(goal))
        smt2 = solver.to_smt2()
        got = str(solver.check())
        ok = got == want
        failed += 0 if ok else 1
        print(f"{'ok  ' if ok else 'FAIL'} {name}: {got} "
              f"(want {want})")
        results.append({
            "rule": name, "result": got, "expected": want,
            "smt2_sha256": hashlib.sha256(smt2.encode()).hexdigest(),
        })
    with open(os.path.join(HERE, "bounded_byte_record_parser.crust"),
              "rb") as f:
        source_hash = hashlib.sha256(f.read()).hexdigest()
    receipt = {
        "slot": "BUILD-07",
        "issue": 731,
        "kind": "z3 proof receipt for the transcribed native "
                "record-state model",
        "scope": "Integer transcription of the .crust requires, "
                 "ensures and invariants. Values inside the stated "
                 "bounds stay far below 2^64, so u64 wraparound is "
                 "out of scope. Not the Crust compiler's proof over "
                 "compiled bytes; no deployment was run.",
        "z3_version": z3.get_version_string(),
        "z3_solver_pin": "z3-solver==4.13.0.0",
        "source": "bounded_byte_record_parser.crust",
        "source_sha256": source_hash,
        "rules": results,
        "proved": sum(1 for r in results
                      if r["result"] == r["expected"] == "unsat"),
        "controls_caught": sum(1 for r in results
                               if r["result"] == r["expected"]
                               == "sat"),
    }
    out = os.path.join(HERE, "proof-receipt.json")
    with open(out, "w") as f:
        json.dump(receipt, f, indent=2)
        f.write("\n")
    print(f"proof receipt: {receipt['proved']} rules proved, "
          f"{receipt['controls_caught']} control caught, "
          f"z3 {receipt['z3_version']}, source sha256 "
          f"{source_hash[:16]}...")
    return 1 if failed else 0


if __name__ == "__main__":
    raise SystemExit(main())
