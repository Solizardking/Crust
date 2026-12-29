import unittest

try:
    import solders
except ModuleNotFoundError:
    solders = None


@unittest.skipUnless(solders, "requires solders 0.29.0")
class OfflineSuite(unittest.TestCase):
    def test_unsigned_oracles(self):
        from native.agave_suite import build
        from solders.litesvm import LiteSVM
        from solders.pubkey import Pubkey
        from solders.account import Account
        from solders.transaction import Transaction
        from solders.message import Message

        programs, accounts, cases = build()
        self.assertEqual(len(cases), 15)
        vm = LiteSVM().with_sigverify(False)
        payer = Pubkey.new_unique()
        vm.set_account(payer, Account(10**10, b"", Pubkey.default()))
        for key, image in programs.values():
            vm.add_program(key, image)
        for key, (owner, data) in accounts.items():
            vm.set_account(key, Account(10000000, data, owner))
        for name, label, ix, err, outputs in cases:
            with self.subTest(program=name, case=label):
                message = Message.new_with_blockhash([ix], payer, vm.latest_blockhash())
                result = vm.simulate_transaction(Transaction.new_unsigned(message))
                if err:
                    code = err["InstructionError"][1]["Custom"]
                    self.assertIn(f"InstructionErrorCustom({code})", str(result.err()))
                else:
                    after = dict(result.post_accounts())
                    for key, data in outputs.items():
                        self.assertEqual(after[key].data, data)
                        self.assertEqual(after[key].owner, accounts[key][0])
