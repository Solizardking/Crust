"""Verification jobs of a local Studio: a bounded list in memory.

A job is a recorded request, and none of its checks count as done. Jobs run only where the owner started
Studio with ``--verify-worker``: one at a time, in ``studio.isolated``. A layer becomes true only from the
result of such a run, and the manifest says exactly what was run and which walls were tried.

The caller comes from the server (``studio.caller``), never from a request.
"""
from __future__ import annotations

from datetime import datetime, timezone
import copy
import hashlib
import json
import threading
import time
import uuid

from studio.caller import Caller, NotAllowed, require_local

TRANSITIONS = {
    "queued": frozenset({"running", "refused", "unavailable", "cancelled"}),
    "running": frozenset({"verified_scoped", "disproved", "refused", "timeout", "unavailable", "cancelled"}),
}
VALID_STATES = frozenset(TRANSITIONS).union(*TRANSITIONS.values())
NO_WORKER = {"connected": False, "note": "No worker is connected. Nothing has been checked by this job."}

LAYERS = ("source_identity", "theorem_statement", "lean_kernel", "lowering_refinement",
          "elf_correspondence", "elf_proof", "runtime_parity", "deployment_readback")

MAX_ACTIVE, MAX_JOBS = 10, 200          # one caller's open jobs; all jobs that are kept
RETENTION_SECONDS = 3600

LEAN_TARGETS = frozenset({"lean-once", "lean-exact-canary", "lean-agent-constitution"})
SBPF_TARGETS = frozenset({"sbpf-hello", "sbpf-counter", "sbpf-canary", "sbpf-finance"})
CURATED_TARGETS = LEAN_TARGETS | SBPF_TARGETS
CHECKS = {"receipt_reproof": CURATED_TARGETS, "lean_kernel": LEAN_TARGETS, "elf_abi_check": SBPF_TARGETS}


def _now_iso() -> str:
    return datetime.now(timezone.utc).replace(microsecond=0).isoformat().replace("+00:00", "Z")


def _canonical_sha256(obj: object) -> str:
    raw = json.dumps(obj, sort_keys=True, separators=(",", ":"), ensure_ascii=True).encode("utf-8")
    return hashlib.sha256(raw).hexdigest()


