"""M2 Studio Factory Workspace Preview tests on a real local isolated Studio server."""
import copy
import http.client
import json
import threading
import unittest
from http.server import ThreadingHTTPServer
from pathlib import Path

from studio import factory_workspace
from studio.__main__ import LocalHandler

ROOT = Path(__file__).resolve().parents[1]
REF_RECEIPT = json.loads((ROOT / "research/software-factory/receipt.json").read_text(encoding="utf-8"))


class FactoryWorkspaceTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.srv = ThreadingHTTPServer(("127.0.0.1", 0), LocalHandler)
        cls.port = cls.srv.server_address[1]
        cls.thread = threading.Thread(target=cls.srv.serve_forever, daemon=True)
        cls.thread.start()

    @classmethod
    def tearDownClass(cls):
        cls.srv.shutdown()
        cls.srv.server_close()

    def _get(self, path: str):
        conn = http.client.HTTPConnection("127.0.0.1", self.port, timeout=10)
        conn.request("GET", path)
        resp = conn.getresponse()
        body = resp.read().decode("utf-8")
        conn.close()
        return resp.status, body

    def _post(self, path: str, payload: dict):
        conn = http.client.HTTPConnection("127.0.0.1", self.port, timeout=10)
        conn.request("POST", path, body=json.dumps(payload), headers={"Content-Type": "application/json", "Origin": f"http://127.0.0.1:{self.port}", "Host": f"127.0.0.1:{self.port}"})
        resp = conn.getresponse()
        body = resp.read().decode("utf-8")
        conn.close()
        return resp.status, json.loads(body)

    def test_static_assets_and_html_section_served(self):
        for path in ("/", "/factory_workspace.js", "/factory_workspace.css"):
            status, body = self._get(path)
            self.assertEqual(status, 200, path)
            self.assertTrue(len(body) > 50)
        _, html = self._get("/")
        self.assertIn("section-factory", html)
        self.assertIn("factory_workspace.js", html)

    def test_overview_reports_valid_receipt_disabled_controls_and_cross_arch_parity(self):
        status, raw = self._get("/api/factory/overview")
        self.assertEqual(status, 200)
        data = json.loads(raw)
        self.assertEqual(data["schema"], "crust/studio-factory-overview/v1")
        self.assertTrue(data["read_only"])
        self.assertFalse(data["controls"]["mainnet_deploy_enabled"])
        self.assertFalse(data["controls"]["devnet_deploy_enabled"])
        self.assertFalse(data["controls"]["wallet_signing_enabled"])
        self.assertFalse(data["controls"]["public_voting_enabled"])
        self.assertTrue(data["reference_passport"]["valid"])
        self.assertEqual(
            data["cross_architecture_parity"]["linux_x86_64_locally_reproduced"]["elf_sha256"],
            "2afa17716abdbae65e11837737a7a600998a3e5eb9177a9b37d283e5fcdcb02a",
        )
        self.assertEqual(
            data["cross_architecture_parity"]["macos_arm64_owner_reported"]["verifier_id"],
            "verifier-mac-arm64",
        )

    def test_verify_receipt_accepts_valid_and_rejects_tampered_or_unisolated(self):
        status, ok_res = self._post("/api/factory/verify-receipt", {"receipt": REF_RECEIPT})
        self.assertEqual(status, 200)
        self.assertTrue(ok_res["ok"])
        self.assertEqual(ok_res["mode"], "offline_schema_and_digest_check_only")

        # Tampered digest fails closed
        tampered = copy.deepcopy(REF_RECEIPT)
        tampered["job_id"] = "tampered"
        _, bad1 = self._post("/api/factory/verify-receipt", {"receipt": tampered})
        self.assertFalse(bad1["ok"])

        # Unisolated RELEASE_CANDIDATE fails closed
        uniso = copy.deepcopy(REF_RECEIPT)
        uniso["environment_evidence"]["network_isolation"]["enforced"] = False
        _, bad2 = self._post("/api/factory/verify-receipt", {"receipt": uniso})
        self.assertFalse(bad2["ok"])
        self.assertIn("network_isolation.enforced=true", bad2["error"])


if __name__ == "__main__":
    unittest.main()
