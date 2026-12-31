"""Read-only bounded VoteStateV4 inventory from verified local snapshot bytes.
Not an implementation of vote processing, consensus, stake or tower.
Reference: solana-vote-interface 7.4.0, Cargo.lock-pinned crate SHA256
e7c23ddb8428acee504c610e66d9352e4ab249ef0440fc3007336aa824c1a80b.
"""
import hashlib
import json
import struct

from crust_sdk.app import address
from research.cv17.message import VOTE
from research.cv_state_01 import pilot

SIZE = 3762
SCHEMA = "crust/cv17-vote-state-inventory/v1"


class UnsupportedVoteState(ValueError):
    pass


class Reader:
    def __init__(self, data):
        self.data, self.pos = data, 0

    def take(self, length):
        if length < 0 or self.pos + length > len(self.data):
            raise UnsupportedVoteState("truncated vote state")
        result = self.data[self.pos:self.pos + length]
        self.pos += length
        return result

    def number(self, fmt):
        return struct.unpack("<" + fmt, self.take(struct.calcsize("<" + fmt)))[0]

    def key(self):
        return address(self.take(32))

    def option(self, read):
        flag = self.number("B")
        if flag not in (0, 1):
            raise UnsupportedVoteState("invalid option discriminant")
        return read() if flag else None

    def rows(self, maximum, read):
        count = self.number("Q")
        if count > maximum:
            raise UnsupportedVoteState("unsupported collection size")
        return [read() for _ in range(count)]


def decode(row):
    # The initial pilot is deliberately narrower than the Agave deserializer.
    # Refuse older variants and unknown/non-canonical encodings explicitly.
    if row.owner != VOTE or row.executable or len(row.data) != SIZE:
        raise UnsupportedVoteState("not a supported owned nonexecutable vote account")
    r = Reader(row.data)
    if r.number("I") != 3:
        raise UnsupportedVoteState("only VoteStateV4 supported")
    node, withdrawer = r.key(), r.key()
    inflation, block = r.key(), r.key()
    inflation_bps, block_bps, pending = r.number("H"), r.number("H"), r.number("Q")
    if max(inflation_bps, block_bps) > 10_000:
        raise UnsupportedVoteState("unsupported commission")
    bls = r.option(lambda: r.take(48).hex())
    votes = r.rows(31, lambda: {"latency":r.number("B"),"slot":r.number("Q"),
                              "confirmation_count":r.number("I")})
    root = r.option(lambda:r.number("Q"))
    voters = r.rows(64, lambda:{"epoch":r.number("Q"),"pubkey":r.key()})
    credits = r.rows(64, lambda:{"epoch":r.number("Q"),"credits":r.number("Q"),
                                 "previous_credits":r.number("Q")})
    last = {"slot":r.number("Q"),"unix_timestamp":r.number("q")}
    if any(not 1 <= v["confirmation_count"] <= 31 for v in votes):
        raise UnsupportedVoteState("unsupported confirmation count")
    if any(a["slot"] >= b["slot"] for a,b in zip(votes,votes[1:])):
        raise UnsupportedVoteState("unordered vote slots")
    if not voters or any(a["epoch"] >= b["epoch"] for a,b in zip(voters,voters[1:])):
        raise UnsupportedVoteState("missing or noncanonical voter epochs")
    if any(c["previous_credits"] > c["credits"] for c in credits):
        raise UnsupportedVoteState("invalid credit history")
    if any(a["epoch"] >= b["epoch"] for a,b in zip(credits,credits[1:])):
        raise UnsupportedVoteState("unordered credit epochs")
    # Agave permits trailing buffer bytes; report rather than infer semantics.
    return {"version":"V4","node":node,"withdrawer":withdrawer,
            "inflation_rewards_collector":inflation,"block_revenue_collector":block,
            "inflation_commission_bps":inflation_bps,"block_commission_bps":block_bps,
            "pending_delegator_rewards":pending,"bls_pubkey_compressed":bls,
            "votes":votes,"root":root,"root_equals_first_vote":bool(votes and root == votes[0]["slot"]),
            "authorized_voters":voters,
            "epoch_credits":credits,"last_timestamp":last,
            "decoded_bytes":r.pos,"trailing_bytes":SIZE-r.pos}


def inventory(snapshot):
    rows = []
    for key,row in sorted(snapshot.accounts.items()):
        if row.owner != VOTE:
            continue
        result = {"address":key,"lamports":row.lamports,
                  "data_sha256":hashlib.sha256(row.data).hexdigest()}
        try:
            result.update(status="decoded",state=decode(row))
        except UnsupportedVoteState as exc:
            result.update(status="unsupported",reason=str(exc))
        rows.append(result)
    return {"slot":snapshot.slot,"snapshot_bank_hash":snapshot.bank_hash,
            "vote_accounts":rows, "decoded":sum(r["status"]=="decoded" for r in rows),
            "unsupported":sum(r["status"]=="unsupported" for r in rows)}


def receipt():
    evidence=pilot.Evidence()
    return {"schema":SCHEMA,
            "reference":{"agave":"4.5.2","vote_interface":"7.4.0",
                         "crate_sha256":"e7c23ddb8428acee504c610e66d9352e4ab249ef0440fc3007336aa824c1a80b"},
            "snapshots":[inventory(evidence.snapshot(p)) for p in ("before","after")],
            "snapshot_source":"CV-STATE-01 pinned local fixtures",
            "authenticated_by_stake_votes":False,"vote_execution":False,
            "fork_choice":False,"voting":False,"public_network_used":False,
            "rust_reference_differential":False}


if __name__ == "__main__":
    print(json.dumps(receipt(),indent=1))
