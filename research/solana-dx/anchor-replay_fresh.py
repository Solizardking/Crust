"""Replay only the frozen ordinary synthetic AMM corpus against the pinned Crust and Anchor artifacts."""
import argparse,hashlib,json,struct,sys
from pathlib import Path
p=argparse.ArgumentParser();p.add_argument('--repo',type=Path,required=True);p.add_argument('--out',type=Path,required=True);p.add_argument('--fresh-anchor',type=Path,required=True);p.add_argument('--fresh-anchor-sha256',required=True);a=p.parse_args();arena=a.repo.resolve()/'benchmarks/amm-arena';sys.path.insert(0,str(arena));import oracle,replay
from solders import __version__
from solders.pubkey import Pubkey
from solders.litesvm import LiteSVM
from solders.keypair import Keypair
from solders.account import Account
from solders.instruction import AccountMeta,Instruction
from solders.transaction import Transaction
from solders.transaction_metadata import TransactionMetadata
D=[bytes([220,59,207,236,108,250,47,100]),bytes([47,207,220,222,220,208,46,240]),bytes([60,252,223,154,199,27,25,19])];POOL=bytes([241,154,109,4,17,177,109,188]);
expected_hashes={'crust_optimized_amm.so':'519adb22ae86b62f2479e4402e86918ecb4a19bdeba06787de82cdd7aeeeb381','anchor_amm.so':'c72cf067bab5f470cfe6303a51b37d0cef8486581181b6000b4edad5bf7f93ef'}
corpus=oracle.corpus();results={}
for lane,file in [('crust','crust_optimized_amm.so'),('anchor','anchor_amm.so')]:
    is_anchor=lane=='anchor';image=(a.fresh_anchor if is_anchor else arena/'artifacts'/file).read_bytes();digest=hashlib.sha256(image).hexdigest();assert digest==(a.fresh_anchor_sha256 if is_anchor else expected_hashes[file]);h=replay.Harness(image)
    if is_anchor:
        h.pid=Pubkey.from_string('FCuEXpfr8X3b4RukatCvYejbzgVGbKxFzwvV3rkRfAXy');h.vm.add_program(h.pid,image)
    h.set_pool(bytes(24));rows=[]
    for want in corpus:
        data=D[want['tag']]+struct.pack('<2Q',want['a'],want['b']) if is_anchor else None
        got=h.call(want['tag'],want['a'],want['b'],data_override=data)
        raw=bytes(h.vm.get_account(h.pool).data);st=struct.unpack('<3Q',raw) if not is_anchor else (1 if raw[:8]==POOL else 0 if raw[:8]==bytes(8) else -1,*struct.unpack('<2Q',raw[8:24]));
        passed=got['ok']==(want['code']==0) and st==want['state'] and got['numbers']==want['numbers']
        if not is_anchor:passed=passed and got['code']==(None if want['code']==0 else want['code'])
        rows.append({'name':want['name'],'ok':got['ok'],'code':got['code'],'state':st,'numbers':got['numbers'],'cu':got['cu'],'log_cu':got['log_cu'],'matches_oracle':passed})
    s=[x for x in rows if x['name'].startswith('swap ') and x['ok']];results[lane]={'artifact':a.fresh_anchor.name if is_anchor else file,'sha256':digest,'elf_bytes':len(image),'match_count':sum(x['matches_oracle'] for x in rows),'corpus_count':len(rows),'success_swaps':replay.stats([x['cu'] for x in s]),'non_log_swaps':replay.stats([x['cu']-x['log_cu'] for x in s]),'rows':rows}
report={'schema':'crust-anchor/fresh-anchor-rematch/v1','runtime':'LiteSVM bundled solders '+__version__,'scope':'frozen 105 ordinary synthetic calls; pinned Crust ELF versus explicitly hashed fresh owner-provided Anchor ELF; source provenance verified separately; ABI discriminators and error codes differ','corpus_expect_sha256':hashlib.sha256((arena/'corpus-expect.txt').read_bytes()).hexdigest(),'results':results}
assert not a.out.exists(), 'refusing to overwrite an existing receipt';a.out.write_text(json.dumps(report,indent=2)+'\n');print(json.dumps({k:{x:y for x,y in v.items() if x!='rows'} for k,v in results.items()},indent=2));assert all(x['match_count']==len(corpus) for x in results.values())
