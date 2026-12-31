import json
from pathlib import Path
import sys
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parent))
import agave_receipt as m1

RESULT = 'RESULT {"engine":"agave","blocks":60,"compute_units":7,"ms":1.5,"most_memory_mb":2}\n'
GOOD = ("BOOKS 5 accounts hold exactly what the list says: 5 pools\n"
        "RIGHT 60 bank hashes and the compute units of every block are those of the window; 9 transactions, 0 of them failed; it has no receipts to compare\n" + RESULT)


class TestReceipt(unittest.TestCase):
    def test_a_finished_run(self):
        self.assertEqual(m1.finished(GOOD, 60, 9, 5, True, 7), {"milliseconds": 1.5, "most_memory_mb": 2})

    def test_anything_else_is_no_finished_run(self):
        for old, new in (("BOOKS 5 ", "BOOKS 4 "), ("RIGHT 60", "RIGHT 59"), ("9 transactions", "8 transactions"), (", 0 of them", ", 1 of them"), ('"agave"', '"fang"'),
                         ('"compute_units":7', '"compute_units":8'), (RESULT, ""), (RESULT, RESULT * 2), ("BOOKS", "WRONG slot 1: x\nBOOKS")):
            with self.subTest(new=new):
                self.assertIn(old, GOOD)
                with self.assertRaises(ValueError):
                    m1.finished(GOOD.replace(old, new), 60, 9, 5, True, 7)
        with self.assertRaises(ValueError):
            m1.finished(GOOD, 60, 9, 5, False, 7)                            # comparing is not recording

    def test_a_mistake_has_to_stop_the_run_for_its_own_reason(self):
        self.assertEqual(m1.refused("WRONG slot 1: signatures: SignatureFailure\n", "SignatureFailure"), "slot 1: signatures: SignatureFailure")
        for text in ("", GOOD, "WRONG slot 1: out of memory\n", "WRONG a: SignatureFailure\n" * 2, "WRONG a: SignatureFailure\n" + GOOD):
            with self.assertRaises(ValueError):
                m1.refused(text, "SignatureFailure")

    def test_the_kept_receipts_claim_no_speed_and_match_the_pin(self):
        pin = json.loads(m1.PIN_PATH.read_text("utf-8"))
        small, kept = pin["profiles"]["small"], sorted(m1.PIN_PATH.parent.glob("receipts/m1-agave-*.json"))
        self.assertTrue(kept)
        for path in kept:
            r = json.loads(path.read_text("utf-8"))
            self.assertEqual([r[k] for k in ("crust_executed", "fang_executed", "comparable")], [False] * 3)
            self.assertEqual((r["upstream_commit"], r["transactions"], r["blocks_same_state_hash_and_cu"], r["compute_units"], r["accounts_as_the_formula_says"]),
                             (pin["commit"], small["transactions"], small["blocks"], small["expected_total_cu"], small["accounts"]))
            self.assertEqual(set(r["refused_mistakes"]), {*m1.MISTAKES, "forged signature that every hash fits"})


if __name__ == "__main__":
    unittest.main()
