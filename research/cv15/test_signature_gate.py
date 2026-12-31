import unittest
from solders.keypair import Keypair
from solders.litesvm import LiteSVM
from solders.system_program import transfer as sol_transfer, TransferParams
from solders.transaction import Transaction as Signed
from research.cv14.m1.bank import Account, Transaction
from research.cv14.m1.replay import transfer, SOL
from research.cv14.m4.bank import Chain
from research.cv14.m4.replay import CONFIG
from research.cv15.signature_gate import execute_authenticated, SignatureGateError
from research.cv15.authenticated_bank import AuthenticatedBank

class SignatureGateTest(unittest.TestCase):
    def test_ordinary_signed_transfers(self):
        payer, recipient, leader = Keypair(), Keypair(), Keypair()
        vm = LiteSVM()
        vm.airdrop(payer.pubkey(), 2*SOL)
        vm.airdrop(recipient.pubkey(), SOL)
        p,r,l = (str(k.pubkey()) for k in (payer, recipient, leader))
        h = vm.latest_blockhash()
        chain = Chain({p:Account(2*SOL),r:Account(SOL),l:Account(SOL)},CONFIG,{},l,bytes(h))
        for amount in (1_000_000,2_000_000,3_000_000):
            tx=Transaction(p,(transfer(p,r,amount),))
            ix=sol_transfer(TransferParams(from_pubkey=payer.pubkey(),to_pubkey=recipient.pubkey(),lamports=amount))
            signed=Signed.new_signed_with_payer([ix],payer.pubkey(),[payer],h)
            vm.send_transaction(signed)
            self.assertEqual(execute_authenticated(chain,tx,bytes(h),signed).status,"processed")
            self.assertEqual(chain.bank.get(p).lamports,vm.get_balance(payer.pubkey()))
            self.assertEqual(chain.bank.get(r).lamports,vm.get_balance(recipient.pubkey()))
    def test_missing_signed_object(self):
        payer, recipient, leader = Keypair(), Keypair(), Keypair()
        p,r,l = (str(k.pubkey()) for k in (payer, recipient, leader))
        h=bytes(LiteSVM().latest_blockhash())
        chain=AuthenticatedBank({p:Account(2*SOL),r:Account(SOL),l:Account(SOL)},CONFIG,{},l,h)
        state=chain.digest()
        with self.assertRaises(SignatureGateError):
            chain.submit(Transaction(p,(transfer(p,r,1_000_000),)),h,None)
        self.assertEqual(chain.digest(),state)

if __name__ == "__main__":
    unittest.main()
