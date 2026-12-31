"""The isolated worker: each wall, what happens when one is missing, and what a job's answer may claim."""
import os
import subprocess
import sys
import threading
import time
import unittest
from pathlib import Path
from unittest.mock import patch

from studio import isolated, verification_jobs, verify_checks
from studio.caller import LOCAL

ROOT = Path(__file__).resolve().parents[1]


def can_isolate():
    try:
        isolated.run("sbpf-hello", "elf_abi_check", wall_seconds=30)
        return None
    except (isolated.Unavailable, isolated.TooMuch) as exc:
        return str(exc)


REASON = can_isolate()


class OtherSystemTests(unittest.TestCase):
    def test_no_namespaces_no_result(self):
        with patch.object(isolated.sys, "platform", "darwin"), self.assertRaises(isolated.Unavailable):
            isolated.run("sbpf-hello", "elf_abi_check")

    def test_the_worker_flag_is_refused_where_others_can_reach_it(self):
        for extra in (["--public"], ["--host", "0.0.0.0"]):
            done = subprocess.run([sys.executable, "-m", "studio", "--verify-worker", "--port", "1", *extra],
                                  cwd=ROOT, capture_output=True, text=True, timeout=60)
            self.assertEqual(done.returncode, 2)
            self.assertIn("only for a local Studio", done.stderr)


@unittest.skipIf(REASON, f"no isolation here: {REASON}")
class WallTests(unittest.TestCase):
    def test_a_missing_wall_is_noticed_and_stops_the_job(self):
        for wall in isolated.WALLS:
            with self.subTest(wall), self.assertRaisesRegex(isolated.Unavailable, "did not hold.*" + wall):
                isolated.run("sbpf-hello", "elf_abi_check", break_wall=wall)
        left = [p for folder in (ROOT / "compiler", Path("/usr"), Path(sys.prefix)) for p in folder.glob(".crust-wall-*")]
        self.assertEqual(left, [])

    def test_repeatable_and_complete(self):
        a, b = (isolated.run("sbpf-counter", "receipt_reproof") for _ in range(2))
        self.assertEqual(a, b)
        self.assertEqual(a["state"], "verified_scoped", a["reason"])
        self.assertEqual(a["elf_sha256"], a["recorded_elf_sha256"])
        self.assertEqual(a["proof"]["status"], "proved")
        self.assertEqual(set(a["layers"]), {"source_identity", "elf_correspondence", "elf_proof"})
        self.assertNotIn(str(ROOT), isolated.json.dumps(a))

    def test_time_and_cancel(self):
        with self.assertRaisesRegex(isolated.TooMuch, "limit"):
            isolated.run("sbpf-finance", "receipt_reproof", wall_seconds=2)
        stop = threading.Event()
        threading.Timer(2, stop.set).start()
        started = time.monotonic()
        with self.assertRaisesRegex(isolated.TooMuch, "cancelled"):
            isolated.run("sbpf-finance", "receipt_reproof", stop=stop)
        self.assertLess(time.monotonic() - started, 10)
        self.assertEqual(self.left(), [])

    def test_memory(self):
        with patch.dict(isolated.LIMITS, resident_bytes_together=40 << 20), self.assertRaisesRegex(isolated.TooMuch, "memory"):
            isolated.run("sbpf-finance", "receipt_reproof")
        self.assertEqual(self.left(), [])

    @staticmethod
    def left():
        """Processes of a job that outlived it."""
        time.sleep(0.3)
        out = []
        for entry in os.listdir("/proc"):
            if entry.isdigit():
                try:
                    words = Path("/proc", entry, "cmdline").read_bytes().split(b"\0")
                    if {b"--outside", b"--inside"} & set(words) and any(w.endswith(b"isolated.py") for w in words):
                        out.append(entry)
                except OSError:
                    pass
        return out


