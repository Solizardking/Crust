"""Exercise the actual MCP dispatch and fixed public GET routes, offline."""
import hashlib
import json
import unittest
from unittest.mock import patch

from studio import hub, toolchain, verification_mcp as v


def rpc(name=None, args=None):
    request = {"jsonrpc": "2.0", "id": 1, "method": "tools/list"}
    if name:
        request.update(method="tools/call", params={"name": name, "arguments": args or {}})
    status, out = hub.mcp_handle(request, client="verification-test")
    assert status == 200, out
    return out["result"]


class VerificationTests(unittest.TestCase):
    def test_discovery_and_annotations(self):
        names = {t["name"]: t for t in rpc()["tools"]}
        for key in toolchain.VERIFICATION_TOOLS:
            self.assertIn(key, names)
            self.assertTrue(names[key]["annotations"]["readOnlyHint"])
            self.assertFalse(names[key]["inputSchema"]["additionalProperties"])
        self.assertIn("crust_amm_build", names)
        self.assertIn("crust_market_overview", names)
        self.assertIn("crust_perps_evidence", toolchain.METERED)

    def test_catalog_fixed_paths_and_hashes(self):
        rows = rpc("crust_verification_catalog")["structuredContent"]["artifacts"]
        self.assertEqual(len(rows), len(v.ARTIFACTS))
        for row in rows:
            self.assertEqual(row["state"], "repository_artifact", row)
            self.assertEqual(row["sha256"], hashlib.sha256((v.ROOT / row["path"]).read_bytes()).hexdigest())
            self.assertFalse(row["checked_proof"])
        result = rpc("crust_verification_catalog", {"component": "amm"})["structuredContent"]
        self.assertEqual({a["id"] for a in result["artifacts"]}, {"amm-pool", "amm-research"})
        self.assertFalse(result["proof_executed"])

    def test_digest_mismatch_and_unknown(self):
        row = v.artifact("program-proofs")
        args = {"artifact_id": row["id"], "sha256": row["sha256"]}
        get = lambda: rpc("crust_artifact_integrity", args)["structuredContent"]
        self.assertEqual(get()["status"], "digest_match")
        self.assertFalse(get()["proof_executed"])
        args["sha256"] = "0" * 64
        self.assertEqual(get()["status"], "digest_mismatch")
        with patch.object(v, "ROOT", v.ROOT / "missing"):
            self.assertEqual(get()["status"], "unknown")

    def test_exact_elf_lookup(self):
        digest = "959e16ff326b1839d9f472c0848b04f34a4b0fc4d88ba6a03fd5f5bc1d38678a"
        matches = rpc("crust_program_proof_lookup", {"elf_sha256": digest})["structuredContent"]
        self.assertEqual(matches["status"], "recorded_matches")
        self.assertFalse(matches["proof_executed"])
        self.assertEqual(matches["matches"][0]["program"], "counter")
        self.assertTrue(matches["matches"][0]["limits"])
        self.assertEqual(rpc("crust_program_proof_lookup", {"elf_sha256": "0"*64})["structuredContent"]["status"], "no_recorded_match")
        with patch.object(v, "ROOT", v.ROOT / "missing"):
            self.assertEqual(rpc("crust_program_proof_lookup", {"elf_sha256": digest})["structuredContent"]["status"], "unknown")

    def test_refuse_bad_arguments(self):
        for tool, args in [
            ("crust_verification_catalog", {"component": None}),
            ("crust_verification_catalog", {"component": "../"}),
            ("crust_verification_catalog", {"url": "https://example.com"}),
            ("crust_artifact_integrity", {"artifact_id": "../../etc/passwd", "sha256": "a"*64}),
            ("crust_artifact_integrity", {"artifact_id": "program-proofs", "sha256": "bad"}),
            ("crust_program_proof_lookup", {"elf_sha256": 22}),
            ("crust_verification_workflow", {"source": "arbitrary code"}),
        ]:
            self.assertTrue(rpc(tool, args)["isError"], (tool, args))

    def test_perps_never_promotes_unknown(self):
        stub = {"checked_at": "2026-12-31T00:00:00Z", "markets": {
            "percolator": {"status": "unknown", "price": None},
            "external_perps": {"status": "unknown", "market": None, "comparison_only": True}}}
        with patch("studio.market_overview.status", return_value=stub):
            result = rpc("crust_perps_evidence")["structuredContent"]
        self.assertIsNone(result["market"]["price"])
        self.assertTrue(result["external_comparison"]["comparison_only"])
        self.assertFalse(result["mainnet_ready"])

    def test_workflow_and_stack_are_discovery_only(self):
        with patch("studio.sandbox.run", side_effect=AssertionError("must not run")):
            workflow = rpc("crust_verification_workflow")["structuredContent"]
            stack = rpc("crust_stack_evidence")["structuredContent"]
        self.assertFalse(workflow["proof_executed"])
        self.assertFalse(stack["mainnet_ready"])
        self.assertEqual(workflow["status"], "local_reproduction_required")
        self.assertIn("--require-proved", workflow["profiles"][1]["command"])
        self.assertIn("scoped_replay_voting_no_go", [x["mode"] for x in stack["components"]])
