"""python3 -B -m unittest -v test_service"""
import json
import os
from pathlib import Path
import shutil
import socket
import tempfile
import threading
import unittest
from unittest import mock

import app
import build_manifest
import evidence
from evidence import Refused, Store

HERE = Path(__file__).resolve().parent
JSON = {"Content-Type": "application/json"}


def message(method, params=None, ident=1):
    return {"jsonrpc": "2.0", "id": ident, "method": method, **({} if params is None else {"params": params})}


class Copy(unittest.TestCase):
    """Each test may change its own copy of the evidence."""

    def setUp(self):
        t = tempfile.TemporaryDirectory()
        self.addCleanup(t.cleanup)
        self.root = Path(t.name).resolve() / "pom"
        shutil.copytree(HERE, self.root, ignore=shutil.ignore_patterns("__pycache__"))
        self.store = Store(self.root)

    def repin(self):
        """What a careful forger does: record the changed files in the manifest, and pin that manifest."""
        m = json.loads((self.root / "MANIFEST.json").read_text())
        for name in m["files"]:
            raw = (self.root / name).read_bytes()
            m["files"][name] = {"bytes": len(raw), "sha256": evidence.digest(raw)}
        raw = evidence.canonical(m)
        (self.root / "MANIFEST.json").write_bytes(raw)
        return Store(self.root, evidence.digest(raw))

    def edit(self, change, name="evidence/m0/agent_budget.proof.json"):
        p = self.root / name
        r = json.loads(p.read_text())
        change(r)
        p.write_text(json.dumps(r, indent=2))


