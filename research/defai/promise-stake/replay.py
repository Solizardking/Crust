import argparse,hashlib,json,random,sys
from pathlib import Path
p=argparse.ArgumentParser();p.add_argument('--repo',type=Path,required=True);p.add_argument('--elf',type=Path,required=True);args=p.parse_args();sys.path.insert(0,str(args.repo.resolve()))
from native.wide_expr_bench import VM
from compiler.interp import load_module,call
source=Path(__file__).with_name('reward.crust').read_text();model=load_module(source);elf=args.elf.read_bytes();vm=VM();pid=vm.deploy(elf);rng=random.Random(812);cus=[]
for _ in range(1000):
 total=rng.randint(1,10**9);balance=rng.randint(0,total);budget=rng.randint(0,10**9);want=balance*budget//total;got,cu=vm.run(pid,[balance,total,budget]);assert got==call(model,'reward_share',balance,total,budget)==want;cus.append(cu)
print(json.dumps({'cases':1000,'mismatches':0,'elf_bytes':len(elf),'elf_sha256':hashlib.sha256(elf).hexdigest(),'cu_min':min(cus),'cu_max':max(cus),'cu_mean':sum(cus)/len(cus)},indent=2))
