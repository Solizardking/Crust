"""One form for what we have read about a chain: `crust/reading/v1`. It is the same for the page, the agent tools and a later shadow bank.

A reading holds facts. Its state is worked out from them each time somebody looks, so an old page cannot go on saying that all is well, and nobody can
hand in a state. Nothing here signs, votes, sends or asks a server.

    python -m studio.reading             the recorded replay of this repository
    python -m studio.reading status.json a saved answer of an observer's /health
"""
from __future__ import annotations

import json
from pathlib import Path
import sys
import time

ROOT = Path(__file__).resolve().parents[1]
SCHEMA = "crust/reading/v1"
FRESH = 60              # seconds. The observer itself says "behind" from 150 slots, which is about this long
NEAR = 150              # slots
EVIDENCE = {
    "rpc_report": "One RPC server said this. Nobody here checked it.",
    "recorded_replay": "Our own bank ran recorded blocks again. It says nothing about the chain today.",
    "shadow_replay": "Our own bank follows the chain and runs each block.",
}
AGREEMENT = ("same", "different", "not_compared")
FIELDS = {"schema", "subject", "network", "evidence", "reference", "reference_slot", "slot", "observed_at", "agreement", "complete", "not_checked"}
STATES = {
    "unavailable": "There is no reading.",
    "stale": "The last reading is too old to say anything about now.",
    "different": "Our result is another one than the reference. Stop and look.",
    "behind": "It is too far behind the reference.",
    "reported": "A server reports this. It is not our own result.",
    "incomplete": "What was compared is the same, but not everything was compared.",
    "same_as_recording": "Everything in the recording is the same.",
    "same_as_reference": "Everything up to this slot is the same as the reference.",
}


class Bad(ValueError):
    pass


def _need(good, why):
    if not good:
        raise Bad(why)


def _count(value):
    return type(value) is int and 0 <= value < 2**63


def check(reading):
    """The reading itself, or `Bad`. An unknown field is refused, so a state or a `verified` that somebody added is too."""
    _need(type(reading) is dict and reading.keys() == FIELDS and reading["schema"] == SCHEMA, "not a reading of this version")
    _need(all(type(reading[k]) is str and 0 < len(reading[k]) <= 200 for k in ("subject", "network", "reference")), "no subject, network or reference")
    _need(reading["evidence"] in EVIDENCE and reading["agreement"] in AGREEMENT and type(reading["complete"]) is bool, "unknown kind of evidence or agreement")
    _need(all(reading[k] is None or _count(reading[k]) for k in ("slot", "reference_slot", "observed_at")), "a slot or a time that is no whole number")
    _need(type(reading["not_checked"]) is list and all(type(t) is str and 0 < len(t) <= 200 for t in reading["not_checked"]), "what was not checked is no list of texts")
    _need(reading["evidence"] != "rpc_report" or (reading["agreement"] == "not_compared" and not reading["complete"]), "a server's report compares nothing")
    _need(not reading["complete"] or (reading["agreement"] != "not_compared" and not reading["not_checked"]), "complete, but not everything was compared")
    _need(reading["complete"] or reading["not_checked"], "not complete, and it does not say what is missing")
    return reading


def state(reading, now):
    """What the facts say at the time `now`. The worst one counts."""
    r = check(reading)
    if r["slot"] is None or r["agreement"] == "not_compared" and r["evidence"] != "rpc_report":
        return "unavailable"
    if r["agreement"] == "different":
        return "different"
    if r["evidence"] != "recorded_replay":
        if r["observed_at"] is None or r["reference_slot"] is None:
            return "unavailable"
        if not 0 <= now - r["observed_at"] <= FRESH:
            return "stale"
        if abs(r["reference_slot"] - r["slot"]) > NEAR:
            return "behind"
    if r["evidence"] == "rpc_report":
        return "reported"
    if not r["complete"]:
        return "incomplete"
    return "same_as_recording" if r["evidence"] == "recorded_replay" else "same_as_reference"


def shown(reading, now=None):
    """The reading with what follows from it, for a page or an answer."""
    now = int(time.time()) if now is None else now
    found = state(reading, now)
    both = reading["slot"] is not None and reading["reference_slot"] is not None
    return {**reading, "state": found, "state_text": STATES[found], "evidence_text": EVIDENCE[reading["evidence"]], "looked_at": now,
            "lag_slots": reading["reference_slot"] - reading["slot"] if both else None,
            "age_seconds": now - reading["observed_at"] if reading["observed_at"] is not None else None,
            "voting": "NO-GO", "can_sign": False}


def from_observer(status, asked_at):
    """A `crust/observer-status/v1` answer that came in at `asked_at`. Anything missing or odd becomes unknown."""
    got = status if type(status) is dict and status.get("schema") == "crust/observer-status/v1" else {}
    slot, behind, since = (got.get(k) if _count(got.get(k)) else None for k in ("slot", "slots_behind", "seconds_since_block"))
    listed = [t[:200] for t in got.get("not_checked") or [] if type(t) is str and t][:20] if type(got.get("not_checked")) is list else []
    text = lambda value, other: value[:200] if type(value) is str and value else other
    return check({
        "schema": SCHEMA, "subject": "crust-observer", "network": text(got.get("cluster"), "unknown"), "evidence": "rpc_report", "reference": text(got.get("server"), "unknown"),
        "slot": slot, "reference_slot": slot + behind if slot is not None and behind is not None else None,
        "observed_at": asked_at - since if since is not None and asked_at >= since else None,
        "agreement": "not_compared", "complete": False, "not_checked": listed or ["anything at all"],
    })


def from_block_replay(receipt):
    """The recorded blocks of CV-17. It is complete only when the receipt also has the whole bank's hash."""
    _need(type(receipt) is dict and receipt.get("schema") == "crust/cv17-full-block-replay/receipt/v1", "not this receipt")
    did, accounts, claims = receipt["execution"], receipt["slot_72_state_agreement"], receipt["claims"]
    same = did["same"] == did["transactions"] > 0 and not (did["different"] or did["unsupported"] or did["blocked"]) and accounts["modeled_scope_accounts_same"] == accounts["modeled_scope_accounts_total"] > 0
    whole = claims["whole_bank_hash_computed"] is True
    return check({
        "schema": SCHEMA, "subject": "crust-bank", "network": "private recording", "evidence": "recorded_replay", "reference": "Agave 4.5.2",
        "slot": receipt["snapshot_after"]["slot"], "reference_slot": receipt["snapshot_after"]["slot"], "observed_at": None,
        "agreement": "same" if same else "different", "complete": whole, "not_checked": [] if whole else ["the hash of the whole bank"],
    })


def main(args):
    if args:
        reading = from_observer(json.loads(Path(args[0]).read_text(encoding="utf-8")), int(time.time()))
    else:
        reading = from_block_replay(json.loads((ROOT / "research/cv17/block-replay-receipt.json").read_text(encoding="utf-8")))
    print(json.dumps(shown(reading), indent=2))


if __name__ == "__main__":
    main(sys.argv[1:])
