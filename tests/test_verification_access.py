"""Who may use the verification jobs and the Lean kernel, on every way in. Tokens are synthetic."""
import http.client
import json
import os
import subprocess
import threading
import time
import unittest
from http.server import ThreadingHTTPServer
from unittest.mock import patch

import jwt
from cryptography.hazmat.primitives.asymmetric import rsa

from studio import formal_verify_mcp, hub, mcp_oauth, sandbox, toolchain, verification_jobs
from studio.__main__ import LocalHandler
from studio.caller import LOCAL, Caller, NotAllowed, signed_in

JOBS = "/api/v1/verification/jobs"
JOB_TOOLS = (("crust_verify_prepare", {"target_id": "sbpf-hello"}),
             ("crust_verify_job_status", {"job_id": "vj_0"}),
             ("crust_verify_artifact", {"artifact_id": "sha256:0"}))


class Server(unittest.TestCase):
    public = False

    @classmethod
    def setUpClass(cls):
        cls.key = rsa.generate_private_key(public_exponent=65537, key_size=2048)
        cls.check = patch.object(mcp_oauth, "_key_for", return_value=cls.key.public_key())
        cls.check.start()
        cls.server = ThreadingHTTPServer(("127.0.0.1", 0), LocalHandler)
        cls.server.public_mode = cls.public
        cls.thread = threading.Thread(target=cls.server.serve_forever, daemon=True)
        cls.thread.start()

    @classmethod
    def tearDownClass(cls):
        cls.server.shutdown()
        cls.thread.join()
        cls.server.server_close()
        cls.check.stop()

    def setUp(self):
        manager = patch.object(verification_jobs, "DEFAULT_MANAGER", verification_jobs.VerificationJobManager())
        manager.start()
        self.addCleanup(manager.stop)
        hub.configure_limiter()

    def token(self, sub="user-a"):
        return jwt.encode(dict(iss=mcp_oauth.ISSUER, aud=mcp_oauth.RESOURCE, sub=sub, exp=int(time.time()) + 300),
                          self.key, algorithm="RS256", headers={"typ": "at+jwt", "kid": "synthetic-key"})

    def ask(self, method, path, body=None, **headers):
        here = f"127.0.0.1:{self.server.server_port}"
        send = {"Host": "crust.trade" if self.public else here, "Content-Type": "application/json"}
        send.update({k.replace("_", "-"): v for k, v in headers.items()})
        data = body if body is None or type(body) is str else json.dumps(body)
        conn = http.client.HTTPConnection("127.0.0.1", self.server.server_port, timeout=40)
        try:
            conn.request(method, path, data, {k: v for k, v in send.items() if v is not None})
            answer = conn.getresponse()
            raw = answer.read()
            return answer.status, json.loads(raw) if raw else None
        finally:
            conn.close()

    def rpc(self, method, params, **headers):
        if self.public:
            headers.setdefault("Authorization", "Bearer " + self.token())
        return self.ask("POST", "/mcp", {"jsonrpc": "2.0", "id": 1, "method": method, "params": params}, **headers)[1]

    def tool(self, name, args, **headers):
        return self.rpc("tools/call", {"name": name, "arguments": args}, **headers)["result"]


