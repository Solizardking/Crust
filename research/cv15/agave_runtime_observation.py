"""Ordinary, offline Agave runtime-state observation against explicit local configuration.

Uses the already built CV-14 reference executable on empty synthetic blocks.
No real network, accounts, signing, consensus, or bank-hash claim.
"""
import argparse
import base64
import json
import struct
from solders import sysvar
from research.cv14.m1.bank import Account
from research.cv14.m1.replay import SOL
from research.cv14.m4 import ledger, replay as m4
from research.cv14.m4.bank import Chain
from research.cv15.runtime_config import RuntimeConfig

SLOTS = 16

def request():
    genesis = {ledger.LEADER: Account(ledger.LEADER_LAMPORTS)}
    chain = Chain(genesis, m4.CONFIG, {}, ledger.LEADER, ledger.blockhash(0))
    blocks = [[] for _ in range(SLOTS + 1)]
    req = m4.request(genesis, {}, blocks, chain)
    keys = [str(sysvar.CLOCK), str(sysvar.RENT), str(sysvar.EPOCH_SCHEDULE)]
    req["watch"] = keys
    for block in req["blocks"]:
        block["touched"] = keys
    return req

def check(rows):
    cfg = RuntimeConfig(432000, 6960)
    compared = 0
    for slot, row in enumerate(rows):
        if row["slot"] != slot:
            raise AssertionError("reference slot mismatch")
        c = row["accounts"][str(sysvar.CLOCK)]
        r = row["accounts"][str(sysvar.RENT)]
        e = row["accounts"][str(sysvar.EPOCH_SCHEDULE)]
        clock = struct.unpack("<QqQQq", base64.b64decode(c[1]))
        rent = struct.unpack("<QdB", base64.b64decode(r[1]))
        schedule = struct.unpack("<QQ?QQ", base64.b64decode(e[1]))
        epoch, _ = cfg.epoch_position(slot)
        if clock[0] != slot or clock[2] != epoch:
            raise AssertionError("clock slot or epoch differs")
        if rent[0] != cfg.lamports_per_byte or rent[1] != 1.0:
            raise AssertionError("rent configuration differs")
        if schedule != (cfg.slots_per_epoch, cfg.slots_per_epoch, False, 0, 0):
            raise AssertionError("epoch schedule differs")
        compared += 9
    if len(rows) != SLOTS + 1:
        raise AssertionError("reference row count differs")
    return {"schema":"crust/cv15/agave-runtime-observation/v1",
            "synthetic_empty_blocks":SLOTS,"state_field_comparisons":compared,
            "reference":"Agave 4.5.2","bank_hash_parity":False,"voting":False}

def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--agave", required=True)
    args = parser.parse_args()
    rows = m4.agave(args.agave, request())
    print(json.dumps(check(rows[:-1]), sort_keys=True, indent=2))

if __name__ == "__main__":
    main()
