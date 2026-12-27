"""Local-only native Stake Program smoke. No network or external keys."""
import struct,json,hashlib,sys
from pathlib import Path
import solders
assert solders.__version__ == "0.29.0"
from solders.transaction_metadata import TransactionMetadata
from solders.account import Account
from solders.litesvm import LiteSVM
from solders.pubkey import Pubkey
from solders.keypair import Keypair
from solders.instruction import Instruction,AccountMeta
from solders.transaction import Transaction
from solders.system_program import create_account
from solders.sysvar import CLOCK,RENT,STAKE_HISTORY
from solders.clock import Clock
s=LiteSVM()
payer, stake, vote, node = [Keypair.from_seed(bytes([i])*32) for i in range(1,5)]
stake_id=Pubkey.from_string("Stake11111111111111111111111111111111111111")
vote_id=Pubkey.from_string("Vote111111111111111111111111111111111111111")
config=Pubkey.from_string("StakeConfig11111111111111111111111111111111")
M=AccountMeta
P=payer.pubkey()
A=stake.pubkey()
V=vote.pubkey()
N=node.pubkey()
s.airdrop(P,10_000_000_000)
s.airdrop(N,1_000_000)
rows=[]
build=Path(sys.argv[1]) if len(sys.argv)>1 else Path(__file__).parent/"build"
elf=(build/"lifecycle.so").read_bytes()
idl=json.loads((build/"lifecycle.idl.json").read_text())
disc={i["name"]:bytes(i["discriminator"]) for i in idl["instructions"]}
account_disc=bytes(idl["accounts"][0]["discriminator"])
program=Keypair.from_seed(bytes([5])*32).pubkey()
position=Keypair.from_seed(bytes([6])*32)
s.add_program(program,elf)
def ledger(op,amount=None):
    return Instruction(program,disc[op]+(struct.pack("<Q",amount) if amount is not None else b""),[M(position.pubkey(),op=="deposit",True),M(P,True,False)])

def run(name,ix,signers):
    s.expire_blockhash()
    tx=Transaction.new_signed_with_payer(ix,P,signers,s.latest_blockhash())
    r=s.send_transaction(tx)
    if not isinstance(r,TransactionMetadata):
        raise RuntimeError(name+": "+str(r))
    a=s.get_account(A)
    row={"stage":name,"cu":r.compute_units_consumed(),"stake_lamports":a.lamports if a else 0,"stake_data_sha256":hashlib.sha256(a.data).hexdigest() if a else None,"state_tag":int.from_bytes(a.data[:4],"little") if a and len(a.data)>=4 else None,"epoch":s.get_clock().epoch}
    pos=s.get_account(position.pubkey())
    if pos:
        assert pos.owner == program and pos.data[:8] == account_disc and pos.data[8:40] == bytes(P)
        principal_, shares, phase=struct.unpack("<QQQ",pos.data[40:64])
        row["ledger"]={"principal":principal_,"shares":shares,"phase":phase}
    rows.append(row)
def acc(to,owner,space,lamports):
    return create_account(dict(from_pubkey=P,to_pubkey=to,lamports=lamports,space=space,owner=owner))
def si(discr,data,metas):
    return Instruction(stake_id,struct.pack("<I",discr)+data,metas)
rent=s.minimum_balance_for_rent_exemption(200)
principal=2_000_000_000
run("initialize",[acc(A,stake_id,200,rent+principal),si(0,bytes(P)*2+struct.pack("<qQ",0,0)+bytes(Pubkey.default()),[M(A,False,True),M(RENT,False,False)]),acc(position.pubkey(),program,64,s.minimum_balance_for_rent_exemption(64)),ledger("deposit",principal)],[payer,stake,position])
run("vote_initialize",[acc(V,vote_id,3762,s.minimum_balance_for_rent_exemption(3762)),Instruction(vote_id,struct.pack("<I",0)+bytes(N)+bytes(P)*2+bytes([0]),[M(V,False,True),M(RENT,False,False),M(CLOCK,False,False),M(N,True,False)])],[payer,vote,node])
run("delegate",[si(2,b"",[M(A,False,True),M(V,False,False),M(CLOCK,False,False),M(STAKE_HISTORY,False,False),M(config,False,False),M(P,True,False)]),ledger("delegate")],[payer])
s.set_clock(Clock(435888001,0,1,1,0))
run("deactivate",[si(5,b"",[M(A,False,True),M(CLOCK,False,False),M(P,True,False)]),ledger("deactivate")],[payer])
s.set_clock(Clock(435888002,0,2,2,0))
run("withdraw",[si(4,struct.pack("<Q",principal+rent),[M(A,False,True),M(P,False,True),M(CLOCK,False,False),M(STAKE_HISTORY,False,False),M(P,True,False)]),ledger("redeem")],[payer])
assert s.get_balance(A) in (0,None)
assert [r["state_tag"] for r in rows] == [1,1,2,2,None]
assert [r["ledger"]["phase"] for r in rows] == [0,0,1,2,3]
assert all(r["ledger"]["principal"]==principal for r in rows)
assert [r["ledger"]["shares"] for r in rows] == [principal]*4+[0]
assert [r["stake_lamports"] for r in rows] == [rent+principal]*4+[0]
print(json.dumps({"scope":"isolated LiteSVM native Stake instructions with host-paired Crust ledger; synthetic epochs; no rewards or SPL mint","solders":solders.__version__,"elf_sha256":hashlib.sha256(elf).hexdigest(),"elf_bytes":len(elf),"rent":rent,"rows":rows},indent=2,sort_keys=True))
