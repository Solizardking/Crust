"""Local-only score lifecycle in LiteSVM. No network or real tokens."""
import hashlib
import json
import struct
import sys
from pathlib import Path

from solders.account import Account
from solders.instruction import AccountMeta, Instruction
from solders.keypair import Keypair
from solders.litesvm import LiteSVM
from solders.pubkey import Pubkey
from solders.transaction import Transaction
from solders.transaction_metadata import TransactionMetadata

HERE = Path(__file__).resolve().parent

def main():
    elf = Path(sys.argv[1]).read_bytes()
    proof = json.loads((HERE/'build/elastic_units.proof.json').read_text())
    assert hashlib.sha256(elf).hexdigest() == proof['elf_sha256']
    idl = json.loads((HERE/'build/elastic_units.idl.json').read_text())
    tags = {x['name']: bytes(x['discriminator']) for x in idl['instructions']}
    program = Pubkey(bytes([91])*32)
    owner, pool = Keypair(), Keypair()  # ephemeral, only in the in-process test VM
    vm = LiteSVM()
    vm.add_program(program, elf)
    vm.airdrop(owner.pubkey(), 10**9)
    # Simulate the program-owned account setup before its first initialization.
    vm.set_account(pool.pubkey(), Account(10**7, bytes(72), program, False, 0))
    trace = []
    def step(name, n, expected):
        metas = [AccountMeta(pool.pubkey(), name=='open', True), AccountMeta(owner.pubkey(), True, False)]
        ix = Instruction(program, tags[name] + struct.pack('<Q', n), metas)
        vm.expire_blockhash()
        result = vm.send_transaction(Transaction.new_signed_with_payer([ix], owner.pubkey(), [owner,pool] if name=='open' else [owner], vm.latest_blockhash()))
        if not isinstance(result, TransactionMetadata):
            raise RuntimeError(str(result.err()))
        data = vm.get_account(pool.pubkey()).data
        assert data[8:40] == bytes(owner.pubkey())
        state = struct.unpack('<QQQQ', data[40:72])
        assert state == expected, (name, state, expected)
        trace.append({'step':name,'units':n,'cap':state[0],'issued':state[1],'remaining':state[2],'retired':state[3],'cu':result.compute_units_consumed()})
    step('open', 100, (100,0,0,0))
    step('award', 40, (100,40,40,0))
    step('award', 60, (100,100,100,0))
    step('retire', 25, (100,100,75,25))
    step('retire', 75, (100,100,0,100))
    print(json.dumps({'scope':'local synthetic score record only','elf_sha256':proof['elf_sha256'],'steps':trace,'all_matched':True},indent=2))

if __name__=='__main__':
    main()
