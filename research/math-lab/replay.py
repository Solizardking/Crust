"""Deterministic paired local LiteSVM experiment. Run from repo root."""
import hashlib
import json
import random
import statistics
import platform
import importlib.metadata
from pathlib import Path
from compiler.sbpf_wide_expr import compile_wide_expr
from native.wide_expr_bench import VM

ROOT = Path(__file__).resolve().parent
U = (1 << 64) - 1
D = 10000
SEED = 20261231
BASE = "c6cca119e4ade44472b2cafcabd8febe999e191e"

def cases():
    r = random.Random(SEED)
    edges = [0,1,9999,10000,10001,(1<<32)-1,1<<32,1<<63,U-1,U]
    for a in edges:
        for b in edges:
            yield "boundary", a,b
    for _ in range(3000):yield "everyday",r.randrange(10**6,10**10),r.randrange(D+1)
    for _ in range(3000):yield "wide_bps",r.randrange(1<<60,U+1),r.randrange(D+1)
    for _ in range(3000):yield "arbitrary_u64",r.randrange(U+1),r.randrange(U+1)
    for _ in range(3000):yield "arbitrary_accepted",r.randrange(1<<32),r.randrange(1<<32)
def sha(b):return hashlib.sha256(b).hexdigest()
def main():
    vm=VM()
    source={k:(ROOT/f"fee_{k}.crust").read_bytes() for k in ("baseline","split")}
    images={k:compile_wide_expr(v.decode()) for k,v in source.items()}
    pids={k:vm.deploy(v) for k,v in images.items()}
    groups={}; corpus=hashlib.sha256(); result=hashlib.sha256();total=0
    for group,a,b in cases():
        q=a*b//D;want=q if q<=U else None
        values={k:vm.run(pid,[a,b]) for k,pid in pids.items()}
        if any(v[0]!=want for v in values.values()):raise AssertionError((group,a,b,want,values))
        corpus.update(f"{group},{a},{b}\n".encode())
        old,new=values["baseline"][1],values["split"][1]
        result.update(f"{group},{a},{b},{want},{old},{new}\n".encode())
        row=groups.setdefault(group+("/accepted" if want is not None else "/refused"),[[],[]])
        row[0].append(old);row[1].append(new);total+=1
    stats={}
    for name,(a,b) in groups.items():
        stats[name]={"cases":len(a),"baseline_mean_cu":round(statistics.mean(a),4),"split_mean_cu":round(statistics.mean(b),4),"baseline_max_cu":max(a),"split_max_cu":max(b),"split_wins":sum(y<x for x,y in zip(a,b)),"ties":sum(y==x for x,y in zip(a,b)),"split_losses":sum(y>x for x,y in zip(a,b))}
    out={"schema":"crust/math-lab/fee-split-replay/v1","base_commit":BASE,"seed":SEED,"cases":total,"mismatches":0,
         "corpus_sha256":corpus.hexdigest(),"result_sha256":result.hexdigest(),"python":platform.python_version(),"architecture":platform.machine(),"solders":__import__("solders").__version__,
         "artifacts":{k:{"source_sha256":sha(source[k]),"elf_sha256":sha(v),"elf_bytes":len(v)} for k,v in images.items()},"groups":stats,
         "scope":{"local_litesvm":True,"full_market":False,"lean_kernel_replayed":False,"exact_elf_refinement_proved":False,"independently_reproduced":False,"openai_algorithm_implemented":False,"deployed":False}}
    print(json.dumps(out,indent=2,sort_keys=True))
if __name__=="__main__":main()