class Evidence(Copy):
    def test_recorded_numbers(self):
        c = self.store.catalog()
        self.assertEqual([(p["program"], p["recorded_pass"], p["declared_rules"], p["elf_bytes"]) for p in c["programs"]],
                         [("agent_budget", 9, 9, 1744), ("launch_curve", 35, 35, 17048), ("token_escrow", 8, 8, 9880)])
        self.assertEqual(sum(len(p["broken_versions"]) for p in c["programs"]), 4)
        self.assertTrue(all(p["broken_versions"] for p in c["programs"]))
        self.assertEqual((c["participants_independently_verified"], c["mainnet_ready"], c["manifest_signature"]), (0, False, None))

    def test_nothing_unrun_is_shown_as_checked(self):
        for p in self.store.catalog()["programs"]:
            with self.subTest(p["program"]):
                self.assertEqual({k: v["status"] for k, v in p["checks"].items()}, {
                    "compiled_rules": "COMPILED_RULES_CHECKED",
                    "lean_model": "MODEL_KERNEL_CHECKED" if p["program"] == "agent_budget" else "UNKNOWN",
                    "virtual_machine": "UNKNOWN", "independent_person": "UNKNOWN", "deployed_bytes": "UNKNOWN"})
                self.assertTrue(all(v["status"] in evidence.STATUSES and v["scope"] for v in p["checks"].values()))

    def test_gaps_are_shown_as_gaps(self):
        gaps = [g for p in self.store.catalog()["programs"] for g in p["rule_gaps"]]
        self.assertEqual({g["name"] for g in gaps}, {"agent_budget-any_signer", "token_escrow-any_buyer"})
        self.assertTrue(all(g["recorded_pass"] == g["declared_rules"] and "no declared rule" in g["meaning"] for g in gaps))

    def test_the_failing_programs_have_no_elf_here(self):
        names = {p.name for p in (HERE / "evidence").rglob("*.so")}
        self.assertEqual(names, {"agent_budget.so", "token_escrow.so", "launch_curve.so"})

    def test_lean_record_says_what_it_shows(self):
        audit = (HERE / "evidence/lean/audit.txt").read_text()
        self.assertNotIn("sorryAx", audit)
        self.assertEqual(self.store.program("agent_budget")["checks"]["lean_model"]["axioms"],
                         {"a_refused_call_changes_nothing": ["propext"], "spent_never_passes_the_limit": ["propext", "Quot.sound"]})
        for line in ("'a_refused_call_changes_nothing' depends on axioms: [propext]",
                     "'spent_never_passes_the_limit' depends on axioms: [propext, Quot.sound]"):
            self.assertIn(line, audit)
        self.assertIn("error", (HERE / "evidence/lean/false_claim.txt").read_text())
        self.assertTrue((HERE / "evidence/lean/AgentBudgetAudit.lean").read_text()
                        .startswith((HERE / "evidence/lean/AgentBudget.lean").read_text()))

    def test_manifest_can_be_rebuilt(self):
        for name, raw in build_manifest.outputs().items():
            self.assertEqual((HERE / name).read_bytes(), raw, name)

    def test_any_changed_byte_is_refused(self):
        for name in ("evidence/m0/agent_budget.so", "evidence/sources/agent_budget.crust", "evidence/m0/agent_budget.proof.json",
                     "evidence/replay/agent_budget.proof.json", "evidence/lean/audit.txt",
                     "evidence/broken/agent_budget-no_limit_check.proof.json", "evidence/gaps/agent_budget-any_signer.crust"):
            with self.subTest(name):
                p = self.root / name
                before = p.read_bytes()
                p.write_bytes(before[:-1] + bytes([before[-1] ^ 1]))
                with self.assertRaises(Refused):
                    self.store.program("agent_budget")
                by_name = {x["program"]: x for x in self.store.catalog()["programs"]}
                self.assertEqual(by_name["agent_budget"]["status"], "REFUSED")
                self.assertNotIn("recorded_pass", by_name["agent_budget"])
                self.assertEqual(by_name["token_escrow"]["recorded_pass"], 8)
                p.write_bytes(before)
        self.assertEqual(self.store.program("agent_budget")["recorded_pass"], 9)

    def test_a_forged_manifest_needs_a_new_pin(self):
        self.edit(lambda r: r["rules"].pop())
        forged = self.repin()
        with self.assertRaisesRegex(Refused, "not the pinned one"):
            self.store.catalog()
        # Even with the pin replaced, the two receipts and the rules have to agree.
        with self.assertRaisesRegex(Refused, "replay differs"):
            forged.program("agent_budget")

    def test_forged_receipts_with_every_hash_recomputed(self):
        def status(r): r["rules"][4]["status"] = "unknown"
        def broken(r): r["rules"][4].update(status="broken", reason="there is an input that breaks it")
        def elf(r): r["elf_sha256"] = "0" * 64
        def source(r): r["source_sha256"] = "0" * 64
        def compiler(r): r["toolchain"]["compiler_sha256"] = "0" * 64
        def solver(r): r["toolchain"]["z3"] = "4.16.0"
        def program(r): r["program"] = "token_escrow"
        for change in (status, broken, elf, source, compiler, solver, program):
            with self.subTest(change.__name__):
                self.setUp()
                for name in ("evidence/m0/agent_budget.proof.json", "evidence/replay/agent_budget.proof.json"):
                    self.edit(change, name)
                with self.assertRaises(Refused):
                    self.repin().program("agent_budget")

    def test_a_broken_version_must_fail_on_its_own_rule(self):
        name = "evidence/broken/agent_budget-no_limit_check.proof.json"
        def now_proved(r):
            for x in r["rules"]:
                x.pop("reason", 0), x.pop("example", 0), x.update(status="proved")
            r["status"] = "proved"
        def other_rule(r):
            bad = next(x for x in r["rules"] if x["status"] == "broken")
            r["rules"][0].update(status="broken", reason=bad.pop("reason"), example=bad.pop("example"))
            bad["status"] = "proved"
        def timeout(r):
            bad = next(x for x in r["rules"] if x["status"] == "broken")
            bad.pop("example"), bad.update(status="unknown", reason="the solver gave up")
        for change in (now_proved, other_rule, timeout):
            with self.subTest(change.__name__):
                self.setUp()
                self.edit(change, name)
                with self.assertRaises(Refused):
                    self.repin().broken("agent_budget-no_limit_check")

    def test_links_and_missing_files(self):
        p = self.root / "evidence/m0/agent_budget.proof.json"
        outside = self.root.parent / "same.json"
        shutil.move(p, outside)
        with self.assertRaisesRegex(Refused, "missing"):
            self.store.program("agent_budget")
        os.symlink(outside, p)
        with self.assertRaisesRegex(Refused, "link"):
            self.store.program("agent_budget")
        p.unlink()
        shutil.move(self.root / "evidence/m0", self.root.parent / "m0")
        os.symlink(self.root.parent / "m0", self.root / "evidence/m0")
        with self.assertRaisesRegex(Refused, "link"):
            self.store.program("token_escrow")

    @unittest.skipUnless(hasattr(os, "mkfifo"), "no named pipes here")
    def test_a_pipe_does_not_hang(self):
        p = self.root / "evidence/m0/agent_budget.so"
        p.unlink()
        os.mkfifo(p)
        with self.assertRaisesRegex(Refused, "not a file"):
            self.store.program("agent_budget")


