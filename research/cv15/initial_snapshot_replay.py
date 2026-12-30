"""Offline bounded empty-block replay from ONE initial reference account snapshot.

Later reference snapshots are comparison outputs only. The initial account set
is supplied rather than built from genesis config. No independent genesis,
general runtime, PoH, network, consensus, or voting claim.
"""
import argparse
import base64
import hashlib
import json
import struct

from solders.pubkey import Pubkey
from research.cv14.m4 import ledger, replay as m4
from research.cv15.agave_runtime_observation import request, SLOTS
from research.cv15.bounded_sysvar_bytes import CLOCK, HISTORY, clock_bytes, history_bytes
from research.cv15.bounded_hash_sysvars import RECENT, SLOT_HASHES, recent_bytes, slot_hash_bytes
from research.cv15.snapshot_bank_hash import lattice


def address_bytes(key):
    return list(bytes(Pubkey.from_string(key)))


def account_map(rows):
    out = {}
    for row in rows:
        key = str(Pubkey.from_bytes(bytes(row["key"])))
        if key in out:
            raise ValueError("duplicate fixture account")
        out[key] = dict(row)
    return out


def with_data(row, data):
    return {**row, "data": base64.b64encode(data).decode("ascii")}


def bank_digest(accounts, parent, last):
    words = lattice(accounts.values())
    outer = hashlib.sha256(parent + struct.pack("<Q", 0) + last).digest()
    return hashlib.sha256(outer + struct.pack("<1024H", *words)).digest()


def replay(initial_rows):
    state = account_map(initial_rows)
    raw = base64.b64decode(state[RECENT]["data"], validate=True)
    count = struct.unpack_from("<Q", raw)[0]
    if len(raw) != 6008 or count not in (1, 2) or SLOT_HASHES in state:
        raise ValueError("unexpected initial fixture state")
    seed = [raw[8 + i*40:48 + i*40] for i in range(count)]
    parent = bytes(32)
    parents = []
    for slot in range(SLOTS + 1):
        if slot:
            for key, data in ((CLOCK, clock_bytes(slot)),
                              (HISTORY, history_bytes(slot)),
                              (RECENT, recent_bytes(seed, slot, m4.CONFIG.lamports_per_signature))):
                state[key] = with_data(state[key], data)
            data = slot_hash_bytes(parents)
            # Same sysvar owner as the existing Clock account; fixed fixture rent.
            state[SLOT_HASHES] = {
                "key": address_bytes(SLOT_HASHES),
                "lamports": (128 + len(data)) * m4.CONFIG.rent_per_byte,
                "owner": list(state[CLOCK]["owner"]),
                "executable": False,
                "data": base64.b64encode(data).decode("ascii"),
            }
        digest = bank_digest(state, parent, ledger.blockhash(slot))
        yield dict(state), digest
        parents.append(digest)
        parent = digest


def compare(rows):
    if len(rows) != SLOTS + 1:
        raise AssertionError("unexpected reference length")
    states = replay(rows[0]["reference_inputs"]["snapshot_accounts"])
    matching_hashes = compared_accounts = 0
    for slot, ((state, digest), row) in enumerate(zip(states, rows, strict=True)):
        if row["slot"] != slot:
            raise AssertionError("reference slot mismatch")
        fields = row["reference_inputs"]
        expected = account_map(fields["snapshot_accounts"])
        if state != expected:
            changed = sorted(k for k in state.keys() | expected.keys()
                             if state.get(k) != expected.get(k))
            raise AssertionError(f"slot {slot}: represented account state differs: {changed}")
        if digest != bytes(fields["bank_hash"]):
            raise AssertionError(f"slot {slot}: independent fixture hash differs")
        matching_hashes += 1
        compared_accounts += len(state)
    return {"schema": "crust/cv15/initial-snapshot-empty-replay/v1",
            "reference": "Agave 4.5.2",
            "bank_hash_matches": matching_hashes,
            "represented_account_comparisons": compared_accounts,
            "initial_reference_snapshot": True,
            "later_reference_state_used_for_execution": False,
            "later_reference_parent_hashes_used_for_execution": False,
            "full_runtime_execution": False,
            "independent_full_bank_hash_parity": False,
            "voting": False}


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--agave", required=True)
    print(json.dumps(compare(m4.agave(parser.parse_args().agave, request())[:-1]),
                     sort_keys=True, indent=2))
