"""Checks the M16 receipt. The replay needs solders 0.29.0 and the proof needs z3-solver 5.5.0; without them those tests are skipped."""
import json
from pathlib import Path
import sys
import unittest

HERE = Path(__file__).resolve().parent
sys.path[:0] = [str(HERE), str(HERE.parents[2])]
RECEIPT = json.loads((HERE / "receipt.json").read_text(encoding="utf-8"))


def needs(module):
    try:
        __import__(module)
    except ImportError:
        return unittest.skip(f"needs {module}")
    return lambda test: test


class Gated(unittest.TestCase):
    @needs("solders.litesvm")
    def test_the_local_run_is_current(self):
        import replay
        self.assertEqual(json.loads(json.dumps(replay.run())), RECEIPT["replay"])

    @needs("z3")
    def test_the_proof_is_current(self):
        import prove
        self.assertEqual(json.loads(json.dumps(prove.run())), RECEIPT["proof"])

    def test_the_receipt_covers_one_program_and_claims_no_release(self):
        self.assertEqual(RECEIPT["proof"]["elf_sha256"], RECEIPT["replay"]["elf_sha256"])
        # Without these two, the subtraction that follows still stops with an error. No other check can go.
        self.assertEqual([r["without"] for r in RECEIPT["proof"]["removed_checks"] if r["still_proved"]],
                         ["published <= clock.now", "feed.published <= clock.now"])
        for part in ("proof", "replay"):
            for claim in ("provider_authenticated", "live_data", "market_integration", "percolator_parity"):
                self.assertIs(RECEIPT[part][claim], False)


if __name__ == "__main__":
    unittest.main()