class HostedTests(Server):
    public = True

    def test_no_job_through_mcp(self):
        listed = {t["name"] for t in self.rpc("tools/list", {})["result"]["tools"]}
        self.assertFalse(listed & formal_verify_mcp.LOCAL_ONLY)
        self.assertIn("crust_program_evidence", listed)         # reading stays up
        for name, args in JOB_TOOLS:
            with self.subTest(name):
                answer = self.tool(name, args)
                self.assertTrue(answer["isError"])
                self.assertIn("only on a local Studio", answer["content"][0]["text"])
                self.assertTrue(self.tool(name, dict(args, principal="local"))["isError"])
        self.assertEqual(verification_jobs.DEFAULT_MANAGER.list_jobs(LOCAL), [])

    def test_no_kernel_run_and_no_build_beyond_the_limit(self):
        with patch.object(subprocess, "run") as run:
            answer = self.tool("crust_lean_check_receipt", {"target_id": "lean-once", "run_kernel": True})
            run.assert_not_called()
        self.assertTrue(answer["isError"])
        still = self.tool("crust_lean_check_receipt", {"target_id": "lean-once"})
        self.assertEqual(still["structuredContent"]["status"], "static_clean_kernel_not_run")
        self.assertIn("crust_verify_receipt", toolchain.METERED)

    def test_no_job_over_rest(self):
        for method, path in (("GET", JOBS), ("POST", JOBS), ("GET", JOBS + "/vj_0"), ("DELETE", JOBS + "/vj_0")):
            for host in ("crust.trade", "studio.crust.trade", "mcp.crust.trade"):
                with self.subTest(method=method, host=host):
                    status, _ = self.ask(method, path, {"target_id": "sbpf-hello"} if method == "POST" else None,
                                         Host=host, X_Crust_Principal="local", Origin="https://" + host)
                    self.assertIn(status, (403, 404))
        self.assertEqual(verification_jobs.DEFAULT_MANAGER.list_jobs(LOCAL), [])

    def test_repeated_keys_never_dispatch(self):
        body = ('{"jsonrpc":"2.0","id":1,"method":"ping","method":"tools/call","params":{}}')
        with patch.object(hub, "mcp_handle") as dispatch:
            status, _ = self.ask("POST", "/mcp", body, Authorization="Bearer " + self.token())
            dispatch.assert_not_called()
        self.assertGreaterEqual(status, 400)

    def test_the_caller_is_the_verified_account(self):
        seen = []
        with patch.object(hub, "mcp_handle", side_effect=lambda *a, **k: seen.append(k["caller"]) or (200, {})):
            for sub in ("user-a", "user-b", "user-a"):
                self.rpc("ping", {}, Authorization="Bearer " + self.token(sub), X_Crust_Principal="user-b")
        self.assertEqual(seen[0], seen[2])
        self.assertNotEqual(seen[0], seen[1])
        self.assertFalse(any(c.local or "user" in c.principal for c in seen))


class LocalTests(Server):
    def own(self):
        return {"Origin": f"http://127.0.0.1:{self.server.server_port}"}

    def test_a_job_over_rest_and_mcp_is_the_same_job(self):
        status, job = self.ask("POST", JOBS, {"target_id": "sbpf-hello"}, **self.own())
        self.assertEqual((status, job["state"]), (201, "queued"))
        self.assertFalse(any(job["verification_layers"].values()))
        self.assertFalse(job["worker"]["connected"] or job["worker_requirements"]["enforced_now"])
        self.assertNotIn("principal", job)
        seen = self.tool("crust_verify_job_status", {"job_id": job["job_id"]})["structuredContent"]
        self.assertEqual(seen, job)
        artifact = self.tool("crust_verify_artifact", {"artifact_id": job["request_artifact_id"]})["structuredContent"]
        self.assertFalse(artifact["is_proof"])
        self.assertEqual(self.ask("GET", JOBS)[1]["jobs"], [job])
        self.assertEqual(self.ask("DELETE", JOBS + "/" + job["job_id"], **self.own())[1]["state"], "cancelled")

    def test_requests_that_are_refused(self):
        good = {"target_id": "sbpf-hello"}
        for name, status, body, headers in (
                ("no origin", 403, good, {}),
                ("another site", 403, good, {"Origin": "https://evil.example"}),
                ("another host", 403, good, dict(self.own(), Host="evil.example")),
                ("a named caller", 400, good, dict(self.own(), X_Crust_Principal="alice")),
                ("a caller in the body", 400, dict(good, principal="alice"), self.own()),
                ("a repeated key", 400, '{"target_id":"sbpf-hello","target_id":"lean-once"}', self.own()),
                ("a path", 400, {"target_id": "../../etc/passwd"}, self.own()),
                ("a list", 400, {"target_id": ["sbpf-hello"]}, self.own()),
                ("a wrong check", 400, dict(good, check_kind="lean_kernel"), self.own()),
                ("broken JSON", 400, "{", self.own())):
            with self.subTest(name):
                self.assertEqual(self.ask("POST", JOBS, body, **headers)[0], status)
        self.assertEqual(self.ask("GET", JOBS, Host="evil.example")[0], 403)
        self.assertEqual(self.ask("DELETE", JOBS + "/vj_0")[0], 403)
        self.assertEqual(self.ask("GET", JOBS + "/vj_0")[0], 404)
        self.assertEqual(self.ask("GET", JOBS)[1]["jobs"], [])
        self.assertTrue(self.tool("crust_verify_prepare", dict(good, principal="alice"))["isError"])

    def test_a_studio_reached_from_elsewhere_has_no_local_caller(self):
        handler = LocalHandler.__new__(LocalHandler)
        handler.server = self.server
        for address, wanted in (("127.0.0.1", LOCAL), ("::1", LOCAL), ("10.0.0.7", None), ("", None)):
            handler.client_address = (address, 1)
            self.assertEqual(handler._local_caller(), wanted, address)


