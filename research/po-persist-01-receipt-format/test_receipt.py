"""Tests for the localnet persistence receipt validator.

    python3 -m unittest -v test_receipt

The suite covers three things: every fixture produces the verdict its record
predicts, every negative control is rejected for the reason it was built for, and
the verdict itself is path-independent and deterministic.
"""

from __future__ import annotations

import contextlib
import io
import json
import pathlib
import shutil
import tempfile
import unittest

import receipt_core as core
import record_evidence
import validate_receipt

HERE = pathlib.Path(__file__).resolve().parent
FIXTURES = HERE / "fixtures"
EXPECTED = json.loads((FIXTURES / "expected.json").read_text())
BY_NAME = {entry["name"]: entry for entry in EXPECTED["fixtures"]}


def load(name):
    directory = FIXTURES / name
    receipt = json.loads((directory / "receipt.json").read_bytes().decode("utf-8"))
    return directory, receipt


class FixtureVerdicts(unittest.TestCase):
    def test_every_fixture_matches_its_recorded_expectation(self):
        for name, entry in sorted(BY_NAME.items()):
            with self.subTest(fixture=name):
                directory, receipt = load(name)
                verdict = core.validate(directory, receipt)
                self.assertEqual(verdict["verdict"], entry["expected_verdict"])
                self.assertEqual(sorted(verdict["failed_checks"]), entry["expected_failed_checks"])

    def test_accepted_receipts_pass_every_check(self):
        for name, entry in sorted(BY_NAME.items()):
            if entry["expected_verdict"] != "accept":
                continue
            with self.subTest(fixture=name):
                directory, receipt = load(name)
                counts = core.validate(directory, receipt)["counts"]
                self.assertEqual(counts["pass"], len(core.CHECK_IDS))
                self.assertEqual(counts["fail"], 0)
                self.assertEqual(counts["not_run"], 0)

    def test_simulation_is_accepted_as_a_simulation(self):
        directory, receipt = load("synthetic-simulation-transition")
        verdict = core.validate(directory, receipt)
        self.assertEqual(verdict["evidence_class"], core.CLASS_SIMULATION)
        self.assertEqual(verdict["verdict"], "accept")
        self.assertEqual(verdict["counts"]["not_applicable"], 1)

    def test_check_ids_are_complete_and_ordered(self):
        directory, receipt = load("synthetic-clean-restart")
        ids = tuple(check["id"] for check in core.validate(directory, receipt)["checks"])
        self.assertEqual(ids, core.CHECK_IDS)


