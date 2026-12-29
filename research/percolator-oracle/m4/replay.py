import hashlib,json,struct
from pathlib import Path
from compiler.program import idl
from compiler.program_sbpf import compile_program
from solders.account import Account
from solders.instruction import AccountMeta,Instruction
from solders.keypair import Keypair
from solders.litesvm import LiteSVM
from solders.message import Message
from solders.pubkey import Pubkey
from solders.transaction import Transaction
from solders.transaction_metadata import TransactionMetadata
import solders

root=Path(__file__).resolve().parent
source=(root.parent/"m3/bounded_sample_record.crust").read_text()
elf=compile_program(source).elf
assert hashlib.sha256(elf).hexdigest()==json.loads((root.parent/"m3/receipt.json").read_text())["elf_sha256"]
pid=Pubkey(bytes([31])*32)
recd=Keypair.from_seed(bytes([32])*32)
payer=Keypair.from_seed(bytes([33])*32)
vm=LiteSVM()
vm.add_program(pid,elf)
vm.airdrop(payer.pubkey(),10**10)
vm.set_account(recd.pubkey(),Account(10**7,bytes(32),pid,False,0))
spec=idl(compile_program(source).program)
tags={i["name"]:bytes(i["discriminator"]) for i in spec["instructions"]}
tag=bytes(spec["accounts"][0]["discriminator"])
def submit(name,args,signer=False):
    vm.expire_blockhash()
    ix=Instruction(pid,tags[name]+struct.pack("<"+"Q"*len(args),*args),[AccountMeta(recd.pubkey(),signer,True)])
    msg=Message.new_with_blockhash([ix],payer.pubkey(),vm.latest_blockhash())
    ret=vm.send_transaction(Transaction([payer,recd] if signer else [payer],msg,vm.latest_blockhash()))
    if not isinstance(ret,TransactionMetadata): raise AssertionError(str(ret))
    acc=vm.get_account(recd.pubkey())
    assert acc.owner==pid and acc.data[:8]==tag
    return struct.unpack("<QQQ",acc.data[8:32])
expected=(7,4,20)
assert submit("open",expected,True)==expected
rows=[]
for i in range(80):
    next_value=20+((i%9)-4)
    if abs(next_value-expected[2])>4:
        next_value=expected[2]
    expected=(7,4,next_value)
    actual=submit("record_sample",(next_value,))
    assert actual==expected
    rows.append(actual)
print(json.dumps({"schema":"crust/fictional-sample-runtime/v1","runtime":"Solders LiteSVM "+solders.__version__,"elf_sha256":hashlib.sha256(elf).hexdigest(),"ordinary_signed_local_updates":len(rows),"initialization_matches":1,"account_state_matches":len(rows),"result_sha256":hashlib.sha256(json.dumps(rows,separators=(",",":")).encode()).hexdigest(),"source_authentication":False,"actual_market_data":False,"percolator_parity":False,"scope":"ordinary signed local fictional reading-record lifecycle; preallocated test account, no external feed or assets"},sort_keys=True,indent=2))
