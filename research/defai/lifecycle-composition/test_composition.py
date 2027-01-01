import hashlib, unittest
from composition import report, canonical

class TestComposition(unittest.TestCase):
    def test_repeat(self): self.assertEqual(report(),report())
    def test_conservation(self):
        self.assertTrue(all(sum(x[k] for k in ("inactive","warmup","active","cooling","retired"))==100 for x in report()["evidence"]["views"]))
    def test_phases(self):
        self.assertEqual([x["fictional_phase"] for x in report()["evidence"]["views"]],["initialized","activating","active","deactivating","deactivated"])
    def test_digest(self):
        x=report()
        self.assertEqual(x["report_sha256"],hashlib.sha256(canonical(x["evidence"])).hexdigest())
    def test_scope(self):
        a=report()["evidence"]
        self.assertFalse(a["native_stake_equivalence"]);self.assertEqual(a["deployment_status"],"not_ready")
        self.assertTrue(all(x["network"] is None for x in a["views"]))
if __name__=="__main__": unittest.main()
