"""Unit tests for DEFAI-02 (#812) offline fictional stake accounting & receipt verifier."""

from __future__ import annotations

import json
import unittest
from pathlib import Path

from verify_defai02 import (
    AccountingRefusal,
    ROOT,
    apply_step,
    run_negative_tamper_test,
    verify_fixtures,
    verify_proof_receipt,
    verify_sha256sums,
)


class TestDefai02StakeAccounting(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.data = json.loads((ROOT / "fixtures" / "cases.json").read_text(encoding="utf-8"))

    def test_supported_and_refusal_fixtures(self) -> None:
        n_sup, n_ref = verify_fixtures(self.data)
        self.assertEqual(n_sup, 10)
        self.assertEqual(n_ref, 18)

    def test_negative_tamper_guard_rejects_mutation(self) -> None:
        run_negative_tamper_test(self.data)

    def test_proof_receipt_and_idl_integrity(self) -> None:
        proof = verify_proof_receipt()
        self.assertEqual(proof["elf_bytes"], 6600)
        self.assertEqual(
            proof["elf_sha256"],
            "9392857bac6d575a5825a539890ac196138673a84bc645c41324178733b8d3b4",
        )

    def test_sha256sums_manifest(self) -> None:
        checked = verify_sha256sums()
        self.assertGreaterEqual(checked, 8)

    def test_unknown_operation_fails_closed(self) -> None:
        ledger = apply_step(
            None,
            {"op": "open_ledger", "signer": "auth_x", "initial_units": 100, "open_epoch": 1},
        )
        with self.assertRaises(AccountingRefusal) as ctx:
            apply_step(ledger, {"op": "delegate_real_sol", "signer": "auth_x", "epoch": 2})
        self.assertEqual(ctx.exception.code, "UNSUPPORTED_OPERATION")


if __name__ == "__main__":
    unittest.main()
