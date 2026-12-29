"""Offline verification of a Crust v1 fixture receipt.

Takes the original typed inputs (conformance inputs v1 JSON) plus a
candidate receipt, reconstructs the expected receipt with the existing
``core.evaluate`` and compares the ENTIRE receipt field by field. The
schema, mode and claim are checked explicitly; unknown or missing
receipt fields are rejected. A digest alone is never accepted as proof,
and this tool grants no access and moves no value.

Usage:
    python3 -m conformance.verify_receipt --inputs inputs.json --receipt receipt.json
    python3 -m conformance.verify_receipt --case fixtures/edge-positive.json
    python3 -m conformance.verify_receipt --case fixtures/edge-positive.json --receipt receipt.json

Exit codes: 0 = receipt matches the reconstructed receipt exactly;
2 = rejection (mismatch, unsupported mode, malformed receipt);
3 = malformed inputs/case document.
"""
import argparse
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from core import evaluate, step
from conformance.inputs import FIXTURE_MODE, InputError, parse_inputs

RECEIPT_SCHEMA = "crust/verification-receipt/v1"
RECEIPT_CLAIM = "crust-fixture-transition/v1"
RECEIPT_KEYS = {"schema", "mode", "target", "verdict", "claim",
                "policy_sha256", "quote_sha256", "evidence_sha256",
                "pre_state_sha256", "post_state_sha256",
                "kernel_proof", "chain_anchor"}


def validate_receipt_shape(receipt):
    """Return a list of shape problems (empty list means well-formed)."""
    if type(receipt) is not dict:
        return ["receipt: expected a JSON object"]
    problems = []
    unknown = sorted(set(receipt) - RECEIPT_KEYS)
    missing = sorted(RECEIPT_KEYS - set(receipt))
    if unknown:
        problems.append(f"receipt: unknown field(s): {', '.join(unknown)}")
    if missing:
        problems.append(f"receipt: missing field(s): {', '.join(missing)}")
    if receipt.get("schema") != RECEIPT_SCHEMA:
        problems.append(f"receipt.schema: expected {RECEIPT_SCHEMA!r}, "
                        f"got {receipt.get('schema')!r}")
    if receipt.get("mode") != FIXTURE_MODE:
        problems.append(f"receipt.mode: expected {FIXTURE_MODE!r}, "
                        f"got {receipt.get('mode')!r}")
    if receipt.get("claim") != RECEIPT_CLAIM:
        problems.append(f"receipt.claim: expected {RECEIPT_CLAIM!r}, "
                        f"got {receipt.get('claim')!r}")
    return problems


def compare_receipts(expected, candidate):
    """Field-by-field diagnostics; empty list means an exact match."""
    diffs = []
    for key in sorted(RECEIPT_KEYS):
        if candidate.get(key) != expected.get(key):
            diffs.append(f"receipt.{key}: expected {expected.get(key)!r}, "
                         f"got {candidate.get(key)!r}")
    return diffs


def verify(inputs_obj, receipt):
    """Return (exit_code, messages). Pure and offline."""
    try:
        policy, target, quote, evidence, state, mode = parse_inputs(inputs_obj)
    except InputError as exc:
        return 3, [f"inputs rejected: {exc}"]
    if mode != FIXTURE_MODE:
        try:
            step(policy, target, quote, evidence, state, mode=mode)
        except NotImplementedError:
            return 2, [f"mode {mode!r} is unsupported: live adapters are "
                       "disabled; failing closed"]
        return 2, [f"mode {mode!r} is unsupported: only 'fixture' receipts "
                   "can be verified offline"]
    problems = validate_receipt_shape(receipt)
    if problems:
        return 2, problems
    _, expected = evaluate(policy, target, quote, evidence, state)
    diffs = compare_receipts(expected, receipt)
    if diffs:
        return 2, ["receipt mismatch:"] + diffs
    return 0, [f"receipt matches reconstructed {RECEIPT_SCHEMA} receipt "
               f"(verdict {expected['verdict']!r}); this is a fixture "
               "conformance check only, not a kernel proof or chain anchor"]


def _load_json(path, what):
    try:
        return json.loads(Path(path).read_text()), None
    except (OSError, json.JSONDecodeError) as exc:
        return None, f"cannot read {what} {path}: {exc}"


def main(argv=None):
    parser = argparse.ArgumentParser(
        description="Verify a Crust v1 fixture receipt offline.")
    parser.add_argument("--inputs", help="conformance inputs v1 JSON file")
    parser.add_argument("--receipt", help="candidate receipt JSON file")
    parser.add_argument("--case", help="conformance case file (supplies the "
                                       "inputs and, without --receipt, the "
                                       "expected receipt)")
    args = parser.parse_args(argv)

    if args.case:
        case, err = _load_json(args.case, "case")
        if err:
            print(err, file=sys.stderr)
            return 3
        if type(case) is not dict or "inputs" not in case or "expected" not in case:
            print("case: expected an object with 'inputs' and 'expected'",
                  file=sys.stderr)
            return 3
        inputs_obj = case["inputs"]
        if args.receipt:
            receipt, err = _load_json(args.receipt, "receipt")
            if err:
                print(err, file=sys.stderr)
                return 2
        elif case["expected"].get("kind") == "receipt":
            receipt = case["expected"]["receipt"]
        else:
            # Error case: success means verification fails closed, nonzero.
            try:
                policy, target, quote, evidence, state, mode = parse_inputs(inputs_obj)
            except InputError as exc:
                print(f"inputs rejected: {exc}", file=sys.stderr)
                return 3
            try:
                step(policy, target, quote, evidence, state, mode=mode)
            except NotImplementedError:
                print(f"case {case.get('case_id')}: live/unsupported mode "
                      "failed closed as expected (no receipt produced)")
                return 0
            print(f"case {case.get('case_id')}: expected a fail-closed "
                  "error but the transition ran", file=sys.stderr)
            return 2
    elif args.inputs and args.receipt:
        inputs_obj, err = _load_json(args.inputs, "inputs")
        if err:
            print(err, file=sys.stderr)
            return 3
        receipt, err = _load_json(args.receipt, "receipt")
        if err:
            print(err, file=sys.stderr)
            return 2
    else:
        parser.error("provide --case, or both --inputs and --receipt")

    code, messages = verify(inputs_obj, receipt)
    stream = sys.stdout if code == 0 else sys.stderr
    for message in messages:
        print(message, file=stream)
    return code


if __name__ == "__main__":
    raise SystemExit(main())
