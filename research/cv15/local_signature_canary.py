"""CV-15 preliminary local signature and message parity canary.

The bank still accepts an unsigned research transaction; Solders verifies the
signed reference before ordinary state comparisons. No network or voting.
"""
import json
from solders.keypair import Keypair
from solders.transaction import Transaction as Signed
from solders.system_program import transfer as sol_transfer, TransferParams
from solders.litesvm import LiteSVM
from research.cv14.m1.bank import Account, Transaction
from research.cv14.m1.replay import transfer, SOL
from research.cv14.m4.bank import Chain, message
from research.cv14.m4.replay import CONFIG


def replay():
    payer, recipient, leader = Keypair(), Keypair(), Keypair()
    vm = LiteSVM()
    vm.airdrop(payer.pubkey(), 2 * SOL)
    vm.airdrop(recipient.pubkey(), SOL)
    p, r, l = (str(k.pubkey()) for k in (payer, recipient, leader))
    h = vm.latest_blockhash()
    chain = Chain({p: Account(2 * SOL), r: Account(SOL), l: Account(SOL)},
                  CONFIG, {}, l, bytes(h))
    checks = 0
    for amount in (1_000_000, 2_000_000, 3_000_000):
        tx = Transaction(p, (transfer(p, r, amount),))
        ix = sol_transfer(TransferParams(from_pubkey=payer.pubkey(),
                                         to_pubkey=recipient.pubkey(), lamports=amount))
        signed = Signed.new_signed_with_payer([ix], payer.pubkey(), [payer], h)
        if signed.verify_with_results() != [True]:
            raise AssertionError("reference signature check failed")
        if message(chain.bank, tx, bytes(h)) != bytes(signed.message):
            raise AssertionError("message mismatch")
        vm.send_transaction(signed)
        outcome = chain.execute(tx, bytes(h))
        if outcome.status != "processed":
            raise AssertionError("local ordinary transfer failed")
        if chain.bank.get(p).lamports != vm.get_balance(payer.pubkey()):
            raise AssertionError("payer balance mismatch")
        if chain.bank.get(r).lamports != vm.get_balance(recipient.pubkey()):
            raise AssertionError("recipient balance mismatch")
        checks += 1
    return {"schema": "crust/cv15-local-signature-canary/v1",
            "message_matches": checks, "signed_reference_transactions": checks,
            "balance_matches": checks * 2, "bank_signature_verification": False,
            "public_network": False, "voting": False}


if __name__ == "__main__":
    print(json.dumps(replay(), sort_keys=True, indent=2))
