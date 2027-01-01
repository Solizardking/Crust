"""Read-only catalog and starter consistency checks for the stacked program preview."""
import hashlib
import json
from pathlib import Path
import unittest
from studio import programs, proof_studio

ROOT = Path(__file__).resolve().parents[1]

class SiteExampleCatalogTests(unittest.TestCase):
    def test_catalog_and_starters_agree(self):
        data = json.loads((ROOT / "site/crust-example-catalog.json").read_text())
        rows = data["programs"]
        self.assertEqual(len(rows), 25)
        self.assertEqual(len({row["id"] for row in rows}), 25)
        self.assertEqual(data["status"], "draft_author_reported_local")
        for row in rows:
            p = ROOT / row["source_path"]
            self.assertEqual(hashlib.sha256(p.read_bytes()).hexdigest(), row["source_sha256"])
        ide = {row["id"] for row in programs.programs()}
        self.assertEqual(ide, {row["id"] for row in rows if row["studio_preview"]})
        new = {"attendance", "classroom_poll", "counter", "document_versions",
               "evidence_status", "lab_quota", "library_loan", "price_quote",
               "score_card", "tournament", "two_person_rule", "unit_converter"}
        self.assertTrue(new <= ide)
        self.assertTrue(new <= {r["id"] for r in proof_studio.starters()["starters"]})

if __name__ == "__main__":
    unittest.main()
