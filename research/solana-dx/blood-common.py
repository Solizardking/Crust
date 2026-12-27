"""Ordinary positive integer arithmetic parity and CU comparison on the shared scalar subset."""
import argparse,hashlib,json,random,sys,subprocess,tempfile
from pathlib import Path
p=argparse.ArgumentParser();p.add_argument('--repo',required=True,type=Path);p.add_argument('--blood-compiler',required=True,type=Path);p.add_argument('--out',required=True,type=Path);a=p.parse_args();repo=a.repo.resolve();sys.path.insert(0,str(repo))
from native.wide_expr_bench import VM
from compiler.sbpf_wide_expr import compile_wide_expr
from solders import __version__
shapes={'add':('a + b',lambda a,b,c:a+b),'mul':('a * b',lambda a,b,c:a*b),'division':('a / b',lambda a,b,c:a//b),'pro_rata':('muldiv(a, b, c)',lambda a,b,c:a*b//c),'fee':('a - muldiv(a, b, 10000)',lambda a,b,c:a-a*b//10000)}
report={};rng=random.Random(20261227);vm=VM();
with tempfile.TemporaryDirectory() as tmp:
    tmp=Path(tmp)
    for name,(expr,fn) in shapes.items():
        source=f'fn f(a: u64, b: u64, c: u64) -> u64 {{ {expr} }}\n';src=tmp/'input.crust';src.write_text(source);out=tmp/'blood.so';subprocess.run([str(a.blood_compiler.resolve()),'compile',str(src),'--target','sbpf','--out',str(out)],check=True);x=compile_wide_expr(source);y=out.read_bytes();pids=[vm.deploy(x),vm.deploy(y)];rows=[]
        for _ in range(200):
            words=[rng.randint(1,1000000),rng.randint(1,9999),rng.randint(1,1000000)];v=fn(*words);g=[vm.run(pid,words) for pid in pids];assert g[0][0]==g[1][0]==v;rows.append({'input':words,'output':v,'crust_cu':g[0][1],'blood_crust_cu':g[1][1]})
        report[name]={'source':source,'crust_bytes':len(x),'blood_crust_bytes':len(y),'crust_sha256':hashlib.sha256(x).hexdigest(),'blood_crust_sha256':hashlib.sha256(y).hexdigest(),'same_bytes':x==y,'count':len(rows),'crust_mean_cu':sum(r['crust_cu'] for r in rows)/len(rows),'blood_crust_mean_cu':sum(r['blood_crust_cu'] for r in rows)/len(rows),'rows':rows}
a.out.write_text(json.dumps({'schema':'crust-blood/shared-scalar-cu/v1','runtime':'LiteSVM solders '+__version__,'seed':20261227,'scope':'positive bounded arithmetic; one-function shared subset; Blood-hosted Crust is not native Blood Solana program framework; no Anchor equivalence or deployment','results':report},indent=2)+'\n');print(json.dumps({k:{x:y for x,y in v.items() if x!='rows'} for k,v in report.items()},indent=2))
