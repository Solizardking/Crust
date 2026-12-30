"""Classify state changes in an ordinary, isolated Agave empty-block fixture.

Only public synthetic account identifiers, field names and counts are emitted.
This is a coverage inventory, not an independently executed bank.
"""
import argparse
import base64
from collections import defaultdict
import json
from solders.pubkey import Pubkey
from solders import sysvar
from research.cv14.m4 import replay as m4
from research.cv15.agave_runtime_observation import request

FIELDS = ("lamports", "data", "owner", "executable")
LABELS = {str(getattr(sysvar, n)): n for n in (
    "CLOCK", "RENT", "EPOCH_SCHEDULE", "RECENT_BLOCKHASHES",
    "SLOT_HASHES", "SLOT_HISTORY", "STAKE_HISTORY", "INSTRUCTIONS",
) if hasattr(sysvar, n)}


def classify(rows):
    previous = None
    changes = defaultdict(lambda: {"added": 0, "removed": 0,
                                  "updated": 0, "fields": set(), "lengths": set()})
    for slot, row in enumerate(rows):
        if row["slot"] != slot:
            raise ValueError("expected consecutive local fixture slots")
        current = {}
        for a in row["reference_inputs"]["snapshot_accounts"]:
            key = str(Pubkey.from_bytes(bytes(a["key"])))
            if key in current:
                raise ValueError("duplicate account")
            current[key] = (a["lamports"], base64.b64decode(a["data"], validate=True),
                            bytes(a["owner"]), a["executable"])
        if previous is not None:
            for key in previous.keys() | current.keys():
                before, after = previous.get(key), current.get(key)
                if before == after:
                    continue
                record = changes[key]
                if before is None:
                    record["added"] += 1
                elif after is None:
                    record["removed"] += 1
                else:
                    record["updated"] += 1
                    record["fields"].update(f for f, a, b in zip(FIELDS, before, after, strict=True) if a != b)
                record["lengths"].update(len(a[1]) for a in (before, after) if a is not None)
        previous = current
    if previous is None:
        raise ValueError("empty fixture")
    return {"schema": "crust/cv15/runtime-change-classes/v1",
            "changed_records": [{"account": key, "name": LABELS.get(key, "unclassified"),
                                "added": r["added"], "removed": r["removed"], "updated": r["updated"],
                                "changed_fields": sorted(r["fields"]), "data_lengths": sorted(r["lengths"])}
                                for key, r in sorted(changes.items())],
            "reference_supplied_snapshot": True, "independent_runtime_execution": False,
            "full_bank_hash_parity": False, "voting": False}


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--agave", required=True)
    print(json.dumps(classify(m4.agave(p.parse_args().agave, request())[:-1]),
                     sort_keys=True, indent=2))
