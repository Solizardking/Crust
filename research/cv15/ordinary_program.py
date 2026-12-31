"""Ordinary signed local compiled inventory program replay; no real funds or votes."""
import argparse
import base64
import json
from solders.keypair import Keypair
from solders.hash import Hash
from solders.message import Message
from solders.transaction import Transaction as Signed
from research.cv14.m1.bank import Account, Transaction
from research.cv14.m1.replay import SOL, name
from research.cv14.m3.cases import stock, bin_account
from research.cv14.m4 import ledger, replay as m4
from research.cv14.m4.bank import Chain, message
from research.cv15.authenticated_bank import AuthenticatedBank

def run(program):
    app,elf=stock()
    payer=Keypair()
    p=str(payer.pubkey())
    x,y=name("cv15 fictional inventory x"),name("cv15 fictional inventory y")
    genesis={p:Account(20*SOL), x:bin_account(app,1000), y:bin_account(app,1000),
             ledger.LEADER:Account(ledger.LEADER_LAMPORTS)}
    programs={app.program_id:elf}
    candidate=AuthenticatedBank(genesis,m4.CONFIG,programs,ledger.LEADER,ledger.blockhash(0))
    wire=Chain(genesis,m4.CONFIG,programs,ledger.LEADER,ledger.blockhash(0))
    blocks=[[] for _ in range(21)]
    watch=list(genesis)
    expected,serialized=[],[]
    for n in range(1,21):
        h=ledger.blockhash(n-1)
        raws=[]
        for i in range(5):
            src,dst=(x,y) if (n+i)%2 else (y,x)
            ins=app.instruction("relocate",{"src":src,"dst":dst},{"count":i+1})
            tx=Transaction(p,(ins,))
            signed=Signed([payer],Message.from_bytes(message(wire.bank,tx,h)),Hash.from_bytes(h))
            if candidate.submit(tx,h,signed).status!="processed":
                raise AssertionError("ordinary program call failed")
            blocks[n].append((f"inventory {n}/{i}",tx,h))
            raws.append(base64.b64encode(bytes(signed)).decode())
        candidate.end_block(ledger.blockhash(n))
        expected.append({k:candidate.account(k) for k in watch})
        serialized.append(raws)
    req=m4.request(genesis,programs,blocks,wire)
    req["watch"]=watch
    for b,raws in zip(req["blocks"],serialized,strict=True):
        b["transactions"]=raws
        b["touched"]=watch
    rows=m4.agave(program,req)
    if len(rows)!=22:
        raise AssertionError("reference count mismatch")
    matched=0
    for n,(row,own) in enumerate(zip(rows[1:-1],expected,strict=True),1):
        if row["slot"]!=n or len(row["results"])!=5 or any(x[0] is not None for x in row["results"]):
            raise AssertionError("reference ordinary program call failed")
        if {k:m4.account(a) for k,a in row["accounts"].items()}!=own:
            raise AssertionError("named account state differs")
        matched+=len(own)
    return {"schema":"crust/cv15/ordinary-compiled-program/v1",
            "signed_program_calls":100,"synthetic_blocks":20,
            "named_account_comparisons":matched,
            "full_runtime_execution":False,"voting":False}

if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--agave",required=True)
    print(json.dumps(run(p.parse_args().agave),sort_keys=True,indent=2))
