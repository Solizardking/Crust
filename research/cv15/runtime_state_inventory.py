"""Inventory ordinary synthetic runtime state changes; not independent replay.

The input is the existing pinned local Agave diagnostic. Account identifiers
are not emitted. Counts are observations, not proof or bank-hash parity.
"""
import argparse
import json
from collections import Counter
from research.cv14.m4 import replay as m4
from research.cv15.agave_runtime_observation import request


def summarize(rows):
    previous = None
    count = Counter()
    unique = set()
    ever_changed = set()
    for slot, row in enumerate(rows):
        if row["slot"] != slot:
            raise ValueError("expected consecutive synthetic slots")
        accounts = row["reference_inputs"]["snapshot_accounts"]
        state = {}
        for account in accounts:
            key = bytes(account["key"])
            if len(key) != 32 or key in state:
                raise ValueError("invalid snapshot identity")
            state[key] = (
                account["lamports"], account["data"],
                bytes(account["owner"]), account["executable"],
            )
        unique.update(state)
        count["account_observations"] += len(state)
        if previous is not None:
            inserted = state.keys() - previous.keys()
            removed = previous.keys() - state.keys()
            updated = {k for k in state.keys() & previous.keys() if state[k] != previous[k]}
            count["added_observations"] += len(inserted)
            count["removed_observations"] += len(removed)
            count["updated_observations"] += len(updated)
            ever_changed.update(inserted | removed | updated)
        previous = state
    if previous is None:
        raise ValueError("empty observation")
    return {
        "schema": "crust/cv15/runtime-state-inventory/v1",
        "snapshots": len(rows),
        "unique_accounts": len(unique),
        "unique_changed_accounts": len(ever_changed),
        "account_observations": count["account_observations"],
        "added_observations": count["added_observations"],
        "removed_observations": count["removed_observations"],
        "updated_observations": count["updated_observations"],
        "reference_supplied_snapshot": True,
        "independent_runtime_execution": False,
        "full_bank_hash_parity": False,
        "voting": False,
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--agave", required=True)
    args = parser.parse_args()
    rows = m4.agave(args.agave, request())
    print(json.dumps(summarize(rows[:-1]), sort_keys=True, indent=2))


if __name__ == "__main__":
    main()
