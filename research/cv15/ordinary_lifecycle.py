"""Ordinary account creation and transfer conformance using pinned local Agave.

The reference runs an isolated test bank. Candidate signatures are verified
through the authenticated research interface. No network, voting or real assets.
"""
import argparse
import base64
import json
from solders.keypair import Keypair
from solders.hash import Hash
from solders.message import Message
from solders.transaction import Transaction as Signed
from research.cv14.m1.bank import Account, Transaction, SYSTEM_PROGRAM
from research.cv14.m1.replay import SOL, create, transfer
from research.cv14.m4 import ledger, replay as m4
from research.cv14.m4.bank import Chain, message
from research.cv15.authenticated_bank import AuthenticatedBank

def run(program):
    payer = Keypair()
    targets = [Keypair() for _ in range(12)]
    p = str(payer.pubkey())
    addresses = [str(k.pubkey()) for k in targets]
    genesis = {p: Account(20*SOL), ledger.LEADER: Account(ledger.LEADER_LAMPORTS)}
    candidate = AuthenticatedBank(genesis,m4.CONFIG,{},ledger.LEADER,ledger.blockhash(0))
    wire = Chain(genesis,m4.CONFIG,{},ledger.LEADER,ledger.blockhash(0))
    blocks = [[] for _ in range(13)]
    serialized, expected = [], []
    for i,key in enumerate(targets,1):
        h=ledger.blockhash(i-1)
        dest=addresses[i-1]
        tx=Transaction(p,(create(p,dest,SOL,0,owner=SYSTEM_PROGRAM),))
        tx2=Transaction(p,(transfer(p,dest,1_000_000+i),))
        raws=[]
        for j,(t,keys) in enumerate(((tx,[payer,key]),(tx2,[payer]))):
            signed=Signed(keys,Message.from_bytes(message(wire.bank,t,h)),Hash.from_bytes(h))
            if candidate.submit(t,h,signed).status!="processed":
                raise AssertionError("ordinary account lifecycle failed")
            blocks[i].append((f"ordinary {i}/{j}",t,h))
            raws.append(base64.b64encode(bytes(signed)).decode())
        candidate.end_block(ledger.blockhash(i))
        expected.append({k:candidate.account(k) for k in [p,ledger.LEADER,*addresses[:i]]})
        serialized.append(raws)
    req=m4.request(genesis,{},blocks,wire)
    req["watch"]=[p,ledger.LEADER,*addresses]
    for i,(block,raws) in enumerate(zip(req["blocks"],serialized,strict=True),1):
        block["transactions"]=raws
        block["touched"]=[p,ledger.LEADER,*addresses[:i]]
    rows=m4.agave(program,req)
    if len(rows)!=14:
        raise AssertionError("reference row count")
    matched=0
    for i,(row,own) in enumerate(zip(rows[1:-1],expected,strict=True),1):
        if row["slot"]!=i or len(row["results"])!=2 or any(x[0] is not None for x in row["results"]):
            raise AssertionError("reference ordinary account lifecycle failed")
        if {k:m4.account(a) for k,a in row["accounts"].items()}!=own:
            raise AssertionError("account mismatch")
        matched+=len(own)
    return {"schema":"crust/cv15/ordinary-account-lifecycle/v1",
            "synthetic_blocks":12,"created_accounts":12,"ordinary_signed_transactions":24,
            "named_account_comparisons":matched,"full_runtime_execution":False,"voting":False}

if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--agave",required=True)
    print(json.dumps(run(parser.parse_args().agave),sort_keys=True,indent=2))
