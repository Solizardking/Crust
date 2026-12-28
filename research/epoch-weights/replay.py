"""Original fictional local weight summary, no RPC or live accounts."""
from pathlib import Path
import json, hashlib, sys
from crust_sdk import LocalVm, prove

p = Path(__file__).resolve().parent
b = prove(p / "epoch_weights.crust")
v = LocalVm(b)
a = v.app
payer = v.wallet("epoch-review-payer")
acct = v.address("epoch-weights")
results = []

def step(name, expected, *ixs):
    r = v.send(*ixs)
    assert r.ok, (name, r.error)
    s = v.read("WeightSummary", acct)
    assert (s["limit"], s["counted"], s["entries"]) == expected
    results.append({"step": name, "cu": r.units, "state": s})

step("initialize", (100, 0, 0), a.create("WeightSummary", acct, payer),
     a.instruction("open", {"summary": acct}, {"limit": 100}))
for i, (w, total) in enumerate([(40, 40), (30, 70), (20, 90), (10, 100)], 1):
    step("record " + str(w), (100, total, i),
         a.instruction("record", {"summary": acct}, {"weight": w}))
print(json.dumps({"scope": "fictional local weights, not stake accounts or consensus",
                  "source_sha256": hashlib.sha256((p / "epoch_weights.crust").read_bytes()).hexdigest(),
                  "elf_sha256": b.sha256, "elf_bytes": len(b.elf),
                  "rules": len(b.receipt["rules"]), "local_cases": results}, indent=2))
