"""Proof Studio and Stack panel: real entrypoint tests on a local isolated Studio."""
import http.client
import json
import threading
import unittest
from http.server import ThreadingHTTPServer
from pathlib import Path
from unittest.mock import patch

from studio import proof_studio, stack_status
from studio.__main__ import LocalHandler

ROOT = Path(__file__).resolve().parents[1]
PIGGY = (ROOT / "examples/programs/piggy_bank.crust").read_text(encoding="utf-8")


class ProofStudioTests(unittest.TestCase):
    def test_starters_are_real_committed_programs(self):
        rows = proof_studio.starters()["starters"]
        self.assertGreaterEqual(len(rows), 5)
        for row in rows:
            self.assertEqual(row["source"], (ROOT / row["file"]).read_text(encoding="utf-8"))
            self.assertTrue(row["source"].lstrip().startswith(("//", "program")))

    def test_piggy_bank_full_workflow(self):
        r = proof_studio.run(PIGGY)
        self.assertEqual(r["status"], "verified")
        stages = {s["stage"]: s["status"] for s in r["stages"]}
        self.assertEqual(stages["compile"], "verified")
        self.assertEqual(stages["z3_proof"], "verified")
        self.assertEqual(stages["lean"], "not_run")
        self.assertEqual(stages["reference"], "verified")
        self.assertEqual(r["reference"]["agree"], r["reference"]["cases"])
        self.assertEqual(r["artifact"]["sha256"], "8bd723dd56f475d969f7451ec06b06fdb3d383eddee01b564823468ef936e705")
        self.assertTrue(r["artifact"]["idl"]["instructions"])
        self.assertFalse(r["self_certified"])

    def test_broken_rule_is_failed_with_counterexample(self):
        r = proof_studio.run(PIGGY.replace("    require piggy.saved + amount <= piggy.cap;\n", ""))
        self.assertEqual(r["status"], "failed")
        broken = [x for x in r["proof"]["rules"] if x["status"] != "proved"]
        self.assertTrue(broken and "example" in broken[0])

    def test_syntax_error_is_refused_with_line(self):
        r = proof_studio.run(PIGGY.replace("saved: u64", "saved u64"))
        self.assertEqual(r["status"], "refused")
        self.assertEqual(r["error"]["line"], 6)
        self.assertNotIn("receipt", r)

    def test_non_program_is_refused(self):
        self.assertEqual(proof_studio.run("fn f() -> u64 { 1 }\n")["status"], "refused")

    def test_source_limits(self):
        for bad in ("", "x" * 16385, 5, None):
            with self.assertRaises(ValueError):
                proof_studio.run(bad)

    def test_lean_runs_for_once_rule(self):
        r = proof_studio.run((ROOT / "examples/programs/key_vault.crust").read_text(encoding="utf-8"))
        self.assertIn(r["lean"]["status"], ("verified", "unknown"))
        if r["lean"]["status"] == "verified":
            self.assertTrue(r["lean"]["lean_version"].startswith("Lean (version 4.36.0,"))

    def test_lean_missing_is_unknown_not_verified(self):
        receipt = {"rules": [{"rule": "once epoch per vault", "instruction": "rotate", "status": "proved"}]}
        with patch.object(proof_studio.shutil, "which", return_value=None):
            self.assertEqual(proof_studio._lean_once(receipt)["status"], "unknown")

    def test_edited_piggy_does_not_borrow_fixture(self):
        r = proof_studio.run(PIGGY + "\n// edited\n")
        self.assertEqual(r["reference"]["status"], "not_run")

    def test_receipt_round_trip_and_tamper(self):
        rec = proof_studio.run(PIGGY)["receipt"]
        self.assertEqual(rec["schema"], "crust/proof-studio-receipt/v1")
        self.assertTrue(proof_studio.check_receipt(rec)["holds"])
        for key, value in (("artifact_bytes", 1), ("source", PIGGY + "\n"), ("receipt_sha256", "0" * 64)):
            bad = dict(rec, **{key: value})
            out = proof_studio.check_receipt(bad)
            self.assertFalse(out["holds"], key)
            self.assertEqual(out["status"], "refused")
        forged = dict(rec, verdicts=dict(rec["verdicts"], z3_proof="verified"), artifact_sha256="f" * 64)
        self.assertFalse(proof_studio.check_receipt(forged)["holds"])
        with self.assertRaises(ValueError):
            proof_studio.check_receipt({"schema": "other"})


def fake(responses):
    def getter(url):
        if url not in stack_status.ALLOWLIST:
            raise ValueError("not allowlisted")
        item = responses.get(url)
        if isinstance(item, Exception):
            raise item
        return item
    return getter


