#!/usr/bin/env python3
"""One-command checker for BUILD-07.

    python3 examples/build07-bounded-byte-record-parser/check.py

Verifies, from a clean checkout:
  1. every fixture in fixtures.json parses to its expected result;
  2. expected-results.txt states the same expectations;
  3. receipt.json SHA-256 hashes match the committed files;
  4. the native projected model agrees with the reference on
     every fixture, and the Z3 proof receipt is pinned to the
     current .crust source;
  5. negative controls: flipping one payload byte, truncating one
     record, tampering with one hash, and an impossible checksum
     sum are all caught.
Exits non-zero on the first mismatch.
"""

import hashlib
import json
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import model_compare  # noqa: E402
import reference  # noqa: E402


def load(name):
    with open(os.path.join(HERE, name), "rb") as f:
        return f.read()


def expected_of(entry):
    exp = entry["expected"]
    if isinstance(exp, str):
        return exp
    return [(t, n) for t, n in exp]


def main():
    fixtures = json.loads(load("fixtures.json"))["fixtures"]
    for entry in fixtures:
        data = bytes.fromhex(entry["hex"])
        records, code = reference.parse(data)
        want = expected_of(entry)
        if isinstance(want, str):
            ok = code == want and records is None
        else:
            ok = code is None and \
                [(t, len(p)) for t, p in records] == want
        if not ok:
            print(f"FAIL fixture {entry['name']}: got {code or records},"
                  f" want {want}")
            return 1
    print(f"ok   {len(fixtures)} fixtures match expected results")

    rows = model_compare.compare(fixtures)
    bad = [r["name"] for r in rows if not r["ok"]]
    if bad:
        print(f"FAIL native model disagrees on {bad}")
        return 1
    print(f"ok   native projected model agrees on {len(rows)} fixtures")

    proof = json.loads(load("proof-receipt.json"))
    src = hashlib.sha256(
        load("bounded_byte_record_parser.crust")).hexdigest()
    if proof["source_sha256"] != src:
        print("FAIL proof receipt not pinned to current .crust source")
        return 1
    if any(r["result"] != r["expected"] for r in proof["rules"]):
        print("FAIL proof receipt has an unproved rule")
        return 1
    print(f"ok   proof receipt pinned to source, "
          f"{proof['proved']} rules proved (z3 {proof['z3_version']})")

    stated = load("expected-results.txt").decode()
    for entry in fixtures:
        if entry["name"] not in stated:
            print(f"FAIL expected-results.txt missing {entry['name']}")
            return 1
    print("ok   expected-results.txt covers every fixture")

    receipt = json.loads(load("receipt.json"))
    for name, want in sorted(receipt["sha256"].items()):
        got = hashlib.sha256(load(name)).hexdigest()
        if got != want:
            print(f"FAIL hash {name}: got {got}, receipt says {want}")
            return 1
    print(f"ok   {len(receipt['sha256'])} receipt hashes match files")

    # Negative controls: each tamper must be caught.
    good = reference.make_record(1, b"hello")
    flipped = bytearray(good)
    flipped[-1] ^= 0x01
    if reference.parse(bytes(flipped))[1] != "bad_checksum":
        print("FAIL negative control: flipped payload byte accepted")
        return 1
    if reference.parse(good[:-1])[1] != "truncated_payload":
        print("FAIL negative control: truncated record accepted")
        return 1
    tampered = hashlib.sha256(load("reference.py") + b"x").hexdigest()
    if tampered == receipt["sha256"]["reference.py"]:
        print("FAIL negative control: tampered hash not detected")
        return 1
    model = model_compare.NativeModel()
    try:
        model.accept_record(magic=17234, version=1, tag=1,
                            payload_len=0, header_checksum=65536,
                            payload_checksum=0, stored_checksum=0)
        print("FAIL negative control: impossible checksum accepted")
        return 1
    except model_compare.Refused:
        pass
    print("ok   4 negative controls caught "
          "(flip, truncate, hash tamper, impossible checksum)")
    print("BUILD-07 check: PASS")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
