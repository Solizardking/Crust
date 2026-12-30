"""Bounded account-state commitments, not Solana bank hashes.

Uses ordinary transfers in isolated LiteSVM and the authenticated research
interface. Compare only the four fields represented by CV-14 accounts.
"""
import hashlib
import json
from solders.keypair import Keypair
from solders.transaction import Transaction as Signed
from solders.system_program import transfer as sol_transfer, TransferParams
from solders.litesvm import LiteSVM
from research.cv14.m1.bank import Account, Transaction
from research.cv14.m1.replay import transfer, SOL
from research.cv14.m4.replay import CONFIG
from research.cv15.authenticated_bank import AuthenticatedBank

def project(address, account):
    return {"address": address, "lamports": account.lamports,
            "data_hex": bytes(account.data).hex(), "owner": str(account.owner),
            "executable": account.executable}

def commitment(rows):
    raw = json.dumps(sorted(rows, key=lambda row: row["address"]),
                     sort_keys=True, separators=(",", ":")).encode()
    return hashlib.sha256(b"crust/cv15/named-account-state/v1\0"+raw).hexdigest()

def replay():
    identities = [Keypair() for _ in range(6)]
    leader = Keypair()
    addresses = [str(k.pubkey()) for k in identities]
    vm = LiteSVM()
    for key in identities:
        vm.airdrop(key.pubkey(), 10*SOL)
    h = vm.latest_blockhash()
    records = {key: Account(10*SOL) for key in addresses}
    records[str(leader.pubkey())] = Account(SOL)
    bank = AuthenticatedBank(records, CONFIG, {}, str(leader.pubkey()), bytes(h))
    counts = {"transfers": 0, "named_account_matches": 0, "field_matches": 0,
              "projected_commitment_matches": 0, "checkpoint_matches": 0}
    for block in range(25):
        for step in range(12):
            a, b = step%6, (step+1+block%5)%6
            if a == b:
                b = (b+1)%6
            amount = 1_000_000 + block*12 + step
            tx = Transaction(addresses[a], (transfer(addresses[a],addresses[b],amount),))
            ix = sol_transfer(TransferParams(from_pubkey=identities[a].pubkey(),
                 to_pubkey=identities[b].pubkey(),lamports=amount))
            signed = Signed.new_signed_with_payer([ix],identities[a].pubkey(),[identities[a]],h)
            vm.send_transaction(signed)
            if bank.submit(tx,bytes(h),signed).status != "processed":
                raise AssertionError("ordinary transfer failed")
            own = [project(address,bank.account(address)) for address in addresses]
            ref = [project(address,vm.get_account(key.pubkey())) for address,key in zip(addresses,identities)]
            if own != ref or commitment(own) != commitment(ref):
                raise AssertionError("named account state differs")
            counts["transfers"] += 1
            counts["named_account_matches"] += len(own)
            counts["field_matches"] += 4*len(own)
            counts["projected_commitment_matches"] += 1
        vm.expire_blockhash()
        h=vm.latest_blockhash()
        bank.end_block(bytes(h))
        before=bank.digest()
        bank=AuthenticatedBank.restore(json.loads(json.dumps(bank.snapshot())))
        if bank.digest()!=before:
            raise AssertionError("checkpoint mismatch")
        counts["checkpoint_matches"]+=1
    return {"schema":"crust/cv15/named-account-state/v1",**counts,
            "synthetic_blocks":25,"reference":"LiteSVM",
            "agave_bank_hash_parity":False,"includes_sysvars":False,"voting":False}
if __name__=="__main__":
    print(json.dumps(replay(),sort_keys=True,indent=2))
