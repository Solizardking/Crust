"""Pinned ordinary local faucet receipt arithmetic, not a transaction engine."""
import hashlib
import json
from pathlib import Path
from compiler import interp
from compiler.codegen_py import generate_python
from compiler.parser import parse_source
from compiler.typecheck import check_module

HERE = Path(__file__).resolve().parent
PIN = {'block.json':'7abc971d1d489e9929683d8ab659f72637139b111122a2665a63bd21ed9bb728',
       'transaction.json':'b37229ffbcf2167c6a3cb4a7a5d9d615ddbe4228644143e75d2f4b648c3de95e'}
ALPHABET='123456789ABCDEFGHJKLMNPQRSTUVWXYZabcdefghijkmnopqrstuvwxyz'


def b58(value):
    n=0
    for ch in value: n=n*58+ALPHABET.index(ch)
    return bytes(len(value)-len(value.lstrip('1')))+n.to_bytes((n.bit_length()+7)//8,'big')


def report():
    raw_projection=(HERE/'projection.json').read_bytes()
    row=json.loads(raw_projection)
    assert row['slot']==754 and row['parent_slot']==753 and row['version']=='legacy'
    assert row['source_capture_sha256']==PIN
    assert row['instruction_accounts']==[0,1] and row['program_id']=='11111111111111111111111111111111'
    raw=b58(row['instruction_data']); assert len(raw)==12 and int.from_bytes(raw[:4],'little')==2
    amount=int.from_bytes(raw[4:],'little'); assert amount==1000000000
    pre,post,fee=row['pre_balances'],row['post_balances'],row['fee']
    assert fee==5000 and len(pre)==len(post)==3
    source=(HERE/'balance.crust').read_text(); module=interp.load_module(source)
    observed=[interp.call(module,'debit_with_fee',pre[0],amount,fee),interp.call(module,'credit',pre[1],amount),pre[2]]
    parsed=parse_source(source); ns={};exec(generate_python(parsed,check_module(parsed)),ns)
    generated=[ns['debit_with_fee'](pre[0],amount,fee),ns['credit'](pre[1],amount),pre[2]]
    assert observed==generated==post and sum(pre)-sum(post)==fee
    return {'schema':'crust/cv13-m2-local-ordinary-projection/v0','slot':row['slot'],'observed_transactions':1,'matched_balance_fields':3,
            'interpreted_and_generated_python_match':True,'amount_lamports':amount,'fee_lamports':fee,'reported_agave_cu':row['reported_agave_cu'],
            'captures_sha256':PIN,'projection_sha256':hashlib.sha256(raw_projection).hexdigest(),'source_sha256':hashlib.sha256(source.encode()).hexdigest(),
            'scope':'Pinned local test faucet transfer, observed instruction and three balance fields; arithmetic model only, no signature verification, transaction execution, bank state or validator claim.'}

if __name__=='__main__': print(json.dumps(report(),indent=2,sort_keys=True))
