"""Portable metadata for one recorded Crust program proof. Not a proof verifier."""
import argparse
import hashlib
import json
from pathlib import Path


def digest(data):
    return hashlib.sha256(data).hexdigest()


def make_passport(source, elf, receipt_bytes):
    receipt = json.loads(receipt_bytes)
    if not isinstance(receipt, dict) or receipt.get('schema') != 'crust/program-proof/v1':
        raise ValueError('expected a Crust program-proof/v1 receipt')
    if receipt.get('source_sha256') != digest(source) or receipt.get('elf_sha256') != digest(elf) or receipt.get('elf_bytes') != len(elf):
        raise ValueError('source or ELF does not match recorded identity')
    rules = receipt.get('rules')
    byte_check = receipt.get('bytes')
    if not isinstance(rules, list) or not isinstance(byte_check, dict):
        raise ValueError('missing recorded results')
    def recorded(x):
        if not isinstance(x, dict) or not isinstance(x.get('status'), str):
            raise ValueError('missing recorded rule status')
        return x['status']
    return {'schema':'crust/proof-passport/draft-1',
            'source_sha256':digest(source),'elf_sha256':digest(elf),'elf_bytes':len(elf),
            'receipt_sha256':digest(receipt_bytes),'recorded_toolchain':receipt.get('toolchain'),
            'recorded_scope':receipt.get('limits'),'recorded_network':receipt.get('network'),
            'recorded_byte_status':recorded(byte_check),
            'recorded_rule_statuses':[recorded(rule) for rule in rules],
            'independent_replay':'not_run','proof_verified_by_passport':False,
            'scope':'Byte identity and recorded receipt metadata only; no proof, authenticity, or deployment claim.'}


def attach_pq_commitment(passport, observation):
    """Record caller-supplied public metadata only; never query a chain or authorize."""
    if not isinstance(passport, dict) or passport.get("schema") != "crust/proof-passport/draft-1":
        raise ValueError("expected a draft-1 passport")
    fields = {"network", "program_id", "wallet", "commitment_root_hex", "reference_commit"}
    if not isinstance(observation, dict) or set(observation) != fields:
        raise ValueError("expected only the public commitment metadata fields")
    if observation["network"] not in ("local", "devnet", "mainnet-beta"):
        raise ValueError("unsupported network")
    import re
    for name in ("program_id", "wallet"):
        value = observation[name]
        if not isinstance(value, str) or not re.fullmatch(r"[1-9A-HJ-NP-Za-km-z]{32,44}", value):
            raise ValueError("expected base58-shaped public identifier")
    for name, length in (("commitment_root_hex", 64), ("reference_commit", 40)):
        value = observation[name]
        if not isinstance(value, str) or not re.fullmatch(r"[0-9a-f]{" + str(length) + "}", value):
            raise ValueError("expected lowercase hexadecimal metadata")
    return {**passport, "pq_commitment_evidence": {
        "schema": "crust/pq-commitment-metadata/draft-1",
        **observation,
        "observation_status": "caller_supplied_unverified",
        "registry_conformance_verified": False,
        "key_possession_verified": False,
        "passport_authenticated": False,
        "vote_authorization": False,
        "scope": "Public metadata only; no registry lookup, proof verification or consensus claim."
    }}


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('source',type=Path); p.add_argument('elf',type=Path); p.add_argument('receipt',type=Path)
    p.add_argument('--pq-commitment-metadata',type=Path,help='Optional caller-supplied public metadata JSON; not verified')
    args=p.parse_args()
    try:
        result=make_passport(args.source.read_bytes(),args.elf.read_bytes(),args.receipt.read_bytes())
        if args.pq_commitment_metadata is not None:
            result=attach_pq_commitment(result,json.loads(args.pq_commitment_metadata.read_bytes()))
    except (OSError,ValueError,TypeError) as exc:
        p.exit(2,str(exc)+'\n')
    print(json.dumps(result,sort_keys=True,indent=2))


if __name__=='__main__': main()
