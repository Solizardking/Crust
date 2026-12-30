"""P5 read-only stack tools and local OAuth/401 behavior on an isolated server."""
import http.client
import json
import threading
import time
import unittest
from http.server import ThreadingHTTPServer
from pathlib import Path
from unittest.mock import patch

import jwt
from cryptography.hazmat.primitives.asymmetric import rsa

from studio import mcp_oauth, stack_mcp, toolchain
from studio.__main__ import LocalHandler

ROOT = Path(__file__).resolve().parents[1]
PIGGY = (ROOT / "examples/programs/piggy_bank.crust").read_text(encoding="utf-8")
NEW = ("crust_amm_quote_preview", "crust_amm_evidence", "crust_proof_receipt", "crust_lean_check_receipt",
       "crust_agent_kit")


def status_body(observed, state="open"):
    return json.dumps({"schema": "crust/stack-status/v1", "stale_after_seconds": 60,
                       "market": {"state": state, "observed_at": observed, "network": "devnet",
                                  "price_in_force": {"value": "60000000", "decimals": 6}},
                       "limits": []}).encode()


class ToolTests(unittest.TestCase):
    def setUp(self):
        stack_mcp._CACHE.clear()
        stack_mcp._CALLS.clear()

    def test_new_tools_registered_readonly_strict(self):
        by_name = {t["name"]: t for t in toolchain.TOOLS}
        for name in NEW:
            self.assertIn(name, by_name)
            self.assertIs(by_name[name]["annotations"]["readOnlyHint"], True)
            self.assertIs(by_name[name]["inputSchema"]["additionalProperties"], False)

    def test_oracle_fresh_stale_unreachable(self):
        fresh = stack_mcp.oracle_status(lambda u: (200, status_body(time.time())))
        self.assertEqual(fresh["state"], "open")
        self.assertEqual(fresh["price"]["value"], "60000000")
        stack_mcp._CACHE.clear()
        stale = stack_mcp.oracle_status(lambda u: (200, status_body(time.time() - 7200)))
        self.assertEqual(stale["state"], "unknown")
        self.assertIsNone(stale["price"])
        stack_mcp._CACHE.clear()

        def down(u):
            raise OSError("down")
        gone = stack_mcp.oracle_status(down)
        self.assertEqual(gone["state"], "unknown")
        self.assertIsNone(gone["price"])

    def test_oracle_redirect_or_wrong_schema_unknown(self):
        out = stack_mcp.oracle_status(lambda u: (302, b""))
        self.assertEqual(out["state"], "unknown")
        stack_mcp._CACHE.clear()
        out = stack_mcp.oracle_status(lambda u: (200, b'{"schema":"other"}'))
        self.assertEqual(out["state"], "unknown")

    def test_oracle_oversized_unknown(self):
        big = b'{"schema":"crust/stack-status/v1","pad":"' + b"a" * (stack_mcp.MAX_BYTES + 10) + b'"}'
        out = stack_mcp.oracle_status(lambda u: (200, big))
        self.assertEqual(out["state"], "unknown")

    def test_allowlist(self):
        for url in ("https://example.com/", "http://127.0.0.1:80/", "file:///etc/passwd",
                    stack_mcp.STACK_STATUS_URL + "?x=1"):
            with self.assertRaises(ValueError):
                stack_mcp.fetch(url)
            with self.assertRaises(ValueError):
                stack_mcp._http(url)

    def test_validator_scope(self):
        out = stack_mcp.validator_capabilities(lambda u: (503, b""))
        self.assertEqual((out["syscalls_supported"], out["syscalls_total"]), (23, 44))
        self.assertEqual(out["scoped_block_replay"]["same"], 168)
        self.assertFalse(out["scoped_block_replay"]["whole_bank_hash_computed"])
        self.assertEqual(out["voting_status"], "NO-GO")

    def test_amm_quote_and_refusals(self):
        base = {"reserve_x": "1000000", "reserve_y": "1000000", "amount_in": "1000", "direction": "x_for_y"}
        q = toolchain.call_tool("crust_amm_quote_preview", dict(base))
        self.assertEqual(q["status"], "quoted")
        self.assertEqual(q["amount_out"], "996")
        self.assertFalse(q["execution"])
        r = toolchain.call_tool("crust_amm_quote_preview", dict(base, amount_in="0"))
        self.assertEqual(r["status"], "refused")
        s = toolchain.call_tool("crust_amm_quote_preview", dict(base, min_out="5000"))
        self.assertEqual(s["status"], "refused")
        for bad in ({"reserve_x": 1000000}, {"reserve_x": "18446744073709551616"}, {"reserve_x": "01"},
                    {"reserve_x": "-1"}, {"direction": "z"}, {"url": "https://x"}):
            args = dict(base)
            args.update(bad)
            with self.assertRaises(ValueError):
                toolchain.call_tool("crust_amm_quote_preview", args)

    def test_proof_receipt_verified_and_tampered(self):
        from studio import sandbox
        rec = sandbox.run("prove", PIGGY)["receipt"]
        ok = toolchain.call_tool("crust_proof_receipt", {"receipt": rec, "source": PIGGY})
        self.assertEqual(ok["status"], "verified")
        bad = toolchain.call_tool("crust_proof_receipt", {"receipt": dict(rec, elf_sha256="0" * 64), "source": PIGGY})
        self.assertEqual(bad["status"], "refused")
        other = toolchain.call_tool("crust_proof_receipt", {"receipt": {"schema": "x"}, "source": PIGGY})
        self.assertEqual(other["status"], "refused")

    def test_lean_pinned_only(self):
        out = toolchain.call_tool("crust_lean_check_receipt", {"target": "once"})
        self.assertIn(out["status"], ("verified", "unknown"))
        with self.assertRaises(ValueError):
            toolchain.call_tool("crust_lean_check_receipt", {"target": "../../etc/passwd"})
        with self.assertRaises(ValueError):
            toolchain.call_tool("crust_lean_check_receipt", {"target": "once", "code": "x"})
        with patch.object(stack_mcp.shutil, "which", return_value=None):
            self.assertEqual(stack_mcp.lean_check_receipt({"target": "once"})["status"], "unknown")

    def test_agent_kit_hashes(self):
        out = toolchain.call_tool("crust_agent_kit", {})
        self.assertTrue(all(f["sha256"] for f in out["files"]))

    def test_docs_mirrors_identical(self):
        self.assertEqual((ROOT / "SKILL.md").read_bytes(), (ROOT / "site/SKILL.md").read_bytes())
        text = (ROOT / "SKILL.md").read_text(encoding="utf-8")
        for name in NEW:
            self.assertIn("`" + name + "`", text)


class AuthTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.key = rsa.generate_private_key(public_exponent=65537, key_size=2048)
        cls.check = patch.object(mcp_oauth, "_key_for", return_value=cls.key.public_key())
        cls.check.start()
        cls.server = ThreadingHTTPServer(("127.0.0.1", 0), LocalHandler)
        cls.server.public_mode = True
        cls.worker = threading.Thread(target=cls.server.serve_forever, daemon=True)
        cls.worker.start()

    @classmethod
    def tearDownClass(cls):
        cls.server.shutdown()
        cls.worker.join()
        cls.server.server_close()
        cls.check.stop()

    def token(self, **overrides):
        claims = dict(iss=mcp_oauth.ISSUER, aud=mcp_oauth.RESOURCE, sub='synthetic-user', exp=int(time.time()) + 300)
        claims.update(overrides)
        return jwt.encode(claims, self.key, algorithm="RS256", headers={"typ": "at+jwt", "kid": "synthetic-key"})

    def request(self, method="POST", path="/mcp", token=None, body=None, host="crust.trade", raw=None):
        h = {"Host": host, "Content-Type": "application/json"}
        if token is not None:
            h["Authorization"] = "Bearer " + token
        data = raw if raw is not None else (json.dumps(body) if body is not None else None)
        conn = http.client.HTTPConnection("127.0.0.1", self.server.server_port, timeout=90)
        conn.request(method, path, data, h)
        r = conn.getresponse()
        payload = r.read()
        conn.close()
        try:
            parsed = json.loads(payload) if payload else None
        except ValueError:
            parsed = payload
        return r.status, parsed, r.headers

    def rpc(self, method, params=None):
        return {"jsonrpc": "2.0", "id": 1, "method": method, "params": params or {}}

    def test_missing_token_401_challenge(self):
        s, body, h = self.request(body=self.rpc("tools/list"))
        self.assertEqual(s, 401)
        self.assertIn("resource_metadata=", h["WWW-Authenticate"])

    def test_get_mcp_unauthenticated_401_and_metadata_public(self):
        s, _, h = self.request("GET", "/mcp")
        self.assertEqual(s, 401)
        s, meta, _ = self.request("GET", mcp_oauth.METADATA_PATH)
        self.assertEqual(s, 200)
        self.assertEqual(meta["resource"], "https://crust.trade/mcp")

    def test_get_with_valid_token_is_405_not_a_tool_call(self):
        s, _, h = self.request("GET", "/mcp", token=self.token())
        self.assertEqual(s, 405)
        self.assertEqual(h["Allow"], "POST")

    def test_valid_token_initialize_list_call(self):
        t = self.token()
        s, body, _ = self.request(token=t, body=self.rpc("initialize", {"protocolVersion": "2025-06-18"}))
        self.assertEqual(s, 200)
        s, body, _ = self.request(token=t, body=self.rpc("tools/list"))
        names = {x["name"] for x in body["result"]["tools"]}
        self.assertTrue(set(NEW) <= names)
        s, body, _ = self.request(token=t, body=self.rpc("tools/call", {"name": "crust_validator_capabilities", "arguments": {}}))
        self.assertEqual(s, 200)
        self.assertEqual(body["result"]["structuredContent"]["syscalls_supported"], 23)
        s, body, _ = self.request(token=t, body=self.rpc("tools/call", {"name": "crust_amm_quote_preview", "arguments": {
            "reserve_x": "1000000", "reserve_y": "1000000", "amount_in": "1000", "direction": "x_for_y"}}))
        self.assertEqual(body["result"]["structuredContent"]["amount_out"], "996")

    def test_expired_wrong_audience_wrong_issuer_rejected(self):
        for tok in (self.token(exp=int(time.time()) - 10), self.token(aud='https://other.example/mcp'),
                    self.token(iss='https://evil.example'), 'not.a.jwt', 'opaque'):
            s, body, h = self.request(token=tok, body=self.rpc("tools/list"))
            self.assertEqual(s, 401, tok[:12])
            self.assertNotIn(tok, json.dumps(body))

    def test_new_tools_are_read_only_in_listing(self):
        listed = self.request(token=self.token(), body=self.rpc("tools/list"))[1]["result"]["tools"]
        seen = 0
        for tool in listed:
            if tool['name'] in NEW:
                seen += 1
                self.assertTrue(tool['annotations']['readOnlyHint'])
        self.assertEqual(seen, len(NEW))

    def test_wrong_host_rejected(self):
        s, _, _ = self.request(token=self.token(), body=self.rpc("tools/list"), host="evil.example")
        self.assertEqual(s, 421)

    def test_malformed_extra_argument_and_oversized(self):
        s, _, _ = self.request(token=self.token(), raw=b"{bad json")
        self.assertIn(s, (400, 422))
        s, body, _ = self.request(token=self.token(), body=self.rpc("tools/call", {"name": "crust_amm_quote_preview",
                                  "arguments": {"reserve_x": "1", "reserve_y": "1", "amount_in": "1",
                                                "direction": "x_for_y", "url": "http://169.254.169.254/"}}))
        self.assertTrue("error" in body or body.get("result", {}).get("isError"))
        s, _, _ = self.request(token=self.token(), raw=b" " * 600000)
        self.assertEqual(s, 413)

    def test_other_methods_rejected(self):
        for m in ("PUT", "DELETE"):
            s, _, _ = self.request(m, "/mcp", token=self.token())
            self.assertEqual(s, 405)


if __name__ == "__main__":
    unittest.main()
