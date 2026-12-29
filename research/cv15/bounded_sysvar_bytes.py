"""Independent byte construction for two bounded synthetic runtime sysvars.

Only consecutive slots 0..16, an unchanged epoch, and the fixed zero-time
genesis fixture are supported. No network, voting, or complete bank replay.
See Agave v4.5.2 runtime/src/bank.rs and solana-slot-history 3.2.0.
"""
import argparse
import base64
import json
import struct

from research.cv14.m4 import replay as m4
from research.cv15.agave_runtime_observation import request, SLOTS
from solders.pubkey import Pubkey

CLOCK = "SysvarC1ock11111111111111111111111111111111"
HISTORY = "SysvarS1otHistory11111111111111111111111111"
HISTORY_BITS = 1_048_576
# Pinned solana-clock 4.0.0 SDK genesis default, not live cluster timing.
SLOT_DURATION_NS = 300_000_000


def clock_bytes(slot):
    if not 0 <= slot <= SLOTS:
        raise ValueError("outside bounded fixture")
    # Fixed fixture: initial timestamp at slot zero and no later vote updates.
    # Agave's ordinary timestamp estimate includes elapsed whole seconds.
    timestamp = slot * SLOT_DURATION_NS // 1_000_000_000
    return struct.pack("<QqQQq", slot, 0, 0, 1, timestamp)


def history_bytes(slot):
    if not 0 <= slot <= SLOTS:
        raise ValueError("outside bounded fixture")
    # Nonempty bitvec: fixed-width presence tag, word count, little-endian
    # words, bit length and next slot. All slots from zero are present.
    bitmap = ((1 << (slot + 1)) - 1).to_bytes(HISTORY_BITS // 8, "little")
    return struct.pack("<BQ", 1, HISTORY_BITS // 64) + bitmap + struct.pack("<QQ", HISTORY_BITS, slot + 1)


def compare(rows):
    if len(rows) != SLOTS + 1:
        raise AssertionError("reference snapshot count")
    matched = {"clock": 0, "slot_history": 0}
    for slot, row in enumerate(rows):
        if row["slot"] != slot:
            raise AssertionError("slot ordering")
        accounts = {str(Pubkey.from_bytes(bytes(a["key"]))): a
                    for a in row["reference_inputs"]["snapshot_accounts"]}
        for name, key, expected in (("clock", CLOCK, clock_bytes(slot)),
                                    ("slot_history", HISTORY, history_bytes(slot))):
            if base64.b64decode(accounts[key]["data"], validate=True) != expected:
                raise AssertionError(f"{name}: candidate bytes differ at slot {slot}")
            matched[name] += 1
    return {"schema": "crust/cv15/bounded-sysvar-bytes/v1",
            "clock_byte_matches": matched["clock"],
            "slot_history_byte_matches": matched["slot_history"],
            "reference": "Agave 4.5.2", "full_runtime_execution": False,
            "independent_full_bank_hash_parity": False, "voting": False}


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--agave", required=True)
    print(json.dumps(compare(m4.agave(p.parse_args().agave, request())[:-1]),
                     sort_keys=True, indent=2))
