"""CV18 read-only decoder correspondence; never an admission or voting decision.

The byte-format target is the CV17 Rust comparator (bounded to 3762 bytes),
Agave 4.5.2's VoteStateV4 and delegated StakeStateV2. CV17's strict
inventory remains the only admission policy exercised here.
"""
import argparse
from collections import Counter
import hashlib
import json
from pathlib import Path
import subprocess

from crust_sdk.app import address, address_bytes
from research.cv17 import vote_stake_cases as corpus
from research.cv17.vote_state_inventory import Reader, UnsupportedVoteState
from research.cv_state_01 import pilot

MAX_BYTES = 3762
PRIOR_VOTERS_BYTES = 32 * (32 + 8 + 8) + 8 + 1
KEY = address(bytes(range(32)))


def rows(r, width, read):
    # Check available bytes before allocating or iterating. Unlike CV17,
    # this is a wire-format bound, not a vote/stake admission policy.
    count = r.number("Q")
    if count > (len(r.data) - r.pos) // width:
        raise UnsupportedVoteState("truncated collection")
    return [read() for _ in range(count)]


def decode_vote(data, key):
    """Project all supported wire variants into the Rust reference V4 fields."""
    address_bytes(key)
    r = Reader(data)
    version = r.number("I")
    if version not in (1, 2, 3):
        raise UnsupportedVoteState("unsupported vote state variant")
    node, withdrawer = r.key(), r.key()
    if version == 3:
        inflation, block = r.key(), r.key()
        inflation_bps, block_bps, pending = r.number("H"), r.number("H"), r.number("Q")
        bls = r.option(lambda: r.take(48).hex())
    else:
        inflation, block = key, node
        inflation_bps, block_bps, pending, bls = 100 * r.number("B"), 10_000, 0, None

    def vote():
        return {"latency": r.number("B") if version != 1 else 0,
                "slot": r.number("Q"), "confirmation_count": r.number("I")}

    votes = rows(r, 12 if version == 1 else 13, vote)
    root = r.option(lambda: r.number("Q"))
    voter_rows = rows(r, 40, lambda: (r.number("Q"), r.key()))
    # AuthorizedVoters::insert uses BTreeMap::insert: duplicate epoch's
    # last key wins; iteration is by epoch. CV17 policy still refuses these.
    voters = [{"epoch": epoch, "pubkey": pubkey}
              for epoch, pubkey in sorted(dict(voter_rows).items())]
    if version != 3:
        r.take(PRIOR_VOTERS_BYTES)
    credits = rows(r, 24, lambda: {"epoch": r.number("Q"), "credits": r.number("Q"),
                                  "previous_credits": r.number("Q")})
    last = {"slot": r.number("Q"), "unix_timestamp": r.number("q")}
    return {"version": "V4", "node": node, "withdrawer": withdrawer,
            "inflation_rewards_collector": inflation, "block_revenue_collector": block,
            "inflation_commission_bps": inflation_bps, "block_commission_bps": block_bps,
            "pending_delegator_rewards": pending, "bls_pubkey_compressed": bls,
            "votes": votes, "root": root,
            "root_equals_first_vote": bool(votes and root == votes[0]["slot"]),
            "authorized_voters": voters, "epoch_credits": credits, "last_timestamp": last}


def decode_stake(data):
    r = Reader(data)
    if r.number("I") != 2:
        raise UnsupportedVoteState("not delegated StakeStateV2")
    rent = r.number("Q")
    staker, withdrawer = r.key(), r.key()
    lockup = {"unix_timestamp": r.number("q"), "epoch": r.number("Q"), "custodian": r.key()}
    voter = r.key()
    delegated, activation, deactivation = r.number("Q"), r.number("Q"), r.number("Q")
    reserved, credits, flags = r.take(8).hex(), r.number("Q"), r.number("B")
    return {"version": "StakeStateV2::Stake", "stored_rent_reserve": rent,
            "staker": staker, "withdrawer": withdrawer, "lockup": lockup,
            "delegated_vote_account": voter, "delegated_lamports": delegated,
            "activation_epoch": activation, "deactivation_epoch": deactivation,
            "bootstrap_epoch_marker": activation == corpus.U64,
            "not_deactivated_epoch_marker": deactivation == corpus.U64,
            "reserved_hex": reserved, "credits_observed": credits, "flags": flags}


def project(kind, data, key=KEY):
    """Bytes only, within comparator envelope; no ownership/authorization claim."""
    if not isinstance(data, bytes) or len(data) > MAX_BYTES:
        return None, "outside comparator byte envelope"
    try:
        if kind == "vote":
            return decode_vote(data, key), None
        if kind == "stake":
            return decode_stake(data), None
        raise ValueError("unsupported kind")
    except UnsupportedVoteState as exc:
        return None, str(exc)


