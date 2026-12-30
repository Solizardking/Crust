"""Compare independent ordinary account execution with a pinned offline Agave bank.
No public network, vote, or actual funds. Agave test harness accepts local
fixture transactions; the candidate verifies disposable signatures.
"""
import argparse
import base64
import json
from solders.keypair import Keypair
from solders.hash import Hash
from solders.message import Message
from solders.transaction import Transaction as Signed
from research.cv14.m1.bank import Account, Transaction
from research.cv14.m1.replay import SOL, transfer
from research.cv14.m4 import ledger, replay as m4
from research.cv14.m4.bank import Chain, message
from research.cv15.authenticated_bank import AuthenticatedBank
from research.cv15.snapshot_bank_hash import compare as verify_snapshot_hash

BLOCKS, PER_BLOCK = 20, 5

def run(program):
    identities = [Keypair() for _ in range(4)]
    addresses = [str(k.pubkey()) for k in identities]
    genesis = {address: Account(10*SOL) for address in addresses}
    genesis[ledger.LEADER] = Account(ledger.LEADER_LAMPORTS)
    candidate = AuthenticatedBank(genesis, m4.CONFIG, {}, ledger.LEADER, ledger.blockhash(0))
    wire_model = Chain(genesis, m4.CONFIG, {}, ledger.LEADER, ledger.blockhash(0))
    blocks = [[] for _ in range(BLOCKS+1)]
    expected = []
    signed_rows = []
    for n in range(1, BLOCKS+1):
        h = ledger.blockhash(n-1)
        signed_block = []
        for i in range(PER_BLOCK):
            a = (n+i)%4
            b = (a+1)%4
            tx = Transaction(addresses[a], (transfer(addresses[a], addresses[b], 1_000_000+n*PER_BLOCK+i),))
            msg = Message.from_bytes(message(wire_model.bank, tx, h))
            signed = Signed([identities[a]], msg, Hash.from_bytes(h))
            if candidate.submit(tx,h,signed).status != "processed":
                raise AssertionError("ordinary local transaction failed")
            blocks[n].append((f"transfer {n}/{i}", tx, h))
            signed_block.append(base64.b64encode(bytes(signed)).decode())
        candidate.end_block(ledger.blockhash(n))
        expected.append({k:candidate.account(k) for k in [*addresses,ledger.LEADER]})
        signed_rows.append(signed_block)
    req = m4.request(genesis, {}, blocks, wire_model)
    req["watch"] = [*addresses,ledger.LEADER]
    for block, raws in zip(req["blocks"], signed_rows, strict=True):
        block["transactions"] = raws
        block["touched"] = req["watch"]
    rows = m4.agave(program, req)
    if len(rows) != BLOCKS+2:
        raise AssertionError("unexpected reference row count")
    matches=0
    for n,(row,own) in enumerate(zip(rows[1:-1], expected, strict=True),1):
        if row["slot"] != n or len(row["results"]) != PER_BLOCK:
            raise AssertionError("reference sequence differs")
        if any(result[0] is not None for result in row["results"]):
            raise AssertionError("reference ordinary transfer failed")
        if {k:m4.account(a) for k,a in row["accounts"].items()} != own:
            raise AssertionError("named account state differs")
        matches += len(own)
    hash_result = verify_snapshot_hash(rows[:-1])
    return {"schema":"crust/cv15/combined-local-runtime-evidence/v1",
            "snapshot_derived_hash_matches":hash_result["bank_hash_matches"],
            "reference_snapshot_account_observations":hash_result["account_observations"],
            "reference_supplied_snapshot":True,
            "synthetic_blocks":BLOCKS,"signed_local_transactions":BLOCKS*PER_BLOCK,
            "named_account_comparisons":matches,
            "full_runtime_execution":False,"independent_full_bank_hash_parity":False,
            "voting":False}

if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--agave", required=True)
    print(json.dumps(run(p.parse_args().agave),sort_keys=True,indent=2))
