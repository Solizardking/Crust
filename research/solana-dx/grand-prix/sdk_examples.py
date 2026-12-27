"""Local-only SDK ergonomics: public fixture metadata and unsigned instruction encoding.

Also emits the #896 Grand Prix SDK gate results in contract shape (see
evidence_contract.py): the PDA gate is measured by the solders cross-check
below; the gates this script does not exercise are reported not_run with a
reason, never silently passed. The gate block is validated fail-closed
before the receipt is written.
"""
from pathlib import Path
import argparse,sys,json,hashlib
sys.path.insert(0,str(Path(__file__).resolve().parent))
import evidence_contract as EC

def run(repo):
    sys.path[:0]=[str(repo/'sdk/python'),str(repo)]
    from crust_sdk import App,build,address
    from solders.pubkey import Pubkey
    src=repo/'examples/programs/token_escrow.crust'; compiled=build(src); program=address(bytes([7])*32); holder=address(bytes([8])*32)
    app=App(compiled.idl,program)
    expected,bump=Pubkey.find_program_address([bytes([8])*32],Pubkey.from_string(program));assert app.authority(holder)==str(expected)
    gates={'pda':{'status':'pass','evidence':'local vault authority from the generated client matches solders Pubkey.find_program_address for the fixture holder seed (canonical derivation; see fixture_address and bump in this receipt)'},
           'cpi':{'status':EC.NOT_RUN,'reason':'sdk_examples.py checks unsigned client metadata only; no CPI invocation is performed'},
           'spl':{'status':EC.NOT_RUN,'reason':'fixed program metas are listed from the IDL, but no SPL token transfer semantics or rejection fixtures are executed here'},
           'offline_pyth':{'status':EC.NOT_RUN,'reason':'the Pyth-shaped fictional fixture adapter is price_fixture.py in this directory; sdk_examples.py does not run it'}}
    reasons=EC.validate_sdk_gates(gates)
    if reasons:raise SystemExit('evidence contract: SDK gates rejected: '+ '; '.join(reasons))
    row={'token_escrow_source_sha256':hashlib.sha256(src.read_bytes()).hexdigest(),'local_vault_authority_matches_solders':True,'fixture_address':str(expected),'bump':bump,'idl_instruction_names':[i['name'] for i in compiled.idl['instructions']],'fixed_program_metas':sorted({m['address'] for i in compiled.idl['instructions'] for m in i['accounts'] if 'address' in m}),'scope':'local unsigned client metadata, not new general CPI or PDA codegen','grand_prix_evidence':{'contract':EC.CONTRACT_SOURCE,'sdk_gates':gates}}
    return row
if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('--repo',required=True,type=Path);p.add_argument('--out',required=True,type=Path);a=p.parse_args();a.out.write_text(json.dumps(run(a.repo.resolve()),indent=2)+'\n')
