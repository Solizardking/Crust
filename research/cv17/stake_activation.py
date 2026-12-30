"""A conservative, stateless subset of the pinned stake activation calculation.

Only cases whose effective/activating/deactivating stake does not need epoch
history are admitted. No public stake authentication or voting.
"""
import hashlib
import json

from research.cv17 import stake_inventory as s
from research.cv_state_01 import pilot

MAX = (1 << 64) - 1
SCHEMA = "crust/cv17-stake-activation-subset/v1"


class NeedsHistory(ValueError):
    pass


def activation(stake, activation_epoch, deactivation_epoch, target_epoch):
    if any(type(v) is not int or not 0 <= v <= MAX
           for v in (stake, activation_epoch, deactivation_epoch, target_epoch)):
        raise ValueError("expected u64 stake and epochs")
    if target_epoch > deactivation_epoch:
        raise NeedsHistory("cooldown requires epoch history")
    if activation_epoch == MAX:
        effective, activating = stake, 0
    elif activation_epoch == deactivation_epoch:
        effective, activating = 0, 0
    elif target_epoch < activation_epoch:
        effective, activating = 0, 0
    elif target_epoch == activation_epoch:
        effective, activating = 0, stake
    else:
        raise NeedsHistory("warmup requires epoch history")
    if target_epoch == deactivation_epoch:
        return {"effective":effective,"activating":0,"deactivating":effective}
    return {"effective":effective,"activating":activating,"deactivating":0}


def local_snapshot(snap):
    by_vote={}
    rows=[]
    known = s.inventory(snap)
    for row in known["stake_accounts"]:
        if row["status"] != "decoded" or not row["target_vote_account_decoded"]:
            raise NeedsHistory("unresolved stake or vote account")
        d=row["state"]
        result=activation(d["delegated_lamports"],d["activation_epoch"],d["deactivation_epoch"],snap.context["epoch"])
        key=d["delegated_vote_account"]
        by_vote[key]=by_vote.get(key,0)+result["effective"]
        if by_vote[key]>MAX:
            raise ValueError("vote stake exceeds u64")
        rows.append({"stake_account":row["address"],"vote_account":key,
                     "stake_data_sha256":row["data_sha256"],"delegated_lamports":d["delegated_lamports"],
                     "account_lamports":row["account_lamports"],"activation_epoch":d["activation_epoch"],
                     "deactivation_epoch":d["deactivation_epoch"],"status":result})
    return {"slot":snap.slot,"epoch":snap.context["epoch"],"snapshot_bank_hash":snap.bank_hash,
            "rows":rows,"represented_effective_by_vote":by_vote}


def receipt():
    ev=pilot.Evidence()
    return {"schema":SCHEMA,"reference":{"stake_interface":"5.1.1",
                 "crate_sha256":"36bba7bab030c8e7eb0150abd8db29a959924cea44b55f89a587694706ccda9b",
                 "function":"Delegation::stake_activating_and_deactivating_v2 (history-free cases)"},
            "snapshots":[local_snapshot(ev.snapshot(p)) for p in ("before","after")],
            "scope":"only represented decoded stake accounts, history-free subset; snapshots are local and internally checked",
            "source_reference_executed":False,"full_epoch_history_supported":False,
            "stake_set_authenticated":False,"fork_choice":False,"voting":False}


if __name__ == "__main__":
    print(json.dumps(receipt(),indent=1))