class CheckTests(unittest.TestCase):
    TARGET = {"program_name": "hello", "source_path": "native/examples/hello.crust", "compile_target": "sbpf-hello",
              "receipt_path": "verify/receipts/program-proofs.json"}

    def test_other_bytes_are_never_a_pass(self):
        real = verify_checks._emit
        with patch.object(verify_checks, "_emit", side_effect=lambda *a: real(*a) + b"\0"):
            self.assertEqual(verify_checks._elf(self.TARGET, "elf_abi_check", {"layers": []})["state"], "disproved")
        builds = iter((b"a", b"b"))
        with patch.object(verify_checks, "_emit", side_effect=lambda *a: next(builds)):
            self.assertEqual(verify_checks._elf(self.TARGET, "elf_abi_check", {"layers": []})["state"], "disproved")

    def test_a_proof_that_failed_is_no_pass(self):
        with patch("verify.programs.prove", return_value={"status": "not proved", "reason": "x", "seconds": 1}):
            got = verify_checks._elf(self.TARGET, "receipt_reproof", {"layers": []})
        self.assertEqual((got["state"], "elf_proof" in got["layers"]), ("unavailable", False))

    def test_lean_answers(self):
        target = {"source_path": "lean/Once.lean"}
        names = [f"Crust.Once.{n}" for n in verify_checks.THEOREMS["lean-once"][1]]
        good = "".join(f"'{n}' depends on axioms: [propext,\n Quot.sound]\n" for n in names)
        for out, code, state in ((good, 0, "verified_scoped"), (good, 1, "unavailable"), ("", 0, "refused"),
                                 (good.replace("Quot.sound", "sorryAx", 1), 0, "refused"),
                                 (good.replace(names[-1], "Other"), 0, "refused")):
            with patch.object(verify_checks, "Path"), patch.object(verify_checks.subprocess, "run",
                    return_value=subprocess.CompletedProcess([], code, out, "")):
                self.assertEqual(verify_checks._lean("lean-once", target, "/lean", {"layers": []})["state"], state)
        self.assertEqual(verify_checks._lean("lean-once", target, None, {"layers": []})["state"], "unavailable")

    def test_every_theorem_of_the_catalog_is_asked_for(self):
        import re
        for tid, path in (("lean-exact-canary", "native/ExactCanary.lean"), ("lean-agent-constitution", "research/agent-kit/Constitution.lean")):
            named = re.findall(r"^theorem (\S+)", (ROOT / path).read_text(), re.M)
            self.assertEqual(sorted(named), sorted(verify_checks.THEOREMS[tid][1]))


class JobTests(unittest.TestCase):
    GOOD = {"state": "verified_scoped", "reason": "ok", "layers": ["source_identity", "elf_correspondence"]}

    def job(self, answer, wait=True):
        jobs = verification_jobs.VerificationJobManager()
        jobs.connect(answer if callable(answer) else lambda *a: answer)
        made = jobs.prepare_job(LOCAL, target_id="sbpf-hello")
        self.assertTrue(made["worker"]["connected"])
        for _ in range(200 if wait else 0):
            seen = jobs.get_job(LOCAL, job_id=made["job_id"])
            if seen["state"] not in ("queued", "running"):
                return jobs, seen
            time.sleep(0.02)
        return jobs, made

    def test_layers_and_manifest_come_from_the_run(self):
        jobs, job = self.job(self.GOOD)
        self.assertEqual({k for k, v in job["verification_layers"].items() if v}, set(self.GOOD["layers"]))
        manifest = jobs.get_artifact(LOCAL, artifact_id=job["manifest_artifact_id"])
        self.assertEqual((manifest["kind"], manifest["is_proof"], manifest["payload"]["result"]), ("manifest", False, self.GOOD))
        self.assertEqual(manifest["artifact_id"], "sha256:" + verification_jobs._canonical_sha256(manifest["payload"]))
        self.assertEqual(self.job(self.GOOD)[1]["manifest_artifact_id"], job["manifest_artifact_id"])

    def test_nothing_else_becomes_a_pass(self):
        def fails(problem):
            def run(*_):
                raise problem
            return run
        for answer, state in ((fails(isolated.TooMuch("x")), "timeout"), (fails(isolated.Unavailable("x")), "unavailable"),
                              (fails(OSError("/home/me/secret")), "unavailable"), ({}, "unavailable"), (None, "unavailable"),
                              (dict(self.GOOD, state="perfect"), "unavailable"), (dict(self.GOOD, layers=["mainnet"]), "unavailable"),
                              (dict(self.GOOD, state="disproved"), "disproved"), (dict(self.GOOD, state="refused"), "refused")):
            _, job = self.job(answer)
            self.assertEqual(job["state"], state)
            self.assertFalse(any(job["verification_layers"].values()))
            self.assertNotIn("secret", job["reason"])

    def test_a_cancelled_job_does_not_pass_later(self):
        running, go = threading.Event(), threading.Event()

        def slow(_target, _kind, stop):
            running.set()
            go.wait(5)
            self.assertTrue(stop.is_set())
            return self.GOOD
        jobs, job = self.job(slow, wait=False)
        running.wait(5)
        jobs.cancel_job(LOCAL, job_id=job["job_id"])
        go.set()
        time.sleep(0.1)
        seen = jobs.get_job(LOCAL, job_id=job["job_id"])
        self.assertEqual((seen["state"], seen["manifest_artifact_id"]), ("cancelled", None))
        with self.assertRaises(RuntimeError):
            jobs.connect(slow)


if __name__ == "__main__":
    unittest.main()
