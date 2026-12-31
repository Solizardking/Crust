"""Local scalar native fee replay. Requires pinned Crust, solders and z3."""
import hashlib, json, random, statistics, sys
from pathlib import Path
from fractions import Fraction
from compiler.sbpf_wide_expr import compile_wide_expr
from native.wide_expr_bench import VM
from verify.wide_expr import prove, Unproved

HERE=Path(__file__).resolve().parent
source=(HERE/"fee30.crust").read_text()
cuts=[]
image=compile_wide_expr(source,cuts=cuts)
assert image == compile_wide_expr(source)
proof=prove(source,image,cuts=cuts)
assert proof["result"]["status"] == "proved"
# Solver elapsed time is not deterministic; omit from the reproducible receipt.
proof["result"].pop("seconds",None)
# A modified source cannot certify the original exact ELF.
try:
    altered = prove(source.replace("30, 10000","31, 10000"),image,cuts=cuts)
except Unproved as exc:
    assert "source differs" in str(exc)
else:
    raise AssertionError("changed source certified")
vm=VM()
pid=vm.deploy(image)
U=(1<<64)-1
rng=random.Random(20261231)
edges=[0,1,333,334,9999,10000,U,U-1,U//30,U//30+1]
values=edges+[rng.getrandbits(64) for _ in range(1000)]+[rng.randrange(10**9) for _ in range(1000)]
cus=[]
for a in values:
    got, cu=vm.run(pid,[a])
    assert got==int(Fraction(a*30,10000)), (a,got)
    cus.append(cu)
receipt={"schema":"crust/amm-hook-fee-m1/v1","source_sha256":hashlib.sha256(source.encode()).hexdigest(),
  "elf_sha256":hashlib.sha256(image).hexdigest(),"elf_bytes":len(image),
  "cases":len(values),"matched":len(values),"mismatches":0,"cu_min":min(cus),
  "cu_median":statistics.median(cus),"cu_max":max(cus),"proof":proof,
  "changed_source_refused":True,
  "reference_checkout":"69e50b904809702a056ae5f2b307ee19c3cb7bc8",
  "runtime_authorization":False,"token_cpi":False,"real_funds":False,"public_network":False}
print(json.dumps(receipt,indent=2,sort_keys=True))