class JobListTests(unittest.TestCase):
    def setUp(self):
        self.now = 0.0
        self.jobs = verification_jobs.VerificationJobManager(max_active=2, max_jobs=4, clock=lambda: self.now)
        self.other = Caller("someone-else", True)

    def test_another_caller_learns_nothing(self):
        job = self.jobs.prepare_job(LOCAL, target_id="sbpf-hello")
        for ask in (lambda who, i: self.jobs.get_job(who, job_id=i), lambda who, i: self.jobs.cancel_job(who, job_id=i)):
            with self.assertRaises(KeyError) as theirs:
                ask(self.other, job["job_id"])
            with self.assertRaises(KeyError) as missing:
                ask(self.other, "vj_none")
            self.assertEqual(theirs.exception.args, missing.exception.args)
        with self.assertRaises(KeyError):
            self.jobs.get_artifact(self.other, artifact_id=job["request_artifact_id"])
        # The same request of another caller does not take the first one's artifact away.
        self.jobs.prepare_job(self.other, target_id="sbpf-hello")
        self.assertTrue(self.jobs.get_artifact(LOCAL, artifact_id=job["request_artifact_id"]))
        self.assertEqual(self.jobs.get_job(LOCAL, job_id=job["job_id"])["state"], "queued")

    def test_no_caller_or_a_hosted_one_is_refused(self):
        for who in (None, "local", {"principal": "local", "local": True}, Caller("oauth:x")):
            for ask in (lambda: self.jobs.prepare_job(who, target_id="sbpf-hello"), lambda: self.jobs.list_jobs(who),
                        lambda: self.jobs.get_job(who, job_id="vj_0")):
                with self.assertRaises(NotAllowed):
                    ask()
        for name, args in JOB_TOOLS:
            with self.assertRaises(NotAllowed):
                toolchain.call_tool(name, args)

    def test_limits_and_expiry(self):
        first = self.jobs.prepare_job(LOCAL, target_id="sbpf-hello")
        self.jobs.prepare_job(LOCAL, target_id="sbpf-hello")
        with self.assertRaisesRegex(ValueError, "Too many open"):
            self.jobs.prepare_job(LOCAL, target_id="sbpf-hello")
        for _ in range(2):                                      # cancelled jobs count toward the whole list
            self.jobs.cancel_job(LOCAL, job_id=first["job_id"])
            first = self.jobs.prepare_job(LOCAL, target_id="sbpf-hello")
        self.jobs.cancel_job(LOCAL, job_id=first["job_id"])
        with self.assertRaisesRegex(ValueError, "list is full"):
            self.jobs.prepare_job(LOCAL, target_id="sbpf-hello")
        self.now += verification_jobs.RETENTION_SECONDS + 1
        self.assertEqual(self.jobs.list_jobs(LOCAL), [])
        with self.assertRaises(KeyError):
            self.jobs.get_artifact(LOCAL, artifact_id=first["request_artifact_id"])
        self.jobs.prepare_job(LOCAL, target_id="sbpf-hello")

    def test_an_ended_job_stays_ended_and_answers_are_copies(self):
        job = self.jobs.prepare_job(LOCAL, target_id="sbpf-hello")
        job["state"] = job["worker"]["connected"] = "verified_scoped"
        kept = self.jobs.get_job(LOCAL, job_id=job["job_id"])
        self.assertEqual((kept["state"], kept["worker"]["connected"]), ("queued", False))
        done = self.jobs.cancel_job(LOCAL, job_id=job["job_id"])
        self.assertEqual(self.jobs.cancel_job(LOCAL, job_id=job["job_id"]), done)
        with self.assertRaises(ValueError):
            self.jobs._move(dict(done), "verified_scoped", "")
        with self.assertRaises(ValueError):                     # a queued job cannot pass without having run
            self.jobs._move(dict(kept), "verified_scoped", "")


