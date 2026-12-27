#!/usr/bin/env python3
"""Fail-closed checker for Percolator performance challenge replay receipts.

Validates a receipt JSON against receipt-template.json (schema
``crust/percolator-performance-replay/v1``), as demanded by challenge.md in
this directory: exact fixture/compiler/VM pins, per-case *measured* LiteSVM
CU (never static instruction counts), outcome-separated aggregates that must
recompute exactly from the per-case rows, a twice-run verification record,
and an explicit "what was not tested" list.

Fail closed: any missing, unparseable, malformed or mismatched field is a
rejection, and every rejection names the field. Exit 0 = accept, 2 = reject,
1 = usage error. Standard library only.

This checker validates the *shape and internal consistency* of a receipt.
It does not and cannot establish that the submitter's measurements are
true; that is what independent replay is for.
"""

import json
import math
import re
import sys

SCHEMA = "crust/percolator-performance-replay/v1"
SHA256_RE = re.compile(r"^[0-9a-f]{64}$")
COMMIT_RE = re.compile(r"^[0-9a-f]{40}$")
UTC_RE = re.compile(r"^\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}Z$")
OUTCOMES = ("success", "rejection")
MEASURED_METHOD = "litesvm_measured"
PROOF_STATUSES = ("not_run", "scoped_model_only", "run")
RECEIPT_KINDS = ("submission", "format-fixture")
TOP_LEVEL_FIELDS = {
    "schema", "receipt_kind", "submitter", "submitted_utc", "challenge_ref",
    "benchmark_ref", "fixture_pin", "environment", "measurement", "builds",
    "cases", "aggregates", "verification", "proof", "not_tested",
}
# Aggregates that are averages may be rounded by the submitter; counts,
# totals and maxima must match the recomputation exactly.
AVG_TOLERANCE = 0.51


class Reject(Exception):
    pass


def fail(field, reason):
    raise Reject("%s: %s" % (field, reason))


def require(obj, field, where):
    if not isinstance(obj, dict) or field not in obj:
        fail(where + "." + field if where else field, "missing required field")
    return obj[field]


def require_str(obj, field, where, pattern=None, what=None):
    value = require(obj, field, where)
    name = (where + "." + field) if where else field
    if not isinstance(value, str) or not value.strip():
        fail(name, "must be a non-empty string")
    if pattern is not None and not pattern.match(value):
        fail(name, "must be %s" % what)
    return value


def median(values):
    ordered = sorted(values)
    n = len(ordered)
    mid = n // 2
    if n % 2:
        return float(ordered[mid])
    return (ordered[mid - 1] + ordered[mid]) / 2.0


def p90(values):
    ordered = sorted(values)
    rank = math.ceil(0.9 * len(ordered))
    return float(ordered[max(rank, 1) - 1])


