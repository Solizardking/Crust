import argparse,hashlib,json,random,sys
from pathlib import Path
p=argparse.ArgumentParser();p.add_argument('--repo',type=Path,required=True);p.add_argument('--elf',type=Path,required=True);args=p.parse_args();sys.path.insert(0,str(args.repo.resolve()))
from native.wide_expr_bench import VM
from compiler.interp import load_module,call,CrustTrap
source=Path(__file__).with_name('reward.crust').read_text();model=load_module(source);elf=args.elf.read_bytes();vm=VM();pid=vm.deploy(elf);rng=random.Random(812);cus=[]
for _ in range(1000):
 total=rng.randint(1,10**9);balance=rng.randint(0,total);budget=rng.randint(0,10**9);want=balance*budget//total;got,cu=vm.run(pid,[balance,total,budget]);assert got==call(model,'reward_share',balance,total,budget)==want;cus.append(cu)
# In-domain boundary cases: on the domain edge, must still compute exactly.
edges=[(0,1,0),(0,1,10**9),(1,1,1),(10**9,10**9,10**9),(0,10**9,12345)]
for balance,total,budget in edges:
 want=balance*budget//total;got,cu=vm.run(pid,[balance,total,budget]);assert got==call(model,'reward_share',balance,total,budget)==want,(balance,total,budget)
# Out-of-domain cases, one boundary violated at a time; both legs must refuse.
# total == 0 with balance == 0 violates only total > 0; balance > total with
# total > 0 violates only balance <= total.
negatives=[(0,0,5),(0,0,0),(101,100,5),(10**9+1,10**9,10**9),(2**64-1,2**64-2,1)]
neg_cus=[]
for balance,total,budget in negatives:
 try:
  call(model,'reward_share',balance,total,budget);raise SystemExit(f'interpreter accepted out-of-domain {(balance,total,budget)}')
 except CrustTrap:
  pass
 got,cu=vm.run(pid,[balance,total,budget]);assert got is None,f'VM accepted out-of-domain {(balance,total,budget)}';neg_cus.append(cu)
print(json.dumps({'cases':1000,'mismatches':0,'edge_cases':len(edges),'negative_cases':len(negatives),'negative_rejected':len(negatives),'negative_cu_min':min(neg_cus),'negative_cu_max':max(neg_cus),'elf_bytes':len(elf),'elf_sha256':hashlib.sha256(elf).hexdigest(),'cu_min':min(cus),'cu_max':max(cus),'cu_mean':sum(cus)/len(cus)},indent=2))
