"""Offline historical fixture replay; seeded accounts do not establish authenticity."""
import hashlib,json,base64
from pathlib import Path
from build_gate import compile_gate,ADDRESS,OWNER_ID
from solders.account import Account
from solders.instruction import Instruction,AccountMeta
from solders.litesvm import LiteSVM
from solders.message import Message
from solders.pubkey import Pubkey
from solders.transaction import Transaction
from solders.transaction_metadata import SimulatedTransactionInfo,FailedTransactionMetadata
import solders

root=Path(__file__).resolve().parent
m18=root.parent/"m18"
account=json.loads((m18/"core-account.json").read_text())["result"]
capture=json.loads((m18/"capture.json").read_text())
receipt18=json.loads((m18/"receipt.json").read_text())
blocktime=json.loads((m18/"core-block-time.json").read_text())["result"]
value=account["value"];data=base64.b64decode(value["data"][0],validate=True)
assert hashlib.sha256(data).hexdigest()=="7b000269381c0d1bbe92ec81e7e4c79f7c9cafc84570864b19649393765bffd0"
assert capture["address"]==ADDRESS and value["owner"]==OWNER_ID
assert capture["time_slot"]==account["context"]["slot"]==receipt18["slot"]
assert blocktime==receipt18["block_time"]
import struct
price,confidence,exponent,published=struct.unpack_from("<qQiq",data,73)
assert (price,confidence,exponent,published)==(receipt18["price_mantissa"],receipt18["confidence_mantissa"],-8,receipt18["publish_time"])
elf=compile_gate()
pid=Pubkey(bytes([31])*32);payer=Pubkey(bytes([33])*32);source=Pubkey.from_string(ADDRESS);owner=Pubkey.from_string(OWNER_ID)
def run(now,want):
    vm=LiteSVM().with_sigverify(False)
    vm.add_program(pid,elf)
    vm.set_account(payer,Account(10**9,b"",Pubkey.default()))
    clock=vm.get_clock();clock.unix_timestamp=now;clock.slot=capture["time_slot"];vm.set_clock(clock)
    vm.set_account(source,Account(value["lamports"],data,owner))
    before=vm.get_account(source)
    ix=Instruction(pid,b"",[AccountMeta(source,False,False)])
    msg=Message.new_with_blockhash([ix],payer,vm.latest_blockhash())
    ret=vm.simulate_transaction(Transaction.new_unsigned(msg))
    assert isinstance(ret,SimulatedTransactionInfo if want else FailedTransactionMetadata),str(ret)
    assert vm.get_account(source)==before
    if want:
        assert source not in dict(ret.post_accounts()) or dict(ret.post_accounts())[source]==before
        cu=ret.meta().compute_units_consumed()
    else:cu=ret.meta().compute_units_consumed()
    return {"runtime_time":now,"age_seconds":now-published,"accepted":want,"compute_units":cu}
rows=[run(published+age,0<=age<=30) for age in range(-1,32)]
print(json.dumps({"schema":"crust/m21-historical-receiver-layout-gate/v1","elf_bytes":len(elf),"elf_sha256":hashlib.sha256(elf).hexdigest(),"source_sha256":hashlib.sha256((root/"receiver_policy.crust").read_bytes()).hexdigest(),"capture_data_sha256":receipt18["data_sha256"],"capture_slot":capture["time_slot"],"capture_time":blocktime,"capture_age_seconds":blocktime-published,"price_e6":price//100,"runtime":"Solders "+solders.__version__,"cases":rows,"no_instruction_data":True,"runtime_clock_only":True,"runtime_metadata_only":True,"clock_unavailable_tested":False,"fixture_seeded":True,"provider_authenticated":False,"receiver_write_replayed":False,"compiled_byte_proof":False,"market_integration":False,"settlement_eligible":False},indent=2))