class Schema(unittest.TestCase):
    def setUp(self):
        self.r = json.loads((HERE / "evidence/m0/launch_curve.proof.json").read_text())

    def test_recorded_receipts_pass(self):
        for p in (HERE / "evidence").rglob("*.proof.json"):
            evidence.check_schema(evidence.parse(p.read_bytes()))

    def test_refused_shapes(self):
        def put(*path, to):
            def change(r):
                for k in path[:-1]:
                    r = r[k]
                r[path[-1]] = to
            return change
        cases = {
            "bool for int": put("elf_bytes", to=True), "bool count": put("bytes", "paths", to=True), "bool line": put("rules", 0, "line", to=False),
            "float for int": put("elf_bytes", to=17048.0), "text for int": put("elf_bytes", to="17048"), "bool seconds": put("seconds", to=True),
            "negative": put("bytes", "queries", to=-1), "extra field": put("audited", to=True), "extra rule field": put("rules", 0, "note", to="x"),
            "extra toolchain field": put("toolchain", "os", to="x"), "extra lemma field": put("bytes", "lemmas", "128-bit product", "ok", to=1),
            "missing": lambda r: r.pop("limits"), "no limits": put("limits", to=[]), "no rules": put("rules", to=[]),
            "repeated rule": lambda r: r["rules"].append(dict(r["rules"][0])), "upper case digest": put("elf_sha256", to="A" * 64),
            "digest and newline": put("elf_sha256", to="a" * 64 + "\n"), "unknown status": put("rules", 0, "status", to="verified"),
            "hidden failure": lambda r: r["rules"][0].update(status="unknown", reason="gave up"),
            "bytes not proved": put("bytes", "status", to="unknown"), "proved with a counterexample": put("rules", 0, "reason", to="x"),
            "not an object": lambda r: r.update(toolchain=[]), "other schema": put("schema", to="crust/program-proof/v2"),
        }
        for name, change in cases.items():
            with self.subTest(name):
                r = json.loads(json.dumps(self.r))
                change(r)
                with self.assertRaises(Refused):
                    evidence.check_schema(r)

    def test_refused_json(self):
        deep = b"[" * 13 + b"]" * 13
        for raw in (b'{"a":1,"a":2}', b'{"a":NaN}', b"[Infinity]", deep, b"[" * 100_000, b"\xff", b"", b"{", b"1" * 5000,
                    b" " * (evidence.MAX_FILE + 1)):
            with self.subTest(raw[:20]), self.assertRaises(Refused):
                evidence.parse(raw)
        self.assertEqual(evidence.parse(b'{"a":"[[[[[[[[[[[[[[[[\\"["}'), {"a": '[[[[[[[[[[[[[[[["['})


