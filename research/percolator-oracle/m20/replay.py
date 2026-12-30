"""Ordinary fictional read-only runtime gate replay."""
import hashlib,json,struct
from build_gate import compile_gate,FIXTURE_ACCOUNT,FIXTURE_OWNER,FEED_TAG
from solders.account import Account
from solders.instruction import Instruction,AccountMeta
from solders.litesvm import LiteSVM
from solders.message import Message
from solders.pubkey import Pubkey
from solders.transaction import Transaction
from solders.transaction_metadata import SimulatedTransactionInfo,FailedTransactionMetadata
import solders
elf=compile_gate()
pid=Pubkey(bytes([31])*32); payer=Pubkey(bytes([33])*32)
source=Pubkey(FIXTURE_ACCOUNT); owner=Pubkey(FIXTURE_OWNER)
rows=[]
for i in range(128):
    vm=LiteSVM().with_sigverify(False)
    vm.add_program(pid,elf)
    vm.set_account(payer,Account(10**9,b"",Pubkey.default()))
    clock=vm.get_clock(); clock.unix_timestamp=1000+i;vm.set_clock(clock)
    observation=clock.unix_timestamp-(i%31)
    # Fictional account bytes are deliberately seeded by the lab.
    data=FEED_TAG+struct.pack("<QQQ",observation,10000+i*100,5)
    vm.set_account(source,Account(10**7,data,owner))
    before=vm.get_account(source)
    ix=Instruction(pid,b"",[AccountMeta(source,False,False)])
    msg=Message.new_with_blockhash([ix],payer,vm.latest_blockhash())
    ret=vm.simulate_transaction(Transaction.new_unsigned(msg))
    assert isinstance(ret,SimulatedTransactionInfo),str(ret)
    assert vm.get_account(source)==before
    rows.append((i,observation,ret.meta().compute_units_consumed()))
# Synthetic freshness boundary with identical account bytes across two runtime clocks.
cases=[]
for now,want in [(1030,True),(1031,False)]:
    vm=LiteSVM().with_sigverify(False)
    vm.add_program(pid,elf)
    vm.set_account(payer,Account(10**9,b"",Pubkey.default()))
    clock=vm.get_clock(); clock.unix_timestamp=now;vm.set_clock(clock)
    vm.set_account(source,Account(10**7,FEED_TAG+struct.pack("<QQQ",1000,10000,5),owner))
    original=vm.get_account(source)
    ix=Instruction(pid,b"",[AccountMeta(source,False,False)])
    msg=Message.new_with_blockhash([ix],payer,vm.latest_blockhash())
    ret=vm.simulate_transaction(Transaction.new_unsigned(msg))
    assert isinstance(ret,SimulatedTransactionInfo if want else FailedTransactionMetadata)
    assert vm.get_account(source)==original
    cases.append({"runtime_time":now,"accepted":want})
print(json.dumps({"schema":"crust/m20-fictional-readonly-runtime-gate/v1","elf_bytes":len(elf),"elf_sha256":hashlib.sha256(elf).hexdigest(),"runtime":"Solders "+solders.__version__,"ordinary_cases":len(rows),"runtime_clock_boundary":cases,"cu_min":min(x[2] for x in rows),"cu_max":max(x[2] for x in rows),"case_digest":hashlib.sha256(json.dumps(rows,separators=(",",":")).encode()).hexdigest(),"no_instruction_data":True,"local_runtime_clock_syscall":True,"runtime_metadata_identity_guard_present":True,"provider_authenticated":False,"fixture_accounts_seeded":True,"actual_market_integration":False,"compiled_byte_proof":False,"settlement_eligible":False},indent=2))
