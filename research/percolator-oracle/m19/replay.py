"""Ordinary synthetic policy record; no external source or financial state."""
import hashlib,json,struct
from pathlib import Path
from compiler.program import idl
from compiler.program_sbpf import compile_program
from verify.program import prove_program
from solders.account import Account
from solders.instruction import AccountMeta,Instruction
from solders.litesvm import LiteSVM
from solders.keypair import Keypair
from solders.message import Message
from solders.pubkey import Pubkey
from solders.transaction import Transaction
from solders.transaction_metadata import SimulatedTransactionInfo
import solders,z3

root=Path(__file__).resolve().parent
source=(root/"price_policy_record.crust").read_text()
build=compile_program(source); proof=prove_program(source,build=build)
assert proof["status"]=="proved" and proof["bytes"]["status"]=="proved"
assert all(x["status"]=="proved" for x in proof["rules"])
spec=idl(build.program)
tags={i["name"]:bytes(i["discriminator"]) for i in spec["instructions"]}
tag=bytes(spec["accounts"][0]["discriminator"])
pid=Pubkey(bytes([31])*32)
sender=Keypair.from_seed(bytes([33])*32).pubkey()
record=Pubkey(bytes([32])*32)
cases=[]
# All timestamps are historical synthetic values, not a trusted runtime clock.
# Ordinary valid fictional observations only; no public RPC or financial action.
for i in range(256):
    last=1000+2*i; observed=last+1; now=observed+(i%31)
    price=100+10000*(i+1); confidence=price//1000
    vm=LiteSVM().with_sigverify(False)
    vm.add_program(pid,build.elf)
    vm.set_account(sender,Account(10**9,b"",Pubkey.default(),False,0))
    initial=tag+struct.pack("<QQQ",7,last,0)
    vm.set_account(record,Account(10**7,initial,pid,False,0))
    args=(7,observed,now,price,confidence)
    ix=Instruction(pid,tags["record_sample"]+struct.pack("<QQQQQ",*args),[AccountMeta(record,False,True)])
    msg=Message.new_with_blockhash([ix],sender,vm.latest_blockhash())
    res=vm.simulate_transaction(Transaction.new_unsigned(msg))
    assert isinstance(res,SimulatedTransactionInfo),str(res)
    expected=tag+struct.pack("<QQQ",7,observed,price//100)
    post=dict(res.post_accounts())[record]
    assert post.owner==pid and post.data==expected
    assert vm.get_account(record).data==initial
    cases.append((i,observed,price//100,res.meta().compute_units_consumed()))
receipt={"schema":"crust/m19-fictional-policy-record/v1","source_sha256":proof["source_sha256"],"elf_sha256":proof["elf_sha256"],"elf_bytes":proof["elf_bytes"],"rules":len(proof["rules"]),"proof":proof["bytes"],"z3":z3.get_version_string(),"runtime":"Solders "+solders.__version__,"ordinary_fixture_cases":len(cases),"case_digest":hashlib.sha256(json.dumps(cases,separators=(",",":")).encode()).hexdigest(),"cu_min":min(x[3] for x in cases),"cu_max":max(x[3] for x in cases),"source_authentication":False,"trusted_clock":False,"receiver_abi_correspondence":False,"real_price_data":False,"market_integration":False,"persisted_state":False,"settlement_eligible":False}
print(json.dumps(receipt,indent=2))
