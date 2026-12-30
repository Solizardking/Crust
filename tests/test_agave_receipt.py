import json
from pathlib import Path
import unittest

from scripts.summarize_agave import summarize


class MacReceipt(unittest.TestCase):
    def setUp(self):
        path = Path(__file__).resolve().parents[1] / "evidence/agave-suite-dec28/4.5.2.json"
        self.data = json.loads(path.read_text())

    def test_counts(self):
        result = summarize(self.data)
        self.assertEqual(result["matched"], 156)
        self.assertEqual(result["extended_state_checks"], 6)
        self.assertEqual(result["extended_error_only"], 9)
        self.assertEqual(result["cases_and_peak_cu"]["vault"], [2, 1210])

    def test_wrong_error(self):
        self.data["receipt"]["programs"]["counter"]["cases"][1]["actual"] = None
        with self.assertRaises(ValueError):
            summarize(self.data)

    def test_missing_case(self):
        self.data["receipt"]["programs"]["amm"]["cases"].pop()
        with self.assertRaises(ValueError):
            summarize(self.data)