class Compare(unittest.TestCase):
    def test_a_match_is_still_self_reported(self):
        raw = (HERE / "evidence/replay/agent_budget.proof.json").read_bytes()
        out = evidence.compare(Store(), "agent_budget", raw)
        self.assertEqual((out["matches"], out["self_reported"], out["status"]), (True, True, "UNKNOWN"))

    def test_deleted_rule_is_named(self):
        r = json.loads((HERE / "evidence/m0/agent_budget.proof.json").read_text())
        gone = r["rules"].pop(4)
        out = evidence.compare(Store(), "agent_budget", json.dumps(r).encode())
        self.assertEqual((out["matches"], out["missing_rules"]), (False, [[gone["instruction"], gone["rule"]]]))

    def test_wrong_program_is_refused(self):
        with self.assertRaises(Refused):
            evidence.compare(Store(), "token_escrow", (HERE / "evidence/m0/agent_budget.proof.json").read_bytes())


class Rpc(unittest.TestCase):
    def call(self, name, args=None, **more):
        return app.rpc(app.STORE, message("tools/call", {"name": name, "arguments": args or {}, **more}))

    def test_initialize(self):
        hello = {"capabilities": {}, "clientInfo": {"name": "t", "version": "0"}}
        for asked, given in (("2025-06-18", "2025-06-18"), ("2025-11-25", "2025-11-25"), ("1999-01-01", "2025-11-25")):
            r = app.rpc(app.STORE, message("initialize", {"protocolVersion": asked, **hello}))
            self.assertEqual(r["result"]["protocolVersion"], given)
        for bad in ({}, {"protocolVersion": 1, **hello}, {"protocolVersion": "2025-06-18"}):
            self.assertEqual(app.rpc(app.STORE, message("initialize", bad))["error"]["code"], -32602)

    def test_tools_only_read(self):
        tools = app.rpc(app.STORE, message("tools/list"))["result"]["tools"]
        self.assertEqual([t["name"] for t in tools], ["pom_catalog", "pom_receipt", "pom_negative_control"])
        self.assertTrue(all(t["annotations"]["readOnlyHint"] and t["inputSchema"]["additionalProperties"] is False for t in tools))
        for name in ("sign", "send_transaction", "wallet_connect", "deploy", "trade", "run_proof", "submit_receipt"):
            self.assertEqual(self.call(name)["error"]["code"], -32602)

    def test_results(self):
        r = self.call("pom_receipt", {"program": "agent_budget"})["result"]
        self.assertFalse(r["isError"])
        self.assertEqual(json.loads(r["content"][0]["text"]), r["structuredContent"])
        self.assertFalse(r["structuredContent"]["proof_executed_by_service"])
        self.assertEqual(len(self.call("pom_negative_control")["result"]["structuredContent"]["broken_versions"]), 4)
        one = self.call("pom_negative_control", {"program": "token_escrow"})["result"]["structuredContent"]
        self.assertEqual((len(one["broken_versions"]), len(one["rule_gaps"])), (1, 1))
        self.assertEqual(len(self.call("pom_catalog", _meta={"progressToken": 1})["result"]["structuredContent"]["programs"]), 3)

    def test_bad_arguments(self):
        for name, args in (("pom_receipt", {}), ("pom_receipt", {"program": "../../etc/passwd"}), ("pom_receipt", {"program": True}),
                           ("pom_receipt", {"program": ["agent_budget"]}), ("pom_receipt", {"program": "agent_budget", "path": "/etc/passwd"}),
                           ("pom_catalog", {"url": "http://example.com"}), ("pom_negative_control", {"program": None})):
            with self.subTest(args):
                r = self.call(name, args)["result"]
                self.assertTrue(r["isError"])
                self.assertNotIn("structuredContent", r)

    def test_bad_messages(self):
        for req in ([], "x", None, {}, {"jsonrpc": "2.0"}, message("ping", ident=True), message("ping", ident=None), message("ping", ident={}),
                    message("ping", ident=1.5), {**message("ping"), "method": 1}, {**message("ping"), "admin": True},
                    {**message("ping"), "jsonrpc": "1.0"}, {**message("ping"), "result": {}}, [message("ping")]):
            with self.subTest(req):
                self.assertEqual(app.rpc(app.STORE, req)["error"]["code"], -32600)
        self.assertEqual(app.rpc(app.STORE, message("resources/list"))["error"]["code"], -32601)
        self.assertEqual(app.rpc(app.STORE, message("tools/call", []))["error"]["code"], -32602)
        self.assertEqual(self.call("pom_catalog", principal="owner")["error"]["code"], -32602)

    def test_notifications_get_no_reply(self):
        for method in ("notifications/initialized", "notifications/cancelled", "tools/list"):
            self.assertIsNone(app.rpc(app.STORE, {"jsonrpc": "2.0", "method": method}))

    def test_changed_evidence_is_an_error(self):
        store = Store(HERE, "0" * 64)
        r = app.rpc(store, message("tools/call", {"name": "pom_catalog", "arguments": {}}))["result"]
        self.assertTrue(r["isError"])


