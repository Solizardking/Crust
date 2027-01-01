"""Local-only LiteSVM replay using entirely fictional GitHub identities and ephemeral keys."""
import hashlib
import json
import struct
import sys
from pathlib import Path

from solders.instruction import AccountMeta, Instruction
from solders.keypair import Keypair
from solders.litesvm import LiteSVM
from solders.system_program import create_account
from solders.transaction import Transaction
from solders.transaction_metadata import TransactionMetadata
import solders
from snapshot import digest, pack_row, project

assert solders.__version__ == '0.29.0'
b = Path(sys.argv[1])
elf = (b/'bounty_receipt.so').read_bytes()
idl = json.loads((b/'bounty_receipt.idl.json').read_text())
vm = LiteSVM()
publisher, program = Keypair.from_seed(bytes([21])*32), Keypair.from_seed(bytes([22])*32)
P, I = publisher.pubkey(), program.pubkey()
vm.add_program(I, elf)
vm.airdrop(P, 10**10)
ledger = {'repo':'fictional/Crust', 'slots': [
    {'slot_id':f'fictional-{i}', 'issue_url':f'https://example.invalid/issues/{i}', 'issue':i,
     'contributor':login, 'contributor_id':uid, 'status':state, 'reward_sol':0.25,
     'private_example':'must never be projected'} for i, (login,uid,state) in enumerate([
        ('',0,'open'), ('example-builder',101,'active'), ('a'*39,102,'accepted'), ('example-4',103,'paid')], 1)]}
snap = project(ledger, '1'*40)
assert 'private_example' not in json.dumps(snap)
assert digest(snap)==digest(project({'repo':ledger['repo'],'slots':list(reversed(ledger['slots']))}, '1'*40))
rows = []
for i, row in enumerate(snap['rows'], 1):
    record = Keypair.from_seed(bytes([30+i])*32)
    A = record.pubkey()
    fields = pack_row(snap,row)
    ix = Instruction(I,bytes(idl['instructions'][0]['discriminator'])+fields,[AccountMeta(A,True,True),AccountMeta(P,True,False)])
    space=8+32+len(fields)
    init=create_account(dict(from_pubkey=P,to_pubkey=A,lamports=vm.minimum_balance_for_rent_exemption(space),space=space,owner=I))
    vm.expire_blockhash()
    result=vm.send_transaction(Transaction.new_signed_with_payer([init,ix],P,[publisher,record],vm.latest_blockhash()))
    assert isinstance(result,TransactionMetadata),result
    actual=vm.get_account(A)
    assert actual.owner==I and actual.data==bytes(idl['accounts'][0]['discriminator'])+bytes(P)+fields
    name_len=struct.unpack_from('<Q',actual.data,8+32+64+8)[0]
    assert actual.data[8+32+64+16:8+32+64+16+name_len].decode('ascii')==row['github_login']
    rows.append({'state':row['state'],'name_length':name_len,'account_bytes':space,'cu_including_create':result.compute_units_consumed()})
print(json.dumps({'scope':'fictional local LiteSVM only; no live networks, payments or contributor disclosure', 'elf_bytes':len(elf),'elf_sha256':hashlib.sha256(elf).hexdigest(),'solders':solders.__version__,'rows':rows},indent=2,sort_keys=True))
