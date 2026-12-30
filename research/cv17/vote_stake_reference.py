"""Compare decoded fields against the pinned Rust reference on the same bytes.
Does not execute votes, calculate activation or authenticate stake. Requires
a real locally built reference binary; no fallback or expected-result input.
"""
import argparse
import hashlib
import json
import subprocess
from pathlib import Path

from research.cv17 import vote_state_inventory as v, stake_inventory as s
from research.cv_state_01 import pilot


def run(binary):
    cases=[]
    ev=pilot.Evidence()
    for phase in ("before","after"):
        snap=ev.snapshot(phase)
        for key,row in sorted(snap.accounts.items()):
            if row.owner not in (v.VOTE,s.STAKE):
                continue
            kind,module=("vote",v) if row.owner==v.VOTE else ("stake",s)
            decoded=module.decode(row)
            for field in ("decoded_bytes","trailing_bytes"):
                del decoded[field]
            cases.append(({"kind":kind,"key":key,"data_hex":row.data.hex()},decoded,phase))
    raw="".join(json.dumps(x)+"\n" for x,_,_ in cases)
    proc=subprocess.run([str(binary.resolve())],input=raw,text=True,capture_output=True,check=True,timeout=30)
    rows=[json.loads(l) for l in proc.stdout.splitlines()]
    if len(rows)!=len(cases):
        raise RuntimeError("reference produced incorrect row count")
    results=[]
    for (request,expected,phase),got in zip(cases,rows):
        if got.get("ok") is not True:
            raise RuntimeError("reference refused fixture: "+str(got))
        state=got["state"]
        diff=sorted(k for k in expected.keys()|state.keys() if expected.get(k)!=state.get(k) or k not in expected or k not in state)
        results.append({"phase":phase,"kind":request["kind"],"account":request["key"],"field_count":len(expected),"differences":diff})
    return {"schema":"crust/cv17-vote-stake-reference/v1",
            "binary_sha256":hashlib.sha256(binary.read_bytes()).hexdigest(),"cases":results,
            "matched":sum(not x["differences"] for x in results),"total":len(results),
            "effective_stake_computed":False,"stake_set_authenticated":False,"voting":False}


if __name__=="__main__":
    p=argparse.ArgumentParser();p.add_argument("--reference",type=Path,required=True)
    args=p.parse_args(); result=run(args.reference)
    print(json.dumps(result,indent=1))
    raise SystemExit(result["matched"]!=result["total"])