class TamperControls(unittest.TestCase):
    def test_simulation_relabelled_as_persistence_is_rejected(self):
        directory, receipt = load("synthetic-simulation-transition")
        receipt["evidence_class"] = core.CLASS_PERSISTENCE
        receipt["claims"]["persisted_across_process_restart"] = True
        verdict = core.validate(directory, receipt)
        self.assertEqual(verdict["verdict"], "reject")
        self.assertIn("restart.class_requirement", verdict["failed_checks"])

    def test_tampered_post_digest_is_rejected(self):
        directory, receipt = load("synthetic-clean-restart")
        receipt["transition"]["post"]["sha256"] = "0" * 64
        verdict = core.validate(directory, receipt)
        self.assertIn("transition.post_digest", verdict["failed_checks"])

    def test_size_mismatch_is_rejected(self):
        directory, receipt = load("synthetic-clean-restart")
        receipt["transition"]["post"]["size_bytes"] += 1
        verdict = core.validate(directory, receipt)
        self.assertIn("transition.post_digest", verdict["failed_checks"])

    def test_restart_account_mismatch_is_rejected(self):
        directory, receipt = load("synthetic-clean-restart")
        receipt["restart"]["account"] = "another-account"
        verdict = core.validate(directory, receipt)
        self.assertIn("restart.byte_equality", verdict["failed_checks"])

    def test_restart_without_a_fresh_process_is_rejected(self):
        directory, receipt = load("synthetic-clean-restart")
        receipt["restart"]["process_boundary"]["fresh_process"] = False
        verdict = core.validate(directory, receipt)
        self.assertIn("restart.class_requirement", verdict["failed_checks"])

    def test_unknown_nested_field_is_rejected(self):
        directory, receipt = load("synthetic-clean-restart")
        receipt["claims"]["reviewed_by"] = "someone"
        verdict = core.validate(directory, receipt)
        self.assertIn("receipt.unknown_fields", verdict["failed_checks"])

    def test_unknown_top_level_field_is_rejected(self):
        directory, receipt = load("synthetic-clean-restart")
        receipt["notes"] = "extra"
        verdict = core.validate(directory, receipt)
        self.assertIn("receipt.unknown_fields", verdict["failed_checks"])

    def test_omitted_required_field_is_rejected(self):
        directory, receipt = load("synthetic-clean-restart")
        del receipt["restart"]["process_boundary"]
        verdict = core.validate(directory, receipt)
        self.assertIn("receipt.required_fields", verdict["failed_checks"])

    def test_deleted_not_run_key_is_rejected(self):
        directory, receipt = load("synthetic-clean-restart")
        del receipt["not_run"]["live_rpc_finality"]
        verdict = core.validate(directory, receipt)
        self.assertIn("receipt.required_fields", verdict["failed_checks"])

    def test_malformed_not_run_entry_is_rejected(self):
        directory, receipt = load("synthetic-clean-restart")
        receipt["not_run"]["live_rpc_finality"] = {"status": "not_run"}
        verdict = core.validate(directory, receipt)
        self.assertEqual(verdict["verdict"], "reject")
        self.assertTrue(
            {"receipt.field_types", "not_run.complete"} & set(verdict["failed_checks"])
        )

    def test_not_run_entry_upgraded_is_rejected(self):
        directory, receipt = load("synthetic-clean-restart")
        receipt["not_run"]["production_qualification"]["status"] = "verified"
        verdict = core.validate(directory, receipt)
        self.assertIn("not_run.no_overclaim", verdict["failed_checks"])

    def test_empty_not_run_reason_is_rejected(self):
        directory, receipt = load("synthetic-clean-restart")
        receipt["not_run"]["production_qualification"]["reason"] = "   "
        verdict = core.validate(directory, receipt)
        self.assertIn("not_run.complete", verdict["failed_checks"])

    def test_cluster_outside_localnet_is_rejected(self):
        directory, receipt = load("synthetic-clean-restart")
        receipt["fixture"]["cluster"] = "devnet"
        verdict = core.validate(directory, receipt)
        self.assertIn("fixture.cluster_localnet", verdict["failed_checks"])

    def test_non_synthetic_fixture_is_rejected(self):
        directory, receipt = load("synthetic-clean-restart")
        receipt["fixture"]["synthetic"] = False
        verdict = core.validate(directory, receipt)
        self.assertIn("fixture.synthetic_disclosed", verdict["failed_checks"])

    def test_duplicate_artifact_entry_is_rejected(self):
        directory, receipt = load("synthetic-clean-restart")
        receipt["artifacts"].append(dict(receipt["artifacts"][0]))
        verdict = core.validate(directory, receipt)
        self.assertIn("artifacts.manifest_complete", verdict["failed_checks"])


class PathControls(unittest.TestCase):
    def setUp(self):
        self.tmp = pathlib.Path(tempfile.mkdtemp(prefix="persist-fixture-"))

    def tearDown(self):
        shutil.rmtree(self.tmp, ignore_errors=True)

    def copy_fixture(self, name="synthetic-clean-restart", target="copy"):
        destination = self.tmp / target
        shutil.copytree(FIXTURES / name, destination)
        receipt = json.loads((destination / "receipt.json").read_bytes().decode("utf-8"))
        return destination, receipt

    def test_parent_traversal_is_rejected(self):
        directory, receipt = self.copy_fixture()
        receipt["genesis"]["path"] = "../genesis.bin"
        verdict = core.validate(directory, receipt)
        self.assertIn("paths.relative_only", verdict["failed_checks"])

    def test_absolute_path_is_rejected(self):
        directory, receipt = self.copy_fixture()
        receipt["genesis"]["path"] = str(directory / "genesis.bin")
        verdict = core.validate(directory, receipt)
        self.assertIn("paths.relative_only", verdict["failed_checks"])

    def test_symlink_escape_is_rejected(self):
        directory, receipt = self.copy_fixture()
        outside = self.tmp / "outside.bin"
        outside.write_bytes(b"not part of the fixture")
        link = directory / "linked.bin"
        link.symlink_to(outside)
        receipt["genesis"]["path"] = "linked.bin"
        verdict = core.validate(directory, receipt)
        self.assertIn("paths.within_fixture_root", verdict["failed_checks"])

    def test_missing_bytes_fail_closed(self):
        directory, receipt = self.copy_fixture()
        (directory / "post.bin").unlink()
        verdict = core.validate(directory, receipt)
        self.assertEqual(verdict["verdict"], "reject")
        self.assertIn("transition.post_digest", verdict["failed_checks"])

    def test_verdict_is_path_independent(self):
        original = load("synthetic-clean-restart")
        first = json.dumps(core.validate(*original), sort_keys=True)
        directory, receipt = self.copy_fixture(target="elsewhere-with-a-longer-name")
        second = json.dumps(core.validate(directory, receipt), sort_keys=True)
        self.assertEqual(first, second)

    def test_verdict_is_deterministic(self):
        original = load("synthetic-clean-restart")
        first = json.dumps(core.validate(*original), sort_keys=True)
        second = json.dumps(core.validate(*original), sort_keys=True)
        self.assertEqual(first, second)


