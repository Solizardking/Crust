"""Local-only SDK ergonomics: public fixture metadata and unsigned instruction encoding."""
from pathlib import Path
import argparse,sys,json,hashlib

def run(repo):
    sys.path[:0]=[str(repo/'sdk/python'),str(repo)]
    from crust_sdk import App,build,address
    from solders.pubkey import Pubkey
    src=repo/'examples/programs/token_escrow.crust'; compiled=build(src); program=address(bytes([7])*32); holder=address(bytes([8])*32)
    app=App(compiled.idl,program)
    expected,bump=Pubkey.find_program_address([bytes([8])*32],Pubkey.from_string(program));assert app.authority(holder)==str(expected)
    row={'token_escrow_source_sha256':hashlib.sha256(src.read_bytes()).hexdigest(),'local_vault_authority_matches_solders':True,'fixture_address':str(expected),'bump':bump,'idl_instruction_names':[i['name'] for i in compiled.idl['instructions']],'fixed_program_metas':sorted({m['address'] for i in compiled.idl['instructions'] for m in i['accounts'] if 'address' in m}),'scope':'local unsigned client metadata, not new general CPI or PDA codegen'}
    return row
if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('--repo',required=True,type=Path);p.add_argument('--out',required=True,type=Path);a=p.parse_args();a.out.write_text(json.dumps(run(a.repo.resolve()),indent=2)+'\n')
