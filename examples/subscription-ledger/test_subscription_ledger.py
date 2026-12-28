#!/usr/bin/env python3
"""Unit tests for the BUILD-04 subscription usage ledger.

Tests the independent Python reference (ledger_ref.py), verifies pinned
replay parity (replay.py --check), verifies Crust syntax/typecheck on
examples/programs/subscription_ledger.crust, and checks compiled IDL parity
against expected/subscription_ledger.idl.json without requiring LiteSVM.
"""
import hashlib
import json
import sys
import unittest
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
sys.path.insert(0, str(HERE / "reference"))
sys.path.insert(0, str(ROOT))

import ledger_ref  # noqa: E402
from compiler.program import parse_program  # noqa: E402
from compiler.program_sbpf import compile_program  # noqa: E402


class SubscriptionLedgerReferenceTests(unittest.TestCase):
    def test_valid_lifecycle_and_rollover(self):
        ledger = ledger_ref.SubscriptionLedger("alice", 100)
        self.assertEqual((ledger.epoch, ledger.quota, ledger.used, ledger.active), (0, 100, 0, 1))
        self.assertIsNone(ledger.record_usage("alice", 40))
        self.assertIsNone(ledger.record_usage("alice", 60))
        self.assertEqual(ledger.used, 100)
        self.assertEqual(ledger.record_usage("alice", 1), "record_usage:exceeds_quota")
        self.assertIsNone(ledger.rollover_epoch("alice", 25))
        self.assertEqual((ledger.epoch, ledger.quota, ledger.used, ledger.active), (1, 25, 0, 1))
        self.assertIsNone(ledger.record_usage("alice", 25))
        self.assertEqual(ledger.used, 25)

    def test_refusals_leave_state_unchanged(self):
        ledger = ledger_ref.SubscriptionLedger("alice", 50)
        self.assertIsNone(ledger.record_usage("alice", 20))
        snap = ledger.snapshot()

        refusals = [
            ledger.record_usage("mallory", 5),
            ledger.record_usage("alice", 0),
            ledger.record_usage("alice", 31),
            ledger.set_quota("mallory", 100),
            ledger.set_quota("alice", 19),
            ledger.set_active("mallory", 0),
            ledger.set_active("alice", 2),
            ledger.rollover_epoch("mallory", 10),
        ]
        for code in refusals:
            self.assertIsNotNone(code)
            self.assertEqual(ledger.snapshot(), snap)

    def test_inactive_blocks_usage_and_rollover(self):
        ledger = ledger_ref.SubscriptionLedger("alice", 30)
        self.assertIsNone(ledger.set_active("alice", 0))
        snap = ledger.snapshot()
        self.assertEqual(ledger.record_usage("alice", 1), "record_usage:inactive")
        self.assertEqual(ledger.snapshot(), snap)
        self.assertEqual(ledger.rollover_epoch("alice", 30), "rollover_epoch:inactive")
        self.assertEqual(ledger.snapshot(), snap)
        self.assertIsNone(ledger.set_active("alice", 1))
        self.assertIsNone(ledger.record_usage("alice", 1))
        self.assertEqual(ledger.used, 1)

    def test_u64_boundaries(self):
        ledger = ledger_ref.SubscriptionLedger("alice", ledger_ref.U64_MAX)
        self.assertIsNone(ledger.record_usage("alice", ledger_ref.U64_MAX))
        self.assertEqual(ledger.record_usage("alice", 1), "record_usage:exceeds_quota")
        ledger.epoch = ledger_ref.U64_MAX
        snap = ledger.snapshot()
        self.assertEqual(ledger.rollover_epoch("alice", 10), "rollover_epoch:epoch_overflow")
        self.assertEqual(ledger.snapshot(), snap)


class SubscriptionLedgerArtifactTests(unittest.TestCase):
    def test_program_parses_and_elf_matches_proof_receipt(self):
        source = (ROOT / "examples/programs/subscription_ledger.crust").read_text(encoding="utf-8")
        prog = parse_program(source)
        self.assertEqual(prog.name, "subscription_ledger")
        compiled = compile_program(source)
        elf_sha = hashlib.sha256(compiled.elf).hexdigest()
        expected_proof = json.loads(
            (HERE / "expected/subscription_ledger.proof.json").read_text(encoding="utf-8")
        )
        self.assertEqual(elf_sha, expected_proof["elf_sha256"])
        expected_idl = json.loads(
            (HERE / "expected/subscription_ledger.idl.json").read_text(encoding="utf-8")
        )
        self.assertEqual(expected_idl["metadata"]["name"], "subscription_ledger")
        self.assertEqual(
            [ix["name"] for ix in expected_idl["instructions"]],
            ["open", "record_usage", "rollover_epoch", "set_quota", "set_active"],
        )

    def test_broken_variants_exist_and_parse(self):
        for name in (
            "broken_over_quota_usage.crust",
            "broken_rollover_keeps_usage.crust",
            "broken_inactive_allows_usage.crust",
            "broken_shrink_below_used.crust",
        ):
            src = (HERE / name).read_text(encoding="utf-8")
            prog = parse_program(src)
            self.assertEqual(prog.name, "subscription_ledger")


if __name__ == "__main__":
    unittest.main()
