#!/usr/bin/env python3
"""Offline IDL conformance for successful records and fixture PDAs; no signing/runtime calls."""
import argparse, hashlib, json, sys, tempfile
from pathlib import Path
from generate import generate

def main(repo):
    sys.path.insert(0,str(repo/'sdk/python'))
    from crust_sdk import App, address, address_bytes
    from solders.pubkey import Pubkey
    from solders import __version__ as solders_version
    report = {}
    for name in ('payments','token_accounting','agent_policy'):
        path = repo/'sdk/vectors'/f'{name}.json'
        vector = json.loads(path.read_text()); idl=vector['idl']; app=App(idl,vector['program_id'])
        specs={i['name']:i for i in idl['instructions']}
        count=0
        for rec in vector['sent']:
            if rec['code'] != 0 or rec['name'] not in specs: continue
            spec = specs[rec['name']]; data=bytes.fromhex(rec['data']); at=8; args={}
            for arg in spec['args']:
                size={'pubkey':32,'u64':8}[arg['type']]; chunk=data[at:at+size]; assert len(chunk)==size; at += size
                args[arg['name']]=address(chunk) if arg['type']=='pubkey' else int.from_bytes(chunk,'little')
            assert at==len(data)
            accounts={a['name']:b['address'] for a,b in zip(spec['accounts'],rec['accounts'],strict=True)}
            ix=app.instruction(rec['name'],accounts,args)
            assert ix.data==data and ix.program_id==rec['program_id']
            assert [vars(m) for m in ix.accounts]==rec['accounts']; count+=1
        acc=vector['account']; holder=acc['holder']; expected=acc['authority']; program=Pubkey.from_string(vector['program_id'])
        oracle,bump=Pubkey.find_program_address([bytes(Pubkey.from_string(holder))],program)
        assert str(oracle)==expected==app.authority(holder)
        assert app.space(acc['type'])==acc['space']
        decoded=app.decode(acc['type'],bytes.fromhex(acc['data']))
        assert {k:str(v) for k,v in decoded.items()}==acc['fields']
        # Generator accepts all supported IDLs, refuses unsupported spec/types by construction.
        generate(idl)
        report[name]={'fixture_sha256':hashlib.sha256(path.read_bytes()).hexdigest(),'successful_instruction_matches':count,'account_decode_matches':1,'pda_matches':1,'bump':bump}
    escrow=json.loads((repo/'sdk/vectors/payments.json').read_text())['idl']
    assert generate(escrow)==Path(__file__).with_name('generated.blood').read_text()
    # Exact positive sample used by Blood VM tests, compared independently with Crust SDK.
    a=App(escrow, '11111111111111111111111111111111'); seller=address(bytes(range(32))); accounts={'deal':address(bytes([1])*32),'buyer':address(bytes([2])*32)}
    expected=bytes.fromhex('e4dc9b47c7bd3c2d')+bytes(range(32))+bytes([42])+bytes(7)
    assert a.instruction('open',accounts,{'seller':seller,'amount':42}).data==expected
    return {'schema':'crust/idl-blood-m0/v1','solders':solders_version,'scope':'offline fixtures; successful instruction metadata and bytes, account decode, PDA only; no Blood Solana upstream execution','vectors':report,'blood_generated_escrow_matches':1}

if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('--repo',type=Path,required=True);a=p.parse_args();print(json.dumps(main(a.repo.resolve()),indent=2))
