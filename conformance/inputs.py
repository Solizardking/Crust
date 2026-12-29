"""Strict JSON <-> typed-IR conversion for conformance inputs.

The wire format is a JSON rendering of the existing typed inputs of
``core.evaluate`` / ``core.step`` (Policy, Quote, Evidence, State, Target).
Validation is fail-closed: unknown fields, missing fields, wrong JSON
types (including booleans where an integer is required) and ambiguous
values are rejected with a specific diagnostic instead of being coerced.
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from core import Amount, Evidence, Policy, Quote, State, Target

INPUTS_SCHEMA = "crust/conformance-inputs/v1"
FIXTURE_MODE = "fixture"

_TOP_KEYS = {"schema", "mode", "policy", "target", "quote", "evidence", "state"}
_POLICY_KEYS = {"name", "amount_atoms"}
_QUOTE_KEYS = {"request", "recipient"}
_EVIDENCE_KEYS = {"target", "receipt_id", "request", "recipient", "asset",
                  "amount_atoms", "evidence_kind"}
_STATE_KEYS = {"used"}


class InputError(ValueError):
    """A conformance input document is malformed or ambiguous."""


def _exact_keys(obj, expected, where):
    if type(obj) is not dict:
        raise InputError(f"{where}: expected a JSON object")
    unknown = sorted(set(obj) - expected)
    missing = sorted(expected - set(obj))
    if unknown:
        raise InputError(f"{where}: unknown field(s): {', '.join(unknown)}")
    if missing:
        raise InputError(f"{where}: missing field(s): {', '.join(missing)}")


def _string(value, where):
    if type(value) is not str or not value:
        raise InputError(f"{where}: expected a non-empty string")
    return value


def _atoms(value, where):
    if type(value) is not int:  # bool is a subclass of int; reject it too.
        raise InputError(f"{where}: expected an integer amount in atoms")
    return value


def _target(value, where):
    _string(value, where)
    try:
        return Target(value)
    except ValueError:
        raise InputError(f"{where}: unknown target {value!r}") from None


def parse_inputs(obj):
    """Return (policy, target, quote, evidence, state, mode) or raise InputError."""
    _exact_keys(obj, _TOP_KEYS, "inputs")
    if obj["schema"] != INPUTS_SCHEMA:
        raise InputError(f"inputs.schema: expected {INPUTS_SCHEMA!r}, got {obj['schema']!r}")
    mode = _string(obj["mode"], "inputs.mode")
    target = _target(obj["target"], "inputs.target")

    _exact_keys(obj["policy"], _POLICY_KEYS, "inputs.policy")
    _exact_keys(obj["quote"], _QUOTE_KEYS, "inputs.quote")
    _exact_keys(obj["evidence"], _EVIDENCE_KEYS, "inputs.evidence")
    _exact_keys(obj["state"], _STATE_KEYS, "inputs.state")

    try:
        policy = Policy(_string(obj["policy"]["name"], "inputs.policy.name"),
                        Amount(_atoms(obj["policy"]["amount_atoms"],
                                      "inputs.policy.amount_atoms")))
        quote = Quote(_string(obj["quote"]["request"], "inputs.quote.request"),
                      _string(obj["quote"]["recipient"], "inputs.quote.recipient"))
        ev = obj["evidence"]
        evidence = Evidence(
            _target(ev["target"], "inputs.evidence.target"),
            _string(ev["receipt_id"], "inputs.evidence.receipt_id"),
            _string(ev["request"], "inputs.evidence.request"),
            _string(ev["recipient"], "inputs.evidence.recipient"),
            _string(ev["asset"], "inputs.evidence.asset"),
            Amount(_atoms(ev["amount_atoms"], "inputs.evidence.amount_atoms")),
            _string(ev["evidence_kind"], "inputs.evidence.evidence_kind"))
    except ValueError as exc:  # core identifier/amount validation
        raise InputError(f"inputs: {exc}") from None

    used_raw = obj["state"]["used"]
    if type(used_raw) is not list:
        raise InputError("inputs.state.used: expected a list of [target, receipt_id] pairs")
    used = []
    for entry in used_raw:
        if (type(entry) is not list or len(entry) != 2
                or type(entry[0]) is not str or type(entry[1]) is not str):
            raise InputError("inputs.state.used: each entry must be a "
                             "[target, receipt_id] pair of strings")
        used.append((entry[0], entry[1]))
    if used != sorted(used) or len(set(used)) != len(used):
        raise InputError("inputs.state.used: entries must be sorted and unique "
                         "(canonical State form)")
    return policy, target, quote, evidence, State(tuple(used)), mode


def inputs_to_json(policy, target, quote, evidence, state, mode=FIXTURE_MODE):
    """Render typed inputs in the strict wire format (inverse of parse_inputs)."""
    return {
        "schema": INPUTS_SCHEMA,
        "mode": mode,
        "policy": {"name": policy.name, "amount_atoms": policy.amount.atoms},
        "target": target.value,
        "quote": {"request": quote.request, "recipient": quote.recipient},
        "evidence": {
            "target": evidence.target.value,
            "receipt_id": evidence.receipt_id,
            "request": evidence.request,
            "recipient": evidence.recipient,
            "asset": evidence.asset,
            "amount_atoms": evidence.amount.atoms,
            "evidence_kind": evidence.evidence_kind,
        },
        "state": {"used": [list(pair) for pair in state.used]},
    }