class StackTests(unittest.TestCase):
    def setUp(self):
        stack_status._CACHE.clear()
        stack_status._CALLS.clear()

    def status(self, observed_at, state="open"):
        return {"schema": "crust/stack-status/v1", "stale_after_seconds": 60,
                "market": {"state": state, "observed_at": observed_at, "network": "devnet",
                           "price_in_force": {"value": "60000000", "decimals": 6}}}

    def test_fresh_reading_is_shown(self):
        import time
        out = stack_status.oracle(fake({stack_status.STACK_STATUS_URL: (200, json.dumps(self.status(time.time())).encode())}))
        self.assertEqual(out["state"], "open")
        self.assertEqual(out["price"]["value"], "60000000")

    def test_stale_reading_is_unknown_and_price_hidden(self):
        import time
        out = stack_status.oracle(fake({stack_status.STACK_STATUS_URL: (200, json.dumps(self.status(time.time() - 3600)).encode())}))
        self.assertEqual(out["state"], "unknown")
        self.assertIsNone(out["price"])

    def test_unreachable_is_unknown_without_price(self):
        out = stack_status.oracle(fake({stack_status.STACK_STATUS_URL: OSError("down")}))
        self.assertEqual(out["state"], "unknown")
        self.assertNotIn("price", out)

    def test_wrong_schema_is_unknown(self):
        out = stack_status.oracle(fake({stack_status.STACK_STATUS_URL: (200, b'{"schema": "x"}')}))
        self.assertEqual(out["state"], "unknown")

    def test_caller_cannot_choose_url(self):
        with self.assertRaises(ValueError):
            stack_status._http("https://example.com/")
        with self.assertRaises(ValueError):
            stack_status._http("http://127.0.0.1/")

    def test_observer_degraded_is_honest(self):
        out = stack_status.observer(fake({
            stack_status.OBSERVER_STATUS_URL: (200, b'{"healthy": false, "last_error": "getSlot: HTTP 402"}'),
            stack_status.OBSERVER_HEALTH_URL: (503, b"stale")}))
        self.assertEqual(out["state"], "degraded")
        self.assertEqual(out["trust_model"], "rpc_observer_not_independent_consensus")

    def test_contributors_fallback_is_labelled_snapshot(self):
        out = stack_status.contributors(fake({stack_status.CONTRIBUTORS_URL: OSError("down")}))
        self.assertIn(out["state"], ("repository_snapshot", "unknown"))


class HttpTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.server = ThreadingHTTPServer(("127.0.0.1", 0), LocalHandler)
        cls.worker = threading.Thread(target=cls.server.serve_forever, daemon=True)
        cls.worker.start()
        cls.port = cls.server.server_port

    @classmethod
    def tearDownClass(cls):
        cls.server.shutdown()
        cls.worker.join()
        cls.server.server_close()

    def req(self, method, path, body=None, origin=True, host=None, raw=None):
        conn = http.client.HTTPConnection("127.0.0.1", self.port, timeout=90)
        headers = {"Host": host or f"127.0.0.1:{self.port}"}
        if origin:
            headers["Origin"] = f"http://127.0.0.1:{self.port}"
        data = raw if raw is not None else (json.dumps(body) if body is not None else None)
        if data is not None:
            headers["Content-Type"] = "application/json"
        conn.request(method, path, data, headers)
        r = conn.getresponse()
        payload = r.read()
        conn.close()
        return r.status, payload

    def test_page_and_assets(self):
        s, body = self.req("GET", "/")
        self.assertEqual(s, 200)
        self.assertIn(b'data-section="proof"', body)
        self.assertIn(b'data-section="stack"', body)
        for asset in ("/proof_studio.js", "/proof_studio.css"):
            self.assertEqual(self.req("GET", asset)[0], 200)

    def test_starters_and_stack(self):
        self.assertEqual(self.req("GET", "/api/proof-studio/starters")[0], 200)
        s, body = self.req("GET", "/api/stack")
        self.assertEqual(s, 200)
        self.assertEqual(len(json.loads(body)["cards"]), 8)

    def test_run_and_receipt(self):
        s, body = self.req("POST", "/api/proof-studio/run", {"source": PIGGY})
        self.assertEqual(s, 200)
        rec = json.loads(body)["receipt"]
        s, body = self.req("POST", "/api/proof-studio/check-receipt", {"receipt": rec})
        self.assertTrue(json.loads(body)["holds"])

    def test_malformed_and_extra_fields(self):
        self.assertEqual(self.req("POST", "/api/proof-studio/run", {"source": PIGGY, "url": "http://169.254.169.254/"})[0], 422)
        self.assertEqual(self.req("POST", "/api/proof-studio/run", raw=b"{not json")[0], 422)
        self.assertEqual(self.req("POST", "/api/proof-studio/run", {"source": 7})[0], 422)
        self.assertEqual(self.req("POST", "/api/proof-studio/check-receipt", {"receipt": []})[0], 422)

    def test_cross_origin_and_foreign_host_refused(self):
        self.assertEqual(self.req("POST", "/api/proof-studio/run", {"source": PIGGY}, origin=False)[0], 403)
        self.assertEqual(self.req("GET", "/api/stack", host="evil.example")[0], 403)

    def test_existing_build_path_still_works(self):
        s, body = self.req("POST", "/api/prove-program", {"source": PIGGY})
        self.assertEqual(s, 200)
        self.assertEqual(json.loads(body)["evidence"]["proof"]["status"], "proved")


if __name__ == "__main__":
    unittest.main()
