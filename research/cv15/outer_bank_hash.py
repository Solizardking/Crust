"""Compare outer bank-hash composition on reference-supplied synthetic inputs.

The account lattice state is supplied by the pinned Agave reference, not
independently derived. No full-state parity or consensus claim.
"""
import argparse
import hashlib
import json
import struct
from research.cv14.m4 import replay as m4
from research.cv15.agave_runtime_observation import request

def compare(rows):
    matches = 0
    for row in rows:
        fields = row["reference_inputs"]
        parent = bytes(fields["parent_hash"])
        last = bytes(fields["last_blockhash"])
        signatures = struct.pack("<Q", fields["signature_count"])
        words = struct.pack("<1024H", *fields["accounts_lt_hash_words"])
        # This private synthetic configuration has no hard-fork schedule.
        digest = hashlib.sha256(hashlib.sha256(parent+signatures+last).digest()+words).digest()
        if digest != bytes(fields["bank_hash"]):
            raise AssertionError("reference outer hash differs")
        matches += 1
    return {"schema":"crust/cv15/outer-bank-hash-comparison/v1",
            "reference":"Agave 4.5.2", "outer_hash_matches":matches,
            "reference_supplied_account_lattice":True,
            "independent_full_bank_hash_parity":False,"voting":False}

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--agave",required=True)
    rows=m4.agave(p.parse_args().agave,request())
    print(json.dumps(compare(rows[:-1]), sort_keys=True, indent=2))
if __name__=="__main__":
    main()
