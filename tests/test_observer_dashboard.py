"""Ordinary, local-only tests of the observer dashboard and evidence index."""
import json
import tempfile
import unittest
from types import SimpleNamespace
from urllib.request import urlopen
from research.observer import observer as o


class DashboardTest(unittest.TestCase):
    def test_persisted_window_and_segment_boundaries(self):
        with tempfile.TemporaryDirectory() as directory:
            ledger = o.Ledger(directory, o.DEVNET)
            try:
                # Ordinary stored-row fixture: two segments, skipped slots and
                # one timestamp unavailable. The history read is not replay.
                for i in range(75):
                    ledger.db.execute("INSERT INTO blocks VALUES (?, ?, ?, ?, ?, ?, ?, ?)",
                        (100 + 2*i, 98 + 2*i, i, None if i == 20 else i,
                         o.DEVNET, 1 if i < 40 else 2, i % 5, "fixture"))
                result = ledger.history()
                self.assertEqual(len(result["blocks"]), o.HISTORY_LIMIT)
                self.assertEqual(result["blocks"][0]["slot"], 130)
                self.assertEqual(result["blocks"][-1]["slot"], 248)
                self.assertEqual(result["segment_changes"], 1)
                self.assertEqual(result["transactions"], 120)
                self.assertIsNone(result["blocks"][5]["block_time"])
            finally:
                ledger.close()
            reopened = o.Ledger(directory, o.DEVNET)
            try:
                self.assertEqual(reopened.history(), result)
            finally:
                reopened.close()

    def test_startup_has_no_invented_observations(self):
        status = o.StartupStatus(SimpleNamespace(name="fixture")).health()
        self.assertEqual(status["history"]["blocks"], [])
        self.assertIn("No stored blocks yet", o.page(status))
        self.assertIn("not qualified", o.page(status))
        self.assertFalse(status["healthy"])

    def test_evidence_records_have_exact_public_pins_and_limits(self):
        records = o.EVIDENCE["records"]
        self.assertEqual(len({r["id"] for r in records}), len(records))
        for r in records:
            self.assertRegex(r["revision"], r"^[0-9a-f]{40}$")
            self.assertTrue(r["source"].startswith("https://github.com/Solizardking/"))
            self.assertIn("/blob/" + r["revision"] + "/", r["source"])
            self.assertTrue(r["limitations"])
            self.assertIn(r["group"], {"validator", "proof"})

    def test_read_only_index_and_existing_status(self):
        startup = o.StartupStatus(SimpleNamespace(name="fixture"))
        server = o.serve(startup, "127.0.0.1", 0)
        self.addCleanup(server.server_close)
        self.addCleanup(server.shutdown)
        base = f"http://127.0.0.1:{server.server_port}"
        with urlopen(base + "/evidence.json") as reply:
            self.assertEqual(json.load(reply), o.EVIDENCE)
            self.assertEqual(reply.headers["Cache-Control"], "no-store")
        with urlopen(base + "/status.json") as reply:
            self.assertEqual(json.load(reply)["schema"], "crust/observer-status/v1")
        with urlopen(base + "/") as reply:
            page = reply.read().decode()
            self.assertIn("Download evidence index", page)
            self.assertIn("does not vote", page)

    def test_normal_window_renders_chart_and_table(self):
        status = o.StartupStatus(SimpleNamespace(name="fixture")).health()
        status["history"] = {"limit": 60, "transactions": 5, "segment_changes": 1,
                             "blocks": [{"slot": 1, "height": 1, "transactions": 2, "segment": 1},
                                        {"slot": 4, "height": 2, "transactions": 3, "segment": 2}]}
        page = o.page(status)
        self.assertIn("New observed segment", page)
        self.assertIn("5 transactions", page)
        self.assertIn("history-chart", page)
        self.assertIn("not network-wide throughput", page)


if __name__ == "__main__":
    unittest.main()
