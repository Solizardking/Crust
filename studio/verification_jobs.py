"""Local prototype asynchronous verification job manager (Section 3B).

Designed for isolated, unprivileged execution from a pinned prebuilt image with
no network, no secrets, read-only root, bounded CPU/memory/time/output/files,
per-principal quota, and strict tenant isolation.

This local prototype NEVER evaluates arbitrary Lean/Rust/C in the web process,
NEVER deploys, and NEVER invokes paid E2B/Aristotle services.
"""
from __future__ import annotations

from datetime import datetime, timezone
import hashlib
import json
import threading
import uuid

VALID_STATES = frozenset({
    "queued",
    "running",
    "verified_scoped",
    "disproved",
    "refused",
    "timeout",
    "unavailable",
    "cancelled",
})

SANDBOX_PROFILE = {
    "mode": "local_prototype_only",
    "worker_image": "crust-verifier-sandbox@sha256:pinned-prebuilt-placeholder",
    "unprivileged_uid": 65534,
    "network_disabled": True,
    "read_only_root": True,
    "host_mounts_allowed": False,
    "secrets_injected": False,
    "max_cpu_seconds": 30,
    "max_memory_mb": 512,
    "max_wall_seconds": 45,
    "max_output_bytes": 262_144,
    "max_files": 64,
    "refuse_unpinned_dependencies": True,
    "refuse_build_scripts": True,
    "refuse_external_tactics": True,
    "paid_e2b_or_aristotle_enabled": False,
    "can_deploy": False,
    "note": "Lean tactics can execute arbitrary code; text filtering is NOT a sandbox. Arbitrary source requires OS/container isolation.",
}

MAX_JOBS_PER_PRINCIPAL = 10
RETENTION_SECONDS = 3600

CURATED_TARGETS = frozenset({
    "sbpf-hello",
    "sbpf-counter",
    "sbpf-canary",
    "sbpf-finance",
    "lean-once",
    "lean-exact-canary",
    "lean-agent-constitution",
})


def _now_iso() -> str:
    return datetime.now(timezone.utc).replace(microsecond=0).isoformat().replace("+00:00", "Z")


def _canonical_sha256(obj: object) -> str:
    raw = json.dumps(obj, sort_keys=True, separators=(",", ":"), ensure_ascii=True).encode("utf-8")
    return hashlib.sha256(raw).hexdigest()


