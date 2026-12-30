"""Compare ordinary bounded history records from explicit fixture inputs.

RecentBlockhashes starts from the reference's genesis queue (one-time seed)
then uses the known synthetic hashes and fixed fee. SlotHashes is conditional
on reference parent bank hashes. No full independent runtime or voting claim.
"""
import argparse
import base64
import json
import struct

from solders.pubkey import Pubkey
from research.cv14.m4 import replay as m4, ledger
from research.cv15.agave_runtime_observation import request, SLOTS

RECENT = "SysvarRecentB1ockHashes11111111111111111111"
SLOT_HASHES = "SysvarS1otHashes111111111111111111111111111"


def encode(entries, size):
    payload = struct.pack("<Q", len(entries)) + b"".join(entries)
    if len(payload) > size:
        raise ValueError("outside fixture limits")
    return payload.ljust(size, b"\0")


def recent_bytes(seed, slot, fee):
    # Newest entries first; the initial queue contains the genesis hash.
    entries = [ledger.blockhash(n) + struct.pack("<Q", fee)
               for n in range(slot, 0, -1)]
    return encode(entries + seed, 6008)


def slot_hash_bytes(parent_hashes):
    return encode([struct.pack("<Q", i) + h
                   for i, h in reversed(list(enumerate(parent_hashes)))], 20488)


def snapshot(row):
    return {str(Pubkey.from_bytes(bytes(a["key"]))): base64.b64decode(a["data"], validate=True)
            for a in row["reference_inputs"]["snapshot_accounts"]}


def compare(rows):
    if len(rows) != SLOTS + 1:
        raise AssertionError("reference count differs")
    initial = snapshot(rows[0])
    raw = initial[RECENT]
    count = struct.unpack_from("<Q", raw)[0]
    if count not in (1, 2) or len(raw) != 6008:
        raise AssertionError("unexpected initial fixture queue")
    seed = [raw[8 + i*40:48 + i*40] for i in range(count)]
    fee = m4.CONFIG.lamports_per_signature
    if SLOT_HASHES in initial:
        raise AssertionError("unexpected initial slot hashes account")
    recent, slots = 0, 0
    parents = []
    for n, row in enumerate(rows):
        if row["slot"] != n:
            raise AssertionError("slot ordering")
        current = snapshot(row)
        if current[RECENT] != recent_bytes(seed, n, fee):
            raise AssertionError(f"RecentBlockhashes differs at slot {n}")
        recent += 1
        if n:
            if current[SLOT_HASHES] != slot_hash_bytes(parents):
                raise AssertionError(f"SlotHashes differs at slot {n}")
            slots += 1
        parents.append(bytes(row["reference_inputs"]["bank_hash"]))
    return {"schema": "crust/cv15/bounded-hash-sysvars/v1",
            "recent_blockhashes_matches": recent, "slot_hashes_matches": slots,
            "reference_genesis_queue": True, "reference_parent_bank_hashes": True,
            "full_runtime_execution": False, "independent_full_bank_hash_parity": False,
            "voting": False}


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--agave", required=True)
    print(json.dumps(compare(m4.agave(parser.parse_args().agave, request())[:-1]),
                     sort_keys=True, indent=2))
