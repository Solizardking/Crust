"""Read-only StakeStateV2 delegated-state inventory from private Agave snapshots.

Not effective stake, activation calculation, vote weight or consensus.
Reference: solana-stake-interface 5.1.1 (CV17 Cargo.lock).
"""
import hashlib
import json

from research.cv17.vote_state_inventory import Reader, UnsupportedVoteState, inventory as vote_inventory
from research.cv_state_01 import pilot

STAKE = "Stake11111111111111111111111111111111111111"
SIZE = 200
SCHEMA = "crust/cv17-stake-vote-inventory/v1"
MAX = (1 << 64) - 1


def decode(row):
    if row.owner != STAKE or row.executable or len(row.data) != SIZE:
        raise UnsupportedVoteState("not a supported stake account")
    r = Reader(row.data)
    if r.number("I") != 2:
        raise UnsupportedVoteState("only delegated StakeStateV2 supported")
    rent = r.number("Q") # deprecated stored value, not current rent
    staker, withdrawer = r.key(), r.key()
    lockup = {"unix_timestamp":r.number("q"),"epoch":r.number("Q"),"custodian":r.key()}
    voter = r.key()
    delegated, activation, deactivation = r.number("Q"),r.number("Q"),r.number("Q")
    reserved = r.take(8).hex()
    credits, flags = r.number("Q"),r.number("B")
    if flags & ~1:
        raise UnsupportedVoteState("unrecognized stake flags")
    # Never convert deprecated reserved bytes to a floating point policy.
    return {"version":"StakeStateV2::Stake","stored_rent_reserve":rent,
            "staker":staker,"withdrawer":withdrawer,"lockup":lockup,
            "delegated_vote_account":voter,"delegated_lamports":delegated,
            "activation_epoch":activation,"deactivation_epoch":deactivation,
            "bootstrap_epoch_marker":activation==MAX,
            "not_deactivated_epoch_marker":deactivation==MAX,
            "reserved_hex":reserved,"credits_observed":credits,"flags":flags,
            "decoded_bytes":r.pos,"trailing_bytes":SIZE-r.pos}


def inventory(snap):
    votes=vote_inventory(snap)
    known={r["address"] for r in votes["vote_accounts"] if r["status"]=="decoded"}
    rows=[]
    for key,row in sorted(snap.accounts.items()):
        if row.owner!=STAKE:
            continue
        result={"address":key,"account_lamports":row.lamports,
                "data_sha256":hashlib.sha256(row.data).hexdigest()}
        try:
            parsed=decode(row)
            result.update(status="decoded",state=parsed,
                          target_vote_account_decoded=parsed["delegated_vote_account"] in known)
        except UnsupportedVoteState as exc:
            result.update(status="unsupported",reason=str(exc))
        rows.append(result)
    return {"slot":snap.slot,"snapshot_bank_hash":snap.bank_hash,
            "vote_accounts_decoded":votes["decoded"],"stake_accounts":rows,
            "decoded":sum(r["status"]=="decoded" for r in rows),
            "unsupported":sum(r["status"]=="unsupported" for r in rows)}


def receipt():
    e=pilot.Evidence()
    return {"schema":SCHEMA,"reference":{"agave":"4.5.2","stake_interface":"5.1.1",
              "crate_sha256":"36bba7bab030c8e7eb0150abd8db29a959924cea44b55f89a587694706ccda9b"},
            "snapshots":[inventory(e.snapshot(p)) for p in ("before","after")],
            "effective_stake_computed":False,"stake_set_authenticated":False,
            "rust_reference_differential":False,"voting":False,
            "public_network_used":False}


if __name__=="__main__":
    print(json.dumps(receipt(),indent=1))