class VerificationJobManager:
    """In-memory bounded job manager with tenant isolation and content-addressed artifacts."""

    def __init__(self, max_per_principal: int = MAX_JOBS_PER_PRINCIPAL):
        self._lock = threading.Lock()
        self._max_per_principal = max_per_principal
        self._jobs: dict[str, dict] = {}
        self._artifacts: dict[str, dict] = {}

    def _validate_principal(self, principal: str) -> str:
        if type(principal) is not str or not 1 <= len(principal) <= 128 or any(c.isspace() for c in principal):
            raise ValueError("principal must be a non-empty identifier without whitespace.")
        return principal

    def prepare_job(self, *, principal: str, target_id: str, check_kind: str = "receipt_reproof",
                    unpinned_deps: bool = False, custom_tactics: bool = False) -> dict:
        principal = self._validate_principal(principal)
        if type(target_id) is not str or target_id not in CURATED_TARGETS:
            raise ValueError("Unsupported or unknown target_id; arbitrary paths/URLs/sources are refused.")
        if check_kind not in ("receipt_reproof", "lean_kernel", "elf_abi_check"):
            raise ValueError("Unsupported check_kind.")
        if unpinned_deps or custom_tactics:
            job_id = f"vj_{uuid.uuid4().hex[:16]}"
            job = {
                "schema": "crust/verification-job/v1",
                "job_id": job_id,
                "principal": principal,
                "target_id": target_id,
                "check_kind": check_kind,
                "state": "refused",
                "reason": "Unpinned dependencies, build scripts, or external Lean tactics are refused.",
                "created_at": _now_iso(),
                "updated_at": _now_iso(),
                "sandbox_profile": SANDBOX_PROFILE,
                "artifact_id": None,
                "verification_layers": {
                    "source_identity": False,
                    "theorem_statement": False,
                    "lean_kernel": False,
                    "lowering_refinement": False,
                    "elf_correspondence": False,
                    "runtime_parity": False,
                    "deployment_readback": False,
                },
            }
            with self._lock:
                self._jobs[job_id] = job
            return dict(job)

        with self._lock:
            active = sum(
                1 for j in self._jobs.values()
                if j["principal"] == principal and j["state"] in ("queued", "running")
            )
            if active >= self._max_per_principal:
                raise ValueError(f"Per-principal active job quota exceeded ({self._max_per_principal}).")

            job_id = f"vj_{uuid.uuid4().hex[:16]}"
            artifact_payload = {
                "target_id": target_id,
                "check_kind": check_kind,
                "sandbox_profile_sha256": _canonical_sha256(SANDBOX_PROFILE),
                "reproduce_command": f"python3 -m studio.formal_verify_mcp --target {target_id}",
            }
            artifact_id = "sha256:" + _canonical_sha256(artifact_payload)
            self._artifacts[artifact_id] = {
                "artifact_id": artifact_id,
                "principal": principal,
                "retention_seconds": RETENTION_SECONDS,
                "created_at": _now_iso(),
                "payload": artifact_payload,
            }
            job = {
                "schema": "crust/verification-job/v1",
                "job_id": job_id,
                "principal": principal,
                "target_id": target_id,
                "check_kind": check_kind,
                "state": "queued",
                "reason": "Queued for local isolated verification worker (prototype; no remote execution or deployment).",
                "created_at": _now_iso(),
                "updated_at": _now_iso(),
                "sandbox_profile": SANDBOX_PROFILE,
                "artifact_id": artifact_id,
                "verification_layers": {
                    "source_identity": True,
                    "theorem_statement": target_id.startswith("lean-"),
                    "lean_kernel": False,
                    "lowering_refinement": False,
                    "elf_correspondence": target_id.startswith("sbpf-"),
                    "runtime_parity": False,
                    "deployment_readback": False,
                },
            }
            self._jobs[job_id] = job
            return dict(job)

    def get_job(self, *, principal: str, job_id: str) -> dict:
        principal = self._validate_principal(principal)
        if type(job_id) is not str or not job_id.startswith("vj_"):
            raise ValueError("Invalid job_id.")
        with self._lock:
            job = self._jobs.get(job_id)
            if job is None or job["principal"] != principal:
                raise KeyError("Job not found for this principal.")
            return dict(job)

    def list_jobs(self, *, principal: str) -> list[dict]:
        principal = self._validate_principal(principal)
        with self._lock:
            return [dict(j) for j in self._jobs.values() if j["principal"] == principal]

    def cancel_job(self, *, principal: str, job_id: str) -> dict:
        principal = self._validate_principal(principal)
        with self._lock:
            job = self._jobs.get(job_id)
            if job is None or job["principal"] != principal:
                raise KeyError("Job not found for this principal.")
            if job["state"] in ("queued", "running"):
                job["state"] = "cancelled"
                job["reason"] = "Cancelled by principal."
                job["updated_at"] = _now_iso()
            return dict(job)

    def transition(self, *, job_id: str, new_state: str, reason: str = "") -> dict:
        if new_state not in VALID_STATES:
            raise ValueError("Invalid job state.")
        with self._lock:
            job = self._jobs.get(job_id)
            if job is None:
                raise KeyError("Job not found.")
            job["state"] = new_state
            if reason:
                job["reason"] = reason
            job["updated_at"] = _now_iso()
            return dict(job)

    def get_artifact(self, *, principal: str, artifact_id: str) -> dict:
        principal = self._validate_principal(principal)
        if type(artifact_id) is not str or not artifact_id.startswith("sha256:"):
            raise ValueError("Invalid artifact_id.")
        with self._lock:
            art = self._artifacts.get(artifact_id)
            if art is None or art["principal"] != principal:
                raise KeyError("Artifact not found for this principal.")
            return dict(art)


DEFAULT_MANAGER = VerificationJobManager()