def check_receipt(data):
    if not isinstance(data, dict):
        fail("<root>", "receipt must be a JSON object")

    unknown = sorted(set(data) - TOP_LEVEL_FIELDS)
    if unknown:
        fail(unknown[0], "unknown top-level field (template is closed)")

    if require(data, "schema", "") != SCHEMA:
        fail("schema", "must be %r" % SCHEMA)
    if require(data, "receipt_kind", "") not in RECEIPT_KINDS:
        fail("receipt_kind", "must be one of %s" % (list(RECEIPT_KINDS),))
    require_str(data, "submitter", "")
    require_str(data, "submitted_utc", "", UTC_RE, "an ISO-8601 UTC timestamp ending in Z")
    challenge_ref = require_str(data, "challenge_ref", "")
    if "Solizardking/Crust/pull/888" not in challenge_ref:
        fail("challenge_ref", "must reference the PR #888 challenge")
    benchmark_ref = require_str(data, "benchmark_ref", "")
    if "percolator-crust/pull/42" not in benchmark_ref:
        fail("benchmark_ref", "must reference percolator-crust PR #42")

    pin = require(data, "fixture_pin", "")
    if not isinstance(pin, dict):
        fail("fixture_pin", "must be an object")
    require_str(pin, "commit", "fixture_pin", COMMIT_RE, "a full 40-hex commit SHA")
    require_str(pin, "source_sha256", "fixture_pin", SHA256_RE, "a 64-hex SHA-256")
    require_str(pin, "compiler_sha256", "fixture_pin", SHA256_RE, "a 64-hex SHA-256")

    env = require(data, "environment", "")
    if not isinstance(env, dict):
        fail("environment", "must be an object")
    require_str(env, "os", "environment")
    require_str(env, "arch", "environment")
    require_str(env, "compiler_sha256", "environment", SHA256_RE, "a 64-hex SHA-256")
    if env["compiler_sha256"] != pin["compiler_sha256"]:
        fail("environment.compiler_sha256",
             "mismatches fixture_pin.compiler_sha256")
    require_str(env, "litesvm_version", "environment")
    if "z3_version" in env and env["z3_version"] is not None \
            and not isinstance(env["z3_version"], str):
        fail("environment.z3_version", "must be a string or null")

    measurement = require(data, "measurement", "")
    if not isinstance(measurement, dict):
        fail("measurement", "must be an object")
    method = require(measurement, "method", "measurement")
    if method != MEASURED_METHOD:
        fail("measurement.method",
             "must be %r; static counts, estimates or unmeasured values are "
             "not measured CU (got %r)" % (MEASURED_METHOD, method))
    require_str(measurement, "vm", "measurement")
    require_str(measurement, "setup_exclusions", "measurement")

    builds = require(data, "builds", "")
    if not isinstance(builds, list) or not builds:
        fail("builds", "must be a non-empty list")
    build_names = set()
    for i, build in enumerate(builds):
        where = "builds[%d]" % i
        if not isinstance(build, dict):
            fail(where, "must be an object")
        name = require_str(build, "name", where)
        if name in build_names:
            fail(where + ".name", "duplicate build name %r" % name)
        build_names.add(name)
        elf_bytes = require(build, "elf_bytes", where)
        if not isinstance(elf_bytes, int) or isinstance(elf_bytes, bool) \
                or elf_bytes <= 0:
            fail(where + ".elf_bytes", "must be a positive integer")
        require_str(build, "elf_sha256", where, SHA256_RE, "a 64-hex SHA-256")

    cases = require(data, "cases", "")
    if not isinstance(cases, list) or not cases:
        fail("cases", "must be a non-empty list")
    groups = {}
    for i, case in enumerate(cases):
        where = "cases[%d]" % i
        if not isinstance(case, dict):
            fail(where, "must be an object")
        require_str(case, "case_id", where)
        build = require_str(case, "build", where)
        if build not in build_names:
            fail(where + ".build", "names no declared build (%r)" % build)
        outcome = require(case, "outcome", where)
        if outcome not in OUTCOMES:
            fail(where + ".outcome", "must be one of %s" % (list(OUTCOMES),))
        expected = require(case, "expected_outcome", where)
        if expected not in OUTCOMES:
            fail(where + ".expected_outcome",
                 "must be one of %s" % (list(OUTCOMES),))
        cu = require(case, "cu", where)
        if not isinstance(cu, int) or isinstance(cu, bool) or cu < 0:
            fail(where + ".cu", "must be a non-negative integer (measured CU)")
        if outcome != expected:
            note = case.get("mismatch_note")
            if not isinstance(note, str) or not note.strip():
                fail(where + ".mismatch_note",
                     "outcome %r != expected %r and no mismatch_note "
                     "accounts for it" % (outcome, expected))
        groups.setdefault((build, outcome), []).append(cu)

    aggregates = require(data, "aggregates", "")
    if not isinstance(aggregates, dict):
        fail("aggregates", "must be an object")
    expected_keys = {"%s.%s" % key for key in groups}
    if set(aggregates) != expected_keys:
        missing = sorted(expected_keys - set(aggregates))
        extra = sorted(set(aggregates) - expected_keys)
        if missing:
            fail("aggregates." + missing[0],
                 "missing aggregate group present in cases")
        fail("aggregates." + extra[0],
             "aggregate group with no matching cases")
    for key in sorted(expected_keys):
        build, outcome = key.rsplit(".", 1)
        values = groups[(build, outcome)]
        agg = aggregates[key]
        where = "aggregates." + key
        if not isinstance(agg, dict):
            fail(where, "must be an object")
        for field, expected_value in (
                ("count", len(values)),
                ("total_cu", sum(values)),
                ("max_cu", max(values))):
            got = require(agg, field, where)
            if got != expected_value:
                fail("%s.%s" % (where, field),
                     "is %r but recomputes to %r from cases"
                     % (got, expected_value))
        for field, expected_value in (
                ("mean_cu", sum(values) / float(len(values))),
                ("median_cu", median(values)),
                ("p90_cu", p90(values))):
            got = require(agg, field, where)
            if not isinstance(got, (int, float)) or isinstance(got, bool) \
                    or abs(float(got) - expected_value) > AVG_TOLERANCE:
                fail("%s.%s" % (where, field),
                     "is %r but recomputes to %.4f from cases"
                     % (got, expected_value))

    verification = require(data, "verification", "")
    if not isinstance(verification, dict):
        fail("verification", "must be an object")
    runs = require(verification, "runs", "verification")
    if not isinstance(runs, int) or isinstance(runs, bool) or runs < 2:
        fail("verification.runs",
             "must be an integer >= 2 (challenge requires verifying twice "
             "with the same pinned corpus)")
    if require(verification, "runs_identical", "verification") is not True:
        fail("verification.runs_identical", "must be true")

    proof = require(data, "proof", "")
    if not isinstance(proof, dict):
        fail("proof", "must be an object")
    if require(proof, "status", "proof") not in PROOF_STATUSES:
        fail("proof.status", "must be one of %s" % (list(PROOF_STATUSES),))
    require_str(proof, "scope", "proof")

    not_tested = require(data, "not_tested", "")
    if not isinstance(not_tested, list) or not not_tested \
            or not all(isinstance(x, str) and x.strip() for x in not_tested):
        fail("not_tested",
             "must be a non-empty list of non-empty strings (the explicit "
             "'what was not tested' section)")

    return len(cases)


def main(argv):
    if len(argv) != 2:
        print("usage: check_receipt.py <receipt.json>", file=sys.stderr)
        return 1
    path = argv[1]
    try:
        with open(path, "r", encoding="utf-8") as handle:
            data = json.load(handle)
    except (OSError, ValueError) as exc:
        print("REJECT: %s: unparseable (%s)" % (path, exc))
        return 2
    try:
        case_count = check_receipt(data)
    except Reject as exc:
        print("REJECT: %s: %s" % (path, exc))
        return 2
    print("ACCEPT: %s (%d cases)" % (path, case_count))
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
