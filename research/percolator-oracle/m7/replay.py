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
import cryptography
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey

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
# Regression-only fictional instrument readings. Signature verification and
# compiled execution are separate local observations, not a trust boundary.
# No real data, external provider, or network.
test_key=Ed25519PrivateKey.from_private_bytes(bytes(range(32)))
public=test_key.public_key()
expected=(7,4,100)
assert submit("open",expected,True)==expected
rows=[]
for n in range(32):
    reading=100+n
    message=json.dumps({"domain":"fictional-lab-reading/v1","instrument":"fictional-device-A","reading":reading,"sequence":n},sort_keys=True,separators=(",",":")).encode()
    signature=test_key.sign(message)
    public.verify(signature,message)
    actual=submit("record_sample",(reading,))
    assert actual==(7,4,reading)
    rows.append({"message_sha256":hashlib.sha256(message).hexdigest(),"fictional_reading":reading,"record":actual})
print(json.dumps({"schema":"crust/fictional-provenance-runtime-correspondence/v1","runtime":"Solders LiteSVM "+solders.__version__,"cryptography_version":cryptography.__version__,"elf_sha256":hashlib.sha256(elf).hexdigest(),"ordinary_fixture_correspondences":len(rows),"result_sha256":hashlib.sha256(json.dumps(rows,sort_keys=True,separators=(",",":")).encode()).hexdigest(),"offchain_fixture_signature_verified":True,"compiled_source_authentication":False,"provider_authenticated":False,"real_price_data":False,"market_integration":False,"scope":"same fictional nonfinancial lab readings in two local observations; not on-chain provenance enforcement"},sort_keys=True,indent=2))