class VerificationJobManager:
    """Each caller sees its own jobs only. Another caller's job and a missing one give the same answer."""

    def __init__(self, max_active: int = MAX_ACTIVE, max_jobs: int = MAX_JOBS, clock=time.monotonic):
        self._lock = threading.Lock()
        self._max_active, self._max_jobs, self._clock = max_active, max_jobs, clock
        self._jobs: dict[str, dict] = {}         # id -> {"owner", "made", "job", "artifacts", "stop"}
        self._runner = None                      # runner(target_id, check_kind, stop) -> result
        self._work = threading.Condition(self._lock)

    @staticmethod
    def _owner(caller: Caller) -> str:
        return require_local(caller, "The verification job list").principal

    def _expire(self) -> None:
        old = self._clock() - RETENTION_SECONDS
        for job_id in [k for k, row in self._jobs.items() if row["made"] < old]:
            self._jobs.pop(job_id)["stop"].set()

    def connect(self, runner) -> None:
        """Run the queued jobs one after another, each at most once. Only the server's start-up calls this."""
        with self._lock:
            if self._runner is not None:
                raise RuntimeError("A worker is already connected.")
            self._runner = runner
        threading.Thread(target=self._serve, name="verification-worker", daemon=True).start()

    def _serve(self) -> None:
        while True:
            with self._work:
                row = next((r for r in self._jobs.values() if r["job"]["state"] == "queued"), None)
                if row is None:
                    self._work.wait()
                    continue
                job = row["job"]
                job["worker"]["note"] = "Running. Nothing has been checked yet."
                self._move(job, "running", "Running in the isolated worker.")
            self._finish(row, *self._run(job["target_id"], job["check_kind"], row["stop"]))

    def _run(self, target_id, check_kind, stop):
        from studio.isolated import TooMuch, Unavailable
        try:
            result = self._runner(target_id, check_kind, stop)
            state, reason, layers = result["state"], result["reason"], set(result["layers"])
            if state not in TRANSITIONS["running"] or state == "cancelled" or type(reason) is not str or not layers <= set(LAYERS):
                raise ValueError
            return state, reason, layers, result
        except TooMuch as exc:
            return "timeout", str(exc), set(), None
        except Unavailable as exc:
            return "unavailable", str(exc), set(), None
        except Exception:                                   # no detail: it may name a path of this machine
            return "unavailable", "The worker failed. Nothing is concluded.", set(), None

    def _finish(self, row, state, reason, layers, result) -> None:
        with self._lock:
            job = row["job"]
            if job["state"] != "running":                   # cancelled meanwhile: its result does not count
                return
            if result is not None:
                payload = {"schema": "crust/verification-manifest/v1", "target_id": job["target_id"],
                           "check_kind": job["check_kind"], "result": result}
                manifest = {"schema": "crust/verification-artifact/v2", "kind": "manifest", "is_proof": False,
                            "artifact_id": "sha256:" + _canonical_sha256(payload), "retention_seconds": RETENTION_SECONDS,
                            "created_at": _now_iso(), "payload": payload,
                            "note": "This Studio's own record of what it ran. The hash names it; it does not make it true."}
                row["artifacts"].append(manifest)
                job["manifest_artifact_id"] = manifest["artifact_id"]
            job["verification_layers"].update(dict.fromkeys(layers if state == "verified_scoped" else (), True))
            job["worker"].pop("note", None)
            self._move(job, state, reason)

    def _find(self, caller: Caller, job_id) -> dict:
        owner = self._owner(caller)
        if type(job_id) is not str or not job_id.startswith("vj_"):
            raise ValueError("Invalid job_id.")
        self._expire()
        row = self._jobs.get(job_id)
        if row is None or row["owner"] != owner:
            raise KeyError("Job not found.")
        return row

    def prepare_job(self, caller: Caller, *, target_id: str, check_kind: str = "receipt_reproof") -> dict:
        owner = self._owner(caller)
        if type(target_id) is not str or target_id not in CURATED_TARGETS:
            raise ValueError("Unsupported or unknown target_id; arbitrary paths/URLs/sources are refused.")
        if type(check_kind) is not str or check_kind not in CHECKS:
            raise ValueError("Unsupported check_kind.")
        if target_id not in CHECKS[check_kind]:
            raise ValueError(f"{check_kind} does not apply to {target_id}.")
        payload = {"target_id": target_id, "check_kind": check_kind}
        artifact_id = "sha256:" + _canonical_sha256(payload)
        worker = dict(NO_WORKER) if self._runner is None else {"connected": True, "note": "Waiting for the isolated worker. Nothing has been checked yet."}
        now, job_id = _now_iso(), f"vj_{uuid.uuid4().hex}"
        job = {
            "schema": "crust/verification-job/v2",
            "job_id": job_id,
            "target_id": target_id,
            "check_kind": check_kind,
            "state": "queued",
            "reason": worker["note"],
            "created_at": now,
            "updated_at": now,
            "worker": worker,
            "request_artifact_id": artifact_id,
            "manifest_artifact_id": None,
            "verification_layers": dict.fromkeys(LAYERS, False),
        }
        artifact = {"schema": "crust/verification-artifact/v2", "artifact_id": artifact_id, "kind": "request",
                    "is_proof": False, "retention_seconds": RETENTION_SECONDS, "created_at": now, "payload": payload}
        with self._lock:
            self._expire()
            mine = [r for r in self._jobs.values() if r["owner"] == owner and r["job"]["state"] in TRANSITIONS]
            if len(mine) >= self._max_active:
                raise ValueError(f"Too many open jobs ({self._max_active}). Cancel one first.")
            if len(self._jobs) >= self._max_jobs:
                raise ValueError("The job list is full. Try again later.")
            self._jobs[job_id] = {"owner": owner, "made": self._clock(), "job": job,
                                  "artifacts": [artifact], "stop": threading.Event()}
            self._work.notify()
            return copy.deepcopy(job)

    def get_job(self, caller: Caller, *, job_id: str) -> dict:
        with self._lock:
            return copy.deepcopy(self._find(caller, job_id)["job"])

    def list_jobs(self, caller: Caller) -> list[dict]:
        owner = self._owner(caller)
        with self._lock:
            self._expire()
            return [copy.deepcopy(r["job"]) for r in self._jobs.values() if r["owner"] == owner]

    def cancel_job(self, caller: Caller, *, job_id: str) -> dict:
        """Cancelling a job that has ended changes nothing."""
        with self._lock:
            row = self._find(caller, job_id)
            job = row["job"]
            if job["state"] in TRANSITIONS:
                self._move(job, "cancelled", "Cancelled by its caller.")
                row["stop"].set()
            return copy.deepcopy(job)

    @staticmethod
    def _move(job: dict, state: str, reason: str) -> None:
        if state not in TRANSITIONS.get(job["state"], ()):
            raise ValueError(f"A job cannot go from {job['state']} to {state}.")
        job.update(state=state, reason=reason, updated_at=_now_iso())

    def get_artifact(self, caller: Caller, *, artifact_id: str) -> dict:
        owner = self._owner(caller)
        if type(artifact_id) is not str or not artifact_id.startswith("sha256:"):
            raise ValueError("Invalid artifact_id.")
        with self._lock:
            self._expire()
            for row in self._jobs.values():
                for artifact in row["artifacts"] if row["owner"] == owner else ():
                    if artifact["artifact_id"] == artifact_id:
                        return copy.deepcopy(artifact)
        raise KeyError("Artifact not found.")


DEFAULT_MANAGER = VerificationJobManager()

__all__ = ["DEFAULT_MANAGER", "NO_WORKER", "NotAllowed", "VerificationJobManager"]