class Primitives(unittest.TestCase):
    def test_base58_leading_zeros(self):
        self.assertEqual(core.b58encode(b"\x00\x00\x01"), "112")
        self.assertEqual(core.b58encode(b"\x00"), "1")
        self.assertEqual(core.b58encode(b""), "")

    def test_canonical_json_is_order_independent(self):
        self.assertEqual(
            core.canonical_json({"b": 1, "a": [2, 3]}),
            core.canonical_json({"a": [2, 3], "b": 1}),
        )

    def test_sha256_matches_hashlib(self):
        import hashlib

        self.assertEqual(core.sha256_hex(b"crust"), hashlib.sha256(b"crust").hexdigest())

    def test_resolve_relative_rejects_traversal(self):
        with self.assertRaises(core.PathError):
            core.resolve_relative(HERE, "a/../../b")
        with self.assertRaises(core.PathError):
            core.resolve_relative(HERE, "/etc/passwd")

    def test_receipt_has_no_network_or_process_imports(self):
        source = (HERE / "receipt_core.py").read_text()
        for module in ("socket", "urllib", "http.client", "subprocess", "requests"):
            self.assertNotIn("import %s" % module, source)

    def test_modules_are_stdlib_only(self):
        self.assertTrue(record_evidence.stdlib_only())


class CommandLine(unittest.TestCase):
    def run_cli(self, *argv):
        buffer = io.StringIO()
        with contextlib.redirect_stdout(buffer):
            code = validate_receipt.main(list(argv))
        return code, buffer.getvalue()

    def test_accept_exits_zero(self):
        code, output = self.run_cli(str(FIXTURES / "synthetic-clean-restart"))
        self.assertEqual(code, 0)
        self.assertIn("ACCEPT", output)

    def test_reject_exits_one(self):
        code, output = self.run_cli(str(FIXTURES / "synthetic-torn-restart"))
        self.assertEqual(code, 1)
        self.assertIn("REJECT", output)
        self.assertIn("restart.byte_equality", output)

    def test_json_mode_is_parseable(self):
        code, output = self.run_cli(str(FIXTURES / "synthetic-clean-restart"), "--json")
        self.assertEqual(code, 0)
        payload = json.loads(output)
        self.assertEqual(payload["verdict"], "accept")
        self.assertEqual(payload["counts"]["checks"], len(core.CHECK_IDS))

    def test_quiet_mode_prints_nothing(self):
        code, output = self.run_cli(str(FIXTURES / "synthetic-clean-restart"), "--quiet")
        self.assertEqual(code, 0)
        self.assertEqual(output, "")

    def test_malformed_json_receipt_stops_with_a_message(self):
        directory = pathlib.Path(tempfile.mkdtemp(prefix="persist-bad-json-"))
        try:
            (directory / "receipt.json").write_bytes(b"{ not json")
            with self.assertRaises(SystemExit) as caught:
                validate_receipt.main([str(directory)])
            self.assertIn("not valid JSON", str(caught.exception))
        finally:
            shutil.rmtree(directory, ignore_errors=True)

    def test_missing_receipt_stops_with_a_message(self):
        with self.assertRaises(SystemExit) as caught:
            validate_receipt.main([str(FIXTURES / "does-not-exist")])
        self.assertIn("receipt not found", str(caught.exception))


if __name__ == "__main__":
    unittest.main()