class Http(Copy):
    def setUp(self):
        super().setUp()
        quiet = mock.patch.object(app.Handler, "log_message", lambda *a: None)
        quiet.start()
        self.addCleanup(quiet.stop)
        self.server = app.Server(0, self.store)
        self.addCleanup(self.server.server_close)
        self.addCleanup(self.server.shutdown)
        threading.Thread(target=self.server.serve_forever, kwargs={"poll_interval": 0.02}, daemon=True).start()
        self.port = self.server.server_port

    def raw(self, data):
        with socket.create_connection(("127.0.0.1", self.port), 5) as s:
            s.sendall(data)
            out = b""
            try:
                while part := s.recv(65536):
                    out += part
            except ConnectionResetError:
                pass
        head, _, body = out.partition(b"\r\n\r\n")
        return (int(head.split()[1]) if head else None), head.decode(), body

    def ask(self, method, path, body=b"", headers=None, host=None):
        lines = {"Host": host or f"127.0.0.1:{self.port}", **({"Content-Length": str(len(body))} if method == "POST" else {}), **(headers or {})}
        text = f"{method} {path} HTTP/1.1\r\n" + "".join(f"{k}: {v}\r\n" for k, v in lines.items()) + "\r\n"
        return self.raw(text.encode() + body)

    def test_pages_and_health(self):
        for path in ("/", "/app.js", "/style.css", "/health", "/ready", "/api/v2/catalog", "/api/v2/manifest"):
            code, head, _ = self.ask("GET", path)
            self.assertEqual(code, 200, path)
            self.assertIn("default-src 'none'", head)

    def test_downloads_are_the_original_bytes(self):
        for p in self.store.catalog()["programs"]:
            for kind, key in (("receipt", "receipt_sha256"), ("replay", "replay_receipt_sha256"), ("source", "source_sha256")):
                code, _, body = self.ask("GET", f"/api/v2/programs/{p['program']}/{kind}")
                self.assertEqual((code, evidence.digest(body)), (200, p[key]))

    def test_not_ready_when_evidence_changes(self):
        (self.root / "evidence/m0/launch_curve.so").write_bytes(b"changed")
        code, _, body = self.ask("GET", "/ready")
        self.assertEqual((code, json.loads(body)), (503, {"ready": False, "refused": ["launch_curve"]}))
        self.assertEqual(self.ask("GET", "/health")[0], 200)
        self.assertEqual(self.ask("GET", "/api/v2/programs/launch_curve/receipt")[0], 503)
        self.assertEqual(self.ask("GET", "/api/v2/programs/agent_budget/receipt")[0], 200)

    def test_paths(self):
        for path in ("/../app.py", "/app.py", "/evidence.py", "/api/v2/programs/../../app/receipt", "/api/v2/programs/%2e%2e/receipt",
                     "/api/v2/programs/agent_budget/elf", "/api/v2/programs/agent_budget/receipt?x=/etc/passwd", "//etc/passwd",
                     "/api/v2/submit", "/api/v2/programs/nobody/receipt"):
            self.assertEqual(self.ask("GET", path)[0], 404, path)

    def test_other_sites_are_refused(self):
        ping = json.dumps(message("ping")).encode()
        for headers, host in (({"Origin": "https://evil.invalid"}, None), ({"Origin": "null"}, None), ({}, "evil.invalid"), ({}, "127.0.0.1"),
                              ({"Origin": f"http://localhost:{self.port}"}, None)):
            self.assertEqual(self.ask("GET", "/api/v2/catalog", headers=headers, host=host)[0], 403)
            self.assertEqual(self.ask("POST", "/mcp", ping, {**JSON, **headers}, host)[0], 403)
        self.assertEqual(self.raw(f"GET / HTTP/1.1\r\nHost: 127.0.0.1:{self.port}\r\nHost: evil.invalid\r\n\r\n".encode())[0], 403)
        self.assertEqual(self.ask("POST", "/mcp", ping, {**JSON, "Origin": f"http://127.0.0.1:{self.port}"})[0], 200)

    def test_mcp_bodies(self):
        at = lambda size: json.dumps(message("ping")).encode().ljust(size)
        self.assertEqual(self.ask("POST", "/mcp", at(app.MAX_BODY), JSON)[0], 200)
        self.assertEqual(self.ask("POST", "/mcp", at(app.MAX_BODY + 1), JSON)[0], 413)
        self.assertEqual(self.ask("POST", "/mcp", at(60), {"Content-Type": "text/plain"})[0], 415)
        self.assertEqual(self.ask("POST", "/mcp", at(60), {**JSON, "Transfer-Encoding": "chunked"})[0], 411)
        self.assertEqual(self.ask("POST", "/mcp", at(60), {**JSON, "Content-Length": "-1"})[0], 411)
        for bad in (b"{", b"[" * 20_000, b'{"jsonrpc":"2.0","id":1,"method":"tools/call","method":"ping"}', b'{"jsonrpc":"2.0","id":NaN,"method":"ping"}'):
            code, _, body = self.ask("POST", "/mcp", bad, JSON)
            self.assertEqual((code, json.loads(body)["error"]["code"]), (400, -32700))
        self.assertEqual(self.ask("POST", "/mcp", b"[]", JSON)[0], 400)
        self.assertEqual(self.ask("POST", "/mcp", b'{"jsonrpc":"2.0","method":"notifications/initialized"}', JSON)[0], 202)
        self.assertEqual(self.ask("POST", "/mcp", at(60), {**JSON, "MCP-Protocol-Version": "1999-01-01"})[0], 400)
        self.assertEqual(self.ask("GET", "/mcp")[0], 405)
        self.assertEqual(self.ask("POST", "/api/v2/catalog", b"{}", JSON)[0], 404)
        self.assertEqual(self.ask("DELETE", "/mcp")[0], 501)

    def test_a_stalled_request_is_cut_off_and_others_go_on(self):
        head = f"POST /mcp HTTP/1.1\r\nHost: 127.0.0.1:{self.port}\r\nContent-Type: application/json\r\nContent-Length: 100\r\n\r\n{{"
        with mock.patch.object(app, "CONNECTION_SECONDS", 0.3):
            with socket.create_connection(("127.0.0.1", self.port), 5) as slow:
                slow.sendall(head.encode())
                self.assertEqual(self.ask("GET", "/health")[0], 200)
                try:
                    self.assertEqual(slow.recv(100), b"")
                except ConnectionResetError:
                    pass

    def test_connections_are_bounded(self):
        for _ in range(app.MAX_CONNECTIONS):
            self.assertTrue(self.server.slots.acquire(timeout=5))
        self.assertIsNone(self.ask("GET", "/health")[0])
        for _ in range(app.MAX_CONNECTIONS):
            self.server.slots.release()
        self.assertEqual(self.ask("GET", "/health")[0], 200)

    def test_only_this_machine(self):
        self.assertEqual(self.server.server_address[0], "127.0.0.1")


class Log(unittest.TestCase):
    def test_paths_are_not_logged(self):
        h = app.Handler.__new__(app.Handler)
        h.command = "GET"
        with mock.patch("sys.stderr") as err:
            h.log_message('"%s" %s %s', "GET /?token=secret HTTP/1.1", "404", "-")
        self.assertEqual("".join(c.args[0] for c in err.write.call_args_list), "GET 404\n")


if __name__ == "__main__":
    unittest.main()
