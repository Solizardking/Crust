import copy, json, pathlib, unittest
import checker
DOC = json.loads(pathlib.Path(__file__).with_name("manifest.json").read_text())
class CheckerTest(unittest.TestCase):
    def test_dossier_holds(self):
        self.assertEqual(checker.check(copy.deepcopy(DOC)), [])
    def test_ready_without_evidence_flagged(self):  # negative control
        d = copy.deepcopy(DOC); d["gates"][0]["verdict"] = "READY"; d["gates"][0]["evidence"] = []
        self.assertTrue(any("unsupported" in e or "no evidence" in e for e in checker.check(d)))
    def test_tampered_pin_flagged(self):  # negative control
        d = copy.deepcopy(DOC); d["pins"][0]["sha256"] = "0" * 64
        self.assertTrue(any("pin mismatch" in e for e in checker.check(d)))
    def test_unpinned_evidence_flagged(self):  # negative control
        d = copy.deepcopy(DOC); d["gates"][1]["evidence"] = ["research/percolator-oracle/m17/README.md"]
        self.assertTrue(any("not pinned" in e for e in checker.check(d)))
    def test_overall_go_with_blocked_gates_flagged(self):  # negative control
        d = copy.deepcopy(DOC); d["overall"] = "GO for Devnet"
        self.assertTrue(any("overall GO inconsistent" in e for e in checker.check(d)))
    def test_duplicate_gate_flagged(self):  # negative control
        d = copy.deepcopy(DOC); d["gates"][1]["gate"] = d["gates"][0]["gate"]
        self.assertTrue(any("duplicate gate" in e for e in checker.check(d)))
    def test_missing_gate_flagged(self):  # negative control
        d = copy.deepcopy(DOC); d["gates"] = d["gates"][:-1]
        self.assertTrue(any("missing gate" in e for e in checker.check(d)))
    def test_unknown_verdict_flagged(self):  # negative control
        d = copy.deepcopy(DOC); d["gates"][0]["verdict"] = "MAYBE"
        self.assertTrue(any("unknown verdict" in e for e in checker.check(d)))
    def test_changed_source_commit_flagged(self):  # negative control
        d = copy.deepcopy(DOC); d["pinned_commit"] = "0" * 40
        self.assertTrue(any("pinned_commit changed" in e for e in checker.check(d)))
    def test_ready_on_irrelevant_evidence_flagged(self):  # negative control
        d = copy.deepcopy(DOC)
        g = next(x for x in d["gates"] if x["gate"] == "ci")
        g["verdict"] = "READY"; g["blockers"] = []
        g["evidence"] = ["research/percolator-oracle/m14/market.json"]
        self.assertTrue(any("irrelevant pinned evidence" in e for e in checker.check(d)))
    def test_relabel_all_ready_clearing_blockers_flagged(self):  # regression
        d = copy.deepcopy(DOC)
        for g in d["gates"]:
            g["verdict"] = "READY"; g["blockers"] = []
        d["overall"] = "GO for Devnet"
        errs = checker.check(d)
        self.assertTrue(any("frozen verdict" in e for e in errs))
        self.assertTrue(any("frozen overall" in e for e in errs))
    def test_substituted_pin_flagged(self):  # negative control
        d = copy.deepcopy(DOC)
        d["pins"][0] = {"path": "research/percolator-oracle/m15/manifest.py",
                        "bytes": 3598,
                        "sha256": "7e578ad9150ea13e1454b38548ebbc497685f82ed200f5f0567e00b2d2f53f0f"}
        self.assertTrue(any("pin set differs from frozen manifest" in e for e in checker.check(d)))
    def test_no_gate_claims_ready(self):
        self.assertFalse(any(g["verdict"] in checker.READY for g in DOC["gates"]))
if __name__ == "__main__":
    unittest.main()
