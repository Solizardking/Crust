"""Local ordinary signed transfer sequences and checkpoint parity.

Solders signs and verifies reference transactions; Crust's bank remains an
unsigned research model. Only balances and message bytes are compared.
No voting, network, production identities or real assets.
"""
import json
import random
from solders.keypair import Keypair
from solders.transaction import Transaction as Signed
from solders.system_program import transfer as sol_transfer, TransferParams
from solders.litesvm import LiteSVM
from research.cv14.m1.bank import Account, Transaction
from research.cv14.m1.replay import transfer, SOL
from research.cv14.m4.bank import Chain, message
from research.cv15.authenticated_bank import AuthenticatedBank
from research.cv14.m4.replay import CONFIG

BLOCKS, STEPS, WALLETS = 20, 10, 4

def replay():
    rng = random.Random(15)
    identities = [Keypair() for _ in range(WALLETS)]
    leader = Keypair()
    addresses = [str(k.pubkey()) for k in identities]
    l = str(leader.pubkey())
    vm = LiteSVM()
    for key in identities:
        vm.airdrop(key.pubkey(), 10 * SOL)
    h = vm.latest_blockhash()
    accounts = {key: Account(10 * SOL) for key in addresses}
    accounts[l] = Account(SOL)
    chain = AuthenticatedBank(accounts, CONFIG, {}, l, bytes(h))
    live = AuthenticatedBank(accounts, CONFIG, {}, l, bytes(h))
    counts = {"message_matches": 0, "signed_reference_transactions": 0,
              "balance_matches": 0, "checkpoint_matches": 0}
    for block in range(BLOCKS):
        for step in range(STEPS):
            a, b = rng.sample(range(WALLETS), 2)
            amount = 1_000_000 + block * STEPS + step
            p, r = addresses[a], addresses[b]
            tx = Transaction(p, (transfer(p, r, amount),))
            ix = sol_transfer(TransferParams(from_pubkey=identities[a].pubkey(),
                to_pubkey=identities[b].pubkey(), lamports=amount))
            signed = Signed.new_signed_with_payer([ix], identities[a].pubkey(), [identities[a]], h)
            if signed.verify_with_results() != [True]:
                raise AssertionError("reference signature verification failed")
            if message(chain._chain.bank, tx, bytes(h)) != bytes(signed.message):
                raise AssertionError("ordinary legacy message mismatch")
            vm.send_transaction(signed)
            if chain.submit(tx, bytes(h), signed).status != "processed" or live.submit(tx, bytes(h), signed).status != "processed":
                raise AssertionError("ordinary transfer failed")
            for idx, address in enumerate(addresses):
                if chain.account(address).lamports != vm.get_balance(identities[idx].pubkey()):
                    raise AssertionError("balance mismatch")
                counts["balance_matches"] += 1
            counts["signed_reference_transactions"] += 1
            counts["message_matches"] += 1
        vm.expire_blockhash()
        h = vm.latest_blockhash()
        chain.end_block(bytes(h))
        live.end_block(bytes(h))
        restored = AuthenticatedBank.restore(json.loads(json.dumps(chain.snapshot())))
        if restored.digest() != chain.digest() or restored.digest() != live.digest():
            raise AssertionError("checkpoint mismatch")
        chain = restored
        counts["checkpoint_matches"] += 1
    return {"schema": "crust/cv15-local-sequence/v1", "synthetic_blocks": BLOCKS,
            **counts, "authenticated_research_interface": True, "bank_signature_verification": False,
            "reference_bank_hash_parity": False, "public_network": False, "voting": False}

if __name__ == "__main__":
    print(json.dumps(replay(), sort_keys=True, indent=2))
