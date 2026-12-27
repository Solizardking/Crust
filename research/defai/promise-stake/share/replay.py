"""No-network synthetic single-owner share accounting, now paired with an independent integer oracle."""
import hashlib,json,struct,sys
from pathlib import Path
from solders.litesvm import LiteSVM
from solders.keypair import Keypair
from solders.instruction import AccountMeta,Instruction
from solders.system_program import create_account
from solders.transaction import Transaction
from solders.transaction_metadata import TransactionMetadata
import solders
assert solders.__version__=="0.29.0"
b=Path(sys.argv[1])
elf=(b/"share_model.so").read_bytes()
idl=json.loads((b/"share_model.idl.json").read_text())
discs={i["name"]:bytes(i["discriminator"]) for i in idl["instructions"]}
vm=LiteSVM()
payer,pool,program=[Keypair.from_seed(bytes([i])*32) for i in (21,22,23)]
P,A,I=payer.pubkey(),pool.pubkey(),program.pubkey()
vm.add_program(I,elf);vm.airdrop(P,10**10)
rows=[]
def run(name,want,units=None):
  data=discs[name]+(struct.pack("<Q",units) if units is not None else b"")
  ix=Instruction(I,data,[AccountMeta(A,name=="initialize",True),AccountMeta(P,True,False)])
  is_init=name=="initialize"
  ixs=[create_account(dict(from_pubkey=P,to_pubkey=A,lamports=vm.minimum_balance_for_rent_exemption(56),space=56,owner=I)),ix] if is_init else [ix]
  vm.expire_blockhash()
  r=vm.send_transaction(Transaction.new_signed_with_payer(ixs,P,[payer,pool] if is_init else [payer],vm.latest_blockhash()))
  assert isinstance(r,TransactionMetadata),r
  account=vm.get_account(A)
  got=struct.unpack("<QQ",account.data[40:56])
  assert got==want and account.owner==I and account.data[8:40]==bytes(P)
  rows.append({"step":name,"units":units,"assets":got[0],"supply":got[1],"cu":r.compute_units_consumed()})
assets=supply=100000
run("initialize",(assets,supply),assets)
for units in (111,3000,91,25000):
    assets+=units;run("credit_units",(assets,supply),units)
    deposit=units*2
    minted=deposit*supply//assets
    assets+=deposit;supply+=minted
    run("deposit",(assets,supply),deposit)
run("exit_all",(0,0))
print(json.dumps({"scope":"single-owner fictional share unit ledger; no token mint, stake protocol or funds","solders":solders.__version__,"elf_bytes":len(elf),"elf_sha256":hashlib.sha256(elf).hexdigest(),"rows":rows},indent=2,sort_keys=True))