def classify(kind, data, answer, key=KEY, strict=None):
    """Compare raw projections with a reference, keeping CV17 policy separate."""
    if not isinstance(answer, dict) or type(answer.get("ok")) is not bool:
        raise RuntimeError("invalid reference answer")
    if answer["ok"] and not isinstance(answer.get("state"), dict):
        raise RuntimeError("missing reference state")
    projected, _ = project(kind, data, key)
    if strict is None:
        strict = corpus.crust(kind, data)
    admitted, why = strict
    if answer["ok"]:
        if projected is None:
            match = "reference only"
        elif json.dumps(projected, sort_keys=True) != json.dumps(answer["state"], sort_keys=True):
            match = "different fields"
        else:
            match = "same"
    else:
        match = "both refuse" if projected is None else "Crust only"
    if admitted is not None:
        policy = "CV17 inventory decodes"
    else:
        policy = "CV17 inventory refuses: " + str(why)
    # CV17 acceptance must never disagree with either decoder projection.
    strict_drift = admitted is not None and (
        json.dumps(projected, sort_keys=True) != json.dumps(admitted, sort_keys=True) or
        not answer["ok"] or json.dumps(answer.get("state"), sort_keys=True) != json.dumps(admitted, sort_keys=True))
    return match, policy, strict_drift


def run_reference(rows_to_compare, binary):
    raw = "".join(json.dumps({"kind": kind, "key": key, "data_hex": data.hex()}) + "\n"
                  for _, kind, key, data, _ in rows_to_compare)
    lines = subprocess.run([str(binary)], input=raw, text=True, capture_output=True,
                           check=True, timeout=120).stdout.splitlines()
    if len(lines) != len(rows_to_compare):
        raise RuntimeError("reference returned wrong number of answers")
    return list(map(json.loads, lines))


def generated(count, seed):
    return [(name, kind, KEY, data, None) for name, kind, data in corpus.cases(count, seed)]


def legacy_cases():
    """Explicit older-wire cases not supplied by CV17's V4 corpus."""
    node, withdrawer, voter = bytes([1])*32, bytes([2])*32, bytes([3])*32
    for version in (1, 2):
        latency = b"" if version == 1 else b"\x07"
        data = b"".join([corpus.u32(version), node, withdrawer, b"\x14",
            corpus.u64(1), latency, corpus.u64(12), corpus.u32(2), corpus.option(corpus.u64(12)),
            corpus.u64(1), corpus.u64(5), voter, bytes(PRIOR_VOTERS_BYTES),
            corpus.u64(0), corpus.u64(20), corpus.i64(-2)])
        yield f"legacy {version}", "vote", KEY, data, None
        yield f"legacy {version} truncated", "vote", KEY, data[:-1], None


def captured():
    e = pilot.Evidence()
    for phase in ("before", "after"):
        for key, row in sorted(e.snapshot(phase).accounts.items()):
            for kind, (decode, owner, _) in corpus.DECODERS.items():
                if row.owner == owner:
                    try:
                        admitted = decode(row)
                        strict = ({k: v for k, v in admitted.items()
                                   if k not in ("decoded_bytes", "trailing_bytes")}, None)
                    except UnsupportedVoteState as exc:
                        strict = (None, str(exc))
                    yield phase, kind, key, row.data, strict


def compare(rows_to_compare, answers):
    if len(rows_to_compare) != len(answers):
        raise RuntimeError("reference returned wrong number of answers")
    totals, policies, joint, failures = Counter(), Counter(), Counter(), []
    mismatch_count = 0
    for (name, kind, key, data, strict), answer in zip(rows_to_compare, answers):
        outcome, policy, drift = classify(kind, data, answer, key, strict)
        totals[outcome] += 1
        policies[policy] += 1
        joint[f"{outcome} | {policy}"] += 1
        if outcome not in ("same", "both refuse") or drift:
            mismatch_count += 1
            if len(failures) < 20:
                failures.append({"name": name, "kind": kind, "outcome": outcome,
                                 "strict_drift": drift, "data_sha256": hashlib.sha256(data).hexdigest()})
    return {"cases": len(rows_to_compare), "decoder_outcomes": dict(sorted(totals.items())),
            "strict_policy_outcomes": dict(sorted(policies.items())),
            "joint_outcomes": dict(sorted(joint.items())),
            "mismatch_count": mismatch_count, "failure_sample": failures}


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--reference", type=Path, required=True)
    p.add_argument("--count", type=int, default=3000)
    p.add_argument("--seed", type=int, default=1)
    mode = p.add_mutually_exclusive_group()
    mode.add_argument("--captured", action="store_true")
    mode.add_argument("--legacy", action="store_true")
    args = p.parse_args()
    if not 0 <= args.count <= 3000:
        p.error("count must be between zero and 3000")
    binary = args.reference.resolve()
    rows_to_compare = (list(captured()) if args.captured else
                       list(legacy_cases()) if args.legacy else generated(args.count, args.seed))
    result = compare(rows_to_compare, run_reference(rows_to_compare, binary))
    receipt = {"schema": "crust/cv18-decoder-correspondence/v1",
               "reference": {"agave": "4.5.2", "vote_interface": "7.4.0", "stake_interface": "5.1.1",
                             "binary_sha256": hashlib.sha256(binary.read_bytes()).hexdigest()},
               "source": ("historical local snapshots" if args.captured else
                          "legacy wire fixtures" if args.legacy else "generated fixtures"),
               "seed": None if args.captured or args.legacy else args.seed,
               "corpus_sha256": hashlib.sha256(b"".join(kind.encode() + data
                     for _, kind, _, data, _ in rows_to_compare)).hexdigest(),
               **result, "effective_stake_computed": False, "stake_set_authenticated": False,
               "vote_execution": False, "voting": False, "public_network_used": False}
    print(json.dumps(receipt, indent=2))
    raise SystemExit(bool(result["mismatch_count"]))


if __name__ == "__main__":
    main()
