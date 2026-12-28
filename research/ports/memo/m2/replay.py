"""Ordinary text log preview on an isolated LiteSVM instance."""
import hashlib,json
from pathlib import Path
from solders import __version__ as solders_version
from solders.instruction import Instruction
from solders.keypair import Keypair
from solders.litesvm import LiteSVM
from solders.pubkey import Pubkey
from solders.transaction import Transaction
from solders.transaction_metadata import SimulatedTransactionInfo,TransactionMetadata
from .lowering import compile_preview

HERE=Path(__file__).parent

def replay():
    assert solders_version=='0.29.0'
    source=HERE.joinpath('memo_length.crust').read_text()
    elf=compile_preview(source)
    assert elf==compile_preview(source)
    vm,program,payer=LiteSVM(),Pubkey.new_unique(),Keypair()
    vm.add_program(program,elf)
    assert isinstance(vm.airdrop(payer.pubkey(),1_000_000_000),TransactionMetadata)
    texts=['Crust','Hello Solana','🦞','日本語','a'*64,'é','a','Crustacean Nation']
    out=[]
    for text in texts:
        vm.expire_blockhash()
        tx=Transaction.new_signed_with_payer([Instruction(program,text.encode(),[])],payer.pubkey(),[payer],vm.latest_blockhash())
        result=vm.simulate_transaction(tx)
        assert isinstance(result,SimulatedTransactionInfo),result
        meta=result.meta()
        logs=[line.removeprefix('Program log: ') for line in meta.logs() if line.startswith('Program log: ')]
        assert logs==[text], logs
        out.append({'utf8_bytes':len(text.encode()),'compute_units':meta.compute_units_consumed(),'text_sha256':hashlib.sha256(text.encode()).hexdigest()})
    return {'schema':'crust/memo-log-preview/v0','elf_bytes':len(elf),'elf_sha256':hashlib.sha256(elf).hexdigest(),'runtime':'LiteSVM / Solders 0.29.0','ordinary_logs':out,'scope':'Source-shape bounded no-account log preview; not general compiler, full Memo compatibility, or proof.'}

if __name__=='__main__': print(json.dumps(replay(),sort_keys=True,indent=2))
