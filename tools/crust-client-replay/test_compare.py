"""Local, synthetic CL-03 controls. No client modules, VM or Git history needed."""
# SPDX-License-Identifier: Apache-2.0
import json
import unittest

import compare as c


def transcript(role):
    # Hand-calculated outcomes, independent of the implementation under test.
    outcomes = (("60", True, 60), ("50", False, 60), ("40", True, 100),
                ("0", True, 100), ("1", False, 100), ("18446744073709551615", False, 100))
    return {
        "schema": "crust-client/account-transcript/v1",
        "fixture": "piggy-bank-v1",
        "producer": role,
        "steps": [dict(amount=n, accepted=ok, saved=balance)
                  for n, ok, balance in outcomes],
    }


def encoded(data):
    return json.dumps(data).encode("utf-8")


class ComparisonTests(unittest.TestCase):
    def setUp(self):
        self.left = transcript("local-crust-litesvm")
        self.right = transcript("python-integer-reference")
        steps = []
        previous = 0
        for item in self.right["steps"]:
            steps.append(dict(before=previous, after=item["saved"], accepted=item["accepted"],
                              amount=item["amount"], data_sha256="0" * 64))
            previous = item["saved"]
        self.receipt = dict(schema="crust-client/local-replay/v1", steps=steps,
                            source_sha256=c.PINS["examples/programs/piggy_bank.crust"],
                            final_account=dict(cap=100, saved=100), reference_agreement=6)

    def compare(self):
        return c.compare(encoded(self.left), encoded(self.right), encoded(self.receipt))

    def test_six_records_in_execution_order(self):
        rows = self.compare()
        self.assertEqual([s["step"] for s in rows], [1, 2, 3, 4, 5, 6])
        self.assertEqual([s["before"] for s in rows], [0, 60, 60, 100, 100, 100])
        self.assertIs(rows[3]["accepted"], True)
        self.assertEqual(rows[-1]["amount"], "18446744073709551615")
        self.assertFalse(rows[-1]["accepted"])
        self.assertEqual(rows[-1]["saved"], 100)

    def test_reformatting_is_semantic_only(self):
        baseline = self.compare()
        raw = encoded(self.left)
        changed = json.dumps(self.left, sort_keys=True, indent=3).encode()
        self.assertNotEqual(raw, changed)
        self.assertEqual(c.compare(changed, encoded(self.right), encoded(self.receipt)), baseline)
        with self.assertRaisesRegex(ValueError, "SHA-256"):
            c.check_pin("reformatted", changed, c.digest(raw))

    def test_pin_rejects_changed_bytes_even_when_the_values_match(self):
        c.check_pin("sample", b"1", c.digest(b"1"))
        with self.assertRaisesRegex(ValueError, "sample"):
            c.check_pin("sample", b"1\n", c.digest(b"1"))

    def test_duplicate_keys_are_not_collapsed(self):
        raw = encoded(self.left).replace(b'"saved": 60', b'"saved": 0, "saved": 60', 1)
        with self.assertRaisesRegex(ValueError, "duplicate.*saved"):
            c.compare(raw, encoded(self.right), encoded(self.receipt))

    def test_changed_value_names_the_step_and_field(self):
        self.left["steps"][1]["saved"] = 61
        with self.assertRaisesRegex(ValueError, r"candidate step 2.*saved"):
            self.compare()

    def test_reference_is_checked_separately(self):
        self.right["steps"][5]["accepted"] = True
        with self.assertRaisesRegex(ValueError, "reference step 6.*accepted"):
            self.compare()

    def test_exact_normalized_record_not_just_a_stable_output(self):
        row = self.compare()[0]
        self.assertEqual(c.canonical([row]),
                         b'[{"accepted":true,"amount":"60","before":0,"saved":60,"step":1}]\n')

    def test_malformed_input_reports_which_source(self):
        for bad in (b"{", b"\xff", b"null", b"[]"):
            with self.subTest(raw=bad), self.assertRaisesRegex(ValueError, "reference"):
                c.compare(encoded(self.left), bad, encoded(self.receipt))

    def test_missing_extra_or_replaced_record(self):
        steps = self.left["steps"]
        for bad in (steps[:-1], steps + [steps[-1]], [steps[0]] + steps[:-1]):
            with self.subTest(size=len(bad)), self.assertRaises(ValueError):
                self.left["steps"] = bad
                self.compare()

    def test_swapped_equal_balance_steps_are_still_distinct(self):
        # The final two steps have identical flags and balances.
        for doc in (self.left, self.right, self.receipt):
            rows = doc["steps"]
            rows[-1], rows[-2] = rows[-2], rows[-1]
        with self.assertRaisesRegex(ValueError, "step 5.*amount"):
            self.compare()

    def test_wrong_role_fixture_or_extra_field(self):
        for k, v in (("producer", "python-integer-reference"), ("fixture", "piggy-bank-v2"),
                     ("schema", "v2"), ("unexpected", 1)):
            with self.subTest(key=k), self.assertRaises(ValueError):
                self.left = {**transcript("local-crust-litesvm"), k: v}
                self.compare()

    def test_strict_json_types_and_amount_spelling(self):
        for key, bad in (("accepted", 1), ("saved", 60.0), ("saved", True),
                         ("amount", 60), ("amount", "060"), ("unknown", None)):
            with self.subTest(key=key, value=bad), self.assertRaises(ValueError):
                self.left = transcript("local-crust-litesvm")
                self.left["steps"][0][key] = bad
                self.compare()

    def test_receipt_continuity_and_final_state(self):
        row = self.receipt["steps"][1]
        for obj, k, v in ((row, "before", 59), (row, "after", 61),
                          (row, "accepted", 0), (self.receipt, "reference_agreement", 5),
                          (self.receipt, "source_sha256", "f" * 64),
                          (self.receipt["final_account"], "saved", 99)):
            old = obj[k]
            with self.subTest(field=k), self.assertRaises(ValueError):
                obj[k] = v
                self.compare()
            obj[k] = old

    def test_unanimous_but_wrong_zero_transition(self):
        # Agreement alone is insufficient. At the cap, adding zero is legal.
        for doc in (self.left, self.right, self.receipt):
            doc["steps"][3]["accepted"] = False
        with self.assertRaisesRegex(ValueError, "step 4.*accepted"):
            self.compare()

    def test_rejected_step_cannot_change_balance_even_in_all_sources(self):
        for doc in (self.left, self.right):
            doc["steps"][-1]["saved"] = 99
        self.receipt["steps"][-1]["after"] = 99
        with self.assertRaisesRegex(ValueError, "step 6.*saved"):
            self.compare()

    def test_normalized_output_is_fixed_utf8_lf(self):
        rows = self.compare()
        self.assertEqual(c.canonical(rows), c.canonical([dict(reversed(x.items())) for x in rows]))
        self.assertTrue(c.canonical(rows).endswith(b"\n"))
        self.assertNotIn(b"\r", c.canonical(rows))
        self.assertEqual(json.loads(c.canonical(rows)), rows)


if __name__ == "__main__":
    unittest.main()
