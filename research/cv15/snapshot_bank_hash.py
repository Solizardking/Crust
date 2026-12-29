"""Offline account lattice recomputation from a synthetic reference snapshot.

All accounts are supplied by an isolated pinned Agave bank; this is not
independent account execution or validator consensus.
"""
import argparse
import base64
import hashlib
import json
import struct
from blake3 import blake3
from research.cv14.m4 import replay as m4
from research.cv15.agave_runtime_observation import request

def lattice(accounts):
    words = [0]*1024
    seen = set()
    for row in accounts:
        key = bytes(row["key"])
        if key in seen or len(key) != 32:
            raise ValueError("duplicate or invalid account identifier")
        seen.add(key)
        if not row["lamports"]:
            continue
        raw = (struct.pack("<Q", row["lamports"]) +
               base64.b64decode(row["data"], validate=True) +
               bytes([int(row["executable"])]) + bytes(row["owner"]) + key)
        parts = struct.unpack("<1024H", blake3(raw).digest(length=2048))
        words = [(a+b)&65535 for a,b in zip(words, parts, strict=True)]
    return words

def compare(rows):
    matches = accounts = 0
    for row in rows:
        fields = row["reference_inputs"]
        snapshot = fields["snapshot_accounts"]
        words = lattice(snapshot)
        if words != fields["accounts_lt_hash_words"]:
            raise AssertionError("snapshot account commitment differs")
        outer = hashlib.sha256(bytes(fields["parent_hash"]) +
            struct.pack("<Q", fields["signature_count"]) + bytes(fields["last_blockhash"])).digest()
        if hashlib.sha256(outer + struct.pack("<1024H", *words)).digest() != bytes(fields["bank_hash"]):
            raise AssertionError("outer hash differs")
        accounts += len(snapshot)
        matches += 1
    return {"schema":"crust/cv15/snapshot-bank-hash/v1",
            "bank_hash_matches":matches,"account_observations":accounts,
            "reference_supplied_snapshot":True,"independent_runtime_execution":False,
            "full_validator_bank_hash_parity":False,"voting":False}

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--agave",required=True)
    rows=m4.agave(p.parse_args().agave,request())
    print(json.dumps(compare(rows[:-1]),sort_keys=True,indent=2))

if __name__=="__main__":
    main()
