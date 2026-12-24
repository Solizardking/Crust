"""Rootbit's vault ELF in LiteSVM, driven by the Crust-generated clients."""
from __future__ import annotations

import importlib.util
import json
import os
import shutil
import unittest
from pathlib import Path

from native import rootbit_vault_runtime as runtime
from tests.test_rootbit_abi_fixture import _cargo_available

READY = os.environ.get("ROOTBIT") and importlib.util.find_spec("solders") and shutil.which("node")


class Expectations(unittest.TestCase):
    """These need neither Rootbit nor a VM."""

    def test_rootbit_statuses_and_balances(self):
        self.assertEqual([runtime.outcome(c) for c in runtime.rootbit_cases()], [
            (0, 75), (0, 0), (0, 2**63 - 1), (18, 100), (17, 100), (16, 100), (18, 100), (16, 0)])

    def test_boundaries_are_covered(self):
        cases = list(runtime.more_cases(0, 1))
        self.assertLessEqual({0, 1, 2**53 + 1, 2**63, runtime.U64}, {c["amount"] for c in cases})
        self.assertEqual({0, 255}, {c["bump"] for c in cases} - {13})
        self.assertEqual({0, 16, 17, 18}, {runtime.outcome(c)[0] for c in cases})

    def test_receipt_covers_both_clients(self):
        receipt = json.loads(runtime.RECEIPT.read_text(encoding="utf-8"))
        self.assertEqual({name: c["differences"] for name, c in receipt["clients"].items()},
                         {"typescript": 0, "rust": 0})
        self.assertEqual(receipt["rootbit"]["files"], runtime.PINS)

    def test_receipt_has_every_client_file(self):
        receipt = json.loads(runtime.RECEIPT.read_text(encoding="utf-8"))
        committed = runtime.tree_hashes(runtime.V2 / "clients")
        self.assertIn("ts/client.ts", committed)
        self.assertIn("rust/src/lib.rs", committed)
        self.assertEqual(receipt["generated_clients"], committed)


@unittest.skipUnless(READY, "needs ROOTBIT, solders and node")
class Replay(unittest.TestCase):
    def test_typescript_client(self):
        receipt = runtime.run(Path(os.environ["ROOTBIT"]), random_cases=200, clients=("typescript",))
        self.assertEqual(receipt["clients"]["typescript"]["differences"], 0)

    @unittest.skipUnless(_cargo_available(), "cargo not installed")
    def test_receipt(self):
        receipt = runtime.run(Path(os.environ["ROOTBIT"]))
        self.assertEqual(receipt, json.loads(runtime.RECEIPT.read_text(encoding="utf-8")))


if __name__ == "__main__":
    unittest.main()