class HonestAnswerTests(unittest.TestCase):
    def lean(self, code=0, out=""):
        done = subprocess.CompletedProcess([], code, out, "")
        with patch.object(formal_verify_mcp.shutil, "which", return_value="/bin/lean"), \
                patch.dict(os.environ, {"CRUST_TEST_SECRET": "x"}), \
                patch.object(formal_verify_mcp.subprocess, "run", return_value=done) as run:
            answer = toolchain.call_tool("crust_lean_check_receipt", {"target_id": "lean-once", "run_kernel": True}, LOCAL)
        self.assertNotIn("CRUST_TEST_SECRET", run.call_args.kwargs["env"])
        return answer["status"]

    def test_lean_status_follows_what_lean_said(self):
        self.assertEqual(self.lean(out="'a' depends on axioms: [propext,\n Quot.sound]"), "verified_scoped")
        self.assertEqual(self.lean(out="'a' does not depend on any axioms"), "verified_scoped")
        self.assertEqual(self.lean(out="'a' depends on axioms: [propext,\n Mine.trustMe]"), "refused")
        self.assertEqual(self.lean(out="'a' depends on axioms: [sorryAx]"), "refused")
        self.assertEqual(self.lean(), "accepted_axioms_not_shown")
        self.assertEqual(self.lean(code=1), "failed")           # an error in the file does not disprove it

    def test_a_hash_alone_is_never_verified(self):
        for target, field in (("sbpf-hello", "elf_sha256"), ("sbpf-finance", "elf_sha256"), ("lean-once", "source_sha256")):
            evidence = toolchain.call_tool("crust_program_evidence", {"target_id": target})
            right = evidence["recorded_receipt"]["record"][field] if field == "elf_sha256" else evidence["source"]["sha256"]
            answer = toolchain.call_tool("crust_verify_receipt", {"receipt_json": json.dumps({"target_id": target, field: right})})
            self.assertEqual((answer["status"], answer["verified"]), ("hash_match", False), target)

    def test_every_recorded_proof_is_of_the_program_it_is_shown_with(self):
        for tid, target in formal_verify_mcp.TARGETS.items():
            if target["language"] == "crust":
                recorded = formal_verify_mcp._lookup_recorded_elf(target)["record"]["elf_sha256"]
                self.assertEqual(sandbox.run("pinned_build", tid), recorded, tid)
                devnet = toolchain.call_tool("crust_verify_solana_program", {"program_id_or_target": target["program_name"]})
                self.assertEqual(devnet["expected_elf_sha256"], toolchain._build(target["program_name"])[1]["build_sha256"])

    def test_a_build_that_gave_nothing_concludes_nothing(self):
        right = toolchain.call_tool("crust_program_evidence", {"target_id": "sbpf-hello"})["recorded_receipt"]["record"]["elf_sha256"]
        for problem in (sandbox.SandboxBusy(), sandbox.SandboxLimit()):
            with patch.object(sandbox, "run", side_effect=problem):
                answer = toolchain.call_tool("crust_verify_receipt", {"receipt_json": json.dumps({"target_id": "sbpf-hello", "elf_sha256": right})})
            self.assertEqual((answer["status"], answer["rebuild"], answer["verified"]), ("unknown", "failed", False))

    def test_an_account_needs_issuer_and_subject(self):
        self.assertNotEqual(signed_in({"iss": "a", "sub": "b"}), signed_in({"iss": "ab", "sub": ""} | {"sub": "x"}))
        for claims in ({"iss": "a", "sub": ""}, {"iss": "a", "sub": 7}):
            with self.assertRaises(ValueError):
                signed_in(claims)


if __name__ == "__main__":
    unittest.main()
