import unittest
from research.cv15.runtime_state_inventory import summarize


def account(key, value):
    return {"key": [key] * 32, "lamports": value, "data": "",
            "owner": [0] * 32, "executable": False}


def snapshot(slot, accounts):
    return {"slot": slot, "reference_inputs": {"snapshot_accounts": accounts}}


class InventoryTest(unittest.TestCase):
    def test_ordinary_snapshot_sequence(self):
        rows = [snapshot(0, [account(1, 10), account(2, 20)]),
                snapshot(1, [account(1, 11), account(2, 20), account(3, 30)]),
                snapshot(2, [account(1, 11), account(3, 30)])]
        report = summarize(rows)
        self.assertEqual(report["snapshots"], 3)
        self.assertEqual(report["unique_accounts"], 3)
        self.assertEqual(report["unique_changed_accounts"], 3)
        self.assertEqual(report["account_observations"], 7)
        self.assertEqual(report["added_observations"], 1)
        self.assertEqual(report["removed_observations"], 1)
        self.assertEqual(report["updated_observations"], 1)
        self.assertFalse(report["full_bank_hash_parity"])
        self.assertFalse(report["voting"])
