import copy
import unittest
from migration_review import review, GENESIS, WALLET, OBSERVED_DAY, CAP


def fixtures():
    identity = dict(genesis=GENESIS, wallet=WALLET, day=OBSERVED_DAY)
    rows = [dict(signature="2"*88, slot=100, blockTime=1798678800, fee_payer=WALLET, fee=8_575_000, err=None),
            dict(signature="3"*88, slot=101, blockTime=1798678801, fee_payer=WALLET, fee=3_145_000, err={"InstructionError": [0, {"Custom": 22}]})]
    a = dict(identity, source="fixture A", commitment="finalized", covers_day_start=True,
             writer_stopped=True, captured_after_quiescence=True, finalized_through_slot=105, transactions=rows)
    b = copy.deepcopy(a)
    b["source"] = "fixture B"
    legacy = dict(identity, complete_submission_inventory=True, existing_journal_absent=True,
                  submissions=[dict(signature="2"*88, status="finalized"), dict(signature="3"*88, status="finalized"),
                    dict(signature="4"*88, status="expired", independent_history_absent=True,
                         last_valid_block_height=100, finalized_block_height=101, durable_nonce=False)])
    return a, b, legacy


class Migration(unittest.TestCase):
    def test_candidate_only_never_authorized(self):
        result = review(*fixtures(), OBSERVED_DAY)
        self.assertEqual(result["candidate_carry_in_lamports"], 11_720_000)
        self.assertEqual(result["failed_fee_paying_transactions"], 1)
        self.assertFalse(result["coverage_independently_proven"])
        self.assertFalse(result["migration_authorized"])

    def test_disagreement(self):
        a,b,l = fixtures()
        b["transactions"].pop()
        with self.assertRaises(ValueError): review(a,b,l,OBSERVED_DAY)

    def test_unknown(self):
        a,b,l = fixtures()
        l["submissions"][0]["status"] = "unknown"
        with self.assertRaises(ValueError): review(a,b,l,OBSERVED_DAY)

    def test_below_floor(self):
        a,b,l = fixtures()
        for x in (a,b): x["transactions"][1]["fee"] -= 1
        with self.assertRaises(ValueError): review(a,b,l,OBSERVED_DAY)

    def test_over_cap(self):
        a,b,l = fixtures()
        for x in (a,b): x["transactions"][0]["fee"] = CAP
        with self.assertRaises(ValueError): review(a,b,l,OBSERVED_DAY)

    def test_rollover(self):
        with self.assertRaises(ValueError): review(*fixtures(), "2027-01-01")

    def test_nonfinalized(self):
        a,b,l = fixtures()
        a["commitment"] = "confirmed"
        with self.assertRaises(ValueError): review(a,b,l,OBSERVED_DAY)

    def test_expiry(self):
        a,b,l = fixtures()
        l["submissions"][-1]["durable_nonce"] = True
        with self.assertRaises(ValueError): review(a,b,l,OBSERVED_DAY)

    def test_no_reset_existing_journal(self):
        a,b,l = fixtures()
        l["existing_journal_absent"] = False
        with self.assertRaises(ValueError): review(a,b,l,OBSERVED_DAY)
