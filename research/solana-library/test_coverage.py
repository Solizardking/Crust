import copy
import json
import unittest

from check_coverage import check, MATRIX, IDENTITIES


class CoverageTests(unittest.TestCase):
    def setUp(self):
        self.matrix = json.loads(MATRIX.read_text())
        self.catalog = json.loads(IDENTITIES.read_text())

    def test_snapshot(self):
        actual = check(self.matrix, self.catalog)
        self.assertEqual(actual["catalog_programs"], 23)
        self.assertEqual(actual["statuses"],
                         {"identity_only": 14, "interface_only": 6, "native_slice": 3})
        self.assertEqual(actual["complete_ports_confirmed"], 0)

    def reject(self, change):
        m = copy.deepcopy(self.matrix)
        change(m["rows"])
        with self.assertRaises(ValueError):
            check(m, self.catalog)

    def test_duplicate(self):
        self.reject(lambda rows: rows.append(rows[0]))

    def test_missing(self):
        self.reject(lambda rows: rows.pop())

    def test_unknown(self):
        self.reject(lambda rows: rows[0].update(program_id="unknown"))

    def test_false_promotion(self):
        self.reject(lambda rows: rows[0].update(status="complete_port"))

    def test_name_mismatch(self):
        self.reject(lambda rows: rows[0].update(name="Another program"))

    def test_evidence_required(self):
        self.reject(lambda rows: rows[0].update(status="native_slice", evidence=[]))

    def test_evidence_traversal(self):
        self.reject(lambda rows: rows[0].update(evidence=["../../etc/passwd"]))

    def test_missing_evidence(self):
        self.reject(lambda rows: rows[0].update(evidence=["no-such-file.json"]))


if __name__ == "__main__":
    unittest.main()
