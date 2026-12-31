"""Deterministic policy controller, fail-closed validators, and transactional CAS journal
for Crust Solana Software Factory (M0/M1).

Reuses:
- Status vocabulary and fail-closed anti-elevation pattern from
  lean-solana-client/research/crust-integration/bridge/evidence_schema.py (crust/lean-client-evidence/v1).
- SQLite WAL BEGIN IMMEDIATE CAS + hash-chained event journal pattern from
  research/agent-kit/journal.py and manifest_validator.py.
"""
from __future__ import annotations

import hashlib
import json
import re
import sqlite3
import time
from dataclasses import dataclass
from pathlib import Path
from typing import Any

JOB_SCHEMA = "crust/factory-job/v1"
PASSPORT_SCHEMA = "crust/factory-passport/v1"
EVIDENCE_VOCABULARY_SCHEMA = "crust/lean-client-evidence/v1"

ALLOWED_EVIDENCE_STATUSES = frozenset({
    "observed",
    "trusted_rpc",
    "locally_replayed",
    "independently_matched",
    "kernel_checked",
    "authenticated",
    "unsupported",
    "blocked",
    "not_run",
})

ALLOWED_GATE_VERDICTS = frozenset({
    "passed",
    "refused",
    "failed",
    "unresolved",
    "unsupported",
    "not_run",
    "blocked",
})

PIPELINE_STATES = (
    "IDEA",
    "SPECIFIED",
    "PLAN_REVIEWED",
    "BUILD_QUEUED",
    "BUILT",
    "CHECKED",
    "REFERENCE_REPLAYED",
    "INDEPENDENT_REVIEWED",
    "RELEASE_CANDIDATE",
    "OWNER_RELEASE_REVIEW",
)

TERMINAL_OR_PAUSE_STATES = frozenset({
    "refused",
    "failed",
    "unresolved",
    "unsupported",
    "cancelled",
    "blocked",
    "superseded",
})

ALL_STATES = frozenset(PIPELINE_STATES) | TERMINAL_OR_PAUSE_STATES

ALLOWED_TRANSITIONS: dict[str, frozenset[str]] = {
    "IDEA": frozenset({"SPECIFIED"}) | TERMINAL_OR_PAUSE_STATES,
    "SPECIFIED": frozenset({"PLAN_REVIEWED"}) | TERMINAL_OR_PAUSE_STATES,
    "PLAN_REVIEWED": frozenset({"BUILD_QUEUED"}) | TERMINAL_OR_PAUSE_STATES,
    "BUILD_QUEUED": frozenset({"BUILT"}) | TERMINAL_OR_PAUSE_STATES,
    "BUILT": frozenset({"CHECKED"}) | TERMINAL_OR_PAUSE_STATES,
    "CHECKED": frozenset({"REFERENCE_REPLAYED"}) | TERMINAL_OR_PAUSE_STATES,
    "REFERENCE_REPLAYED": frozenset({"INDEPENDENT_REVIEWED"}) | TERMINAL_OR_PAUSE_STATES,
    "INDEPENDENT_REVIEWED": frozenset({"RELEASE_CANDIDATE"}) | TERMINAL_OR_PAUSE_STATES,
    "RELEASE_CANDIDATE": frozenset({"OWNER_RELEASE_REVIEW"}) | TERMINAL_OR_PAUSE_STATES,
    "OWNER_RELEASE_REVIEW": TERMINAL_OR_PAUSE_STATES,
    # Recovery from blocked/failed/cancelled only via explicit superseded or re-queued
    "blocked": frozenset({"BUILD_QUEUED", "cancelled", "superseded"}),
    "failed": frozenset({"BUILD_QUEUED", "superseded"}),
    "cancelled": frozenset({"superseded"}),
    "refused": frozenset({"superseded"}),
    "unresolved": frozenset({"superseded"}),
    "unsupported": frozenset({"superseded"}),
    "superseded": frozenset(),
}

ALLOWED_DELIVERABLES = frozenset({
    "program",
    "idl",
    "client",
    "proof_receipt",
    "model_receipt",
    "runtime_receipt",
})

ALLOWED_GATES = frozenset({
    "source_pinned",
    "bytecode_checked",
    "model_checked",
    "reference_replayed",
    "independent_review",
})

ALLOWED_TEMPLATES = frozenset({"agent-budget"})

_SHA256_RE = re.compile(r"^[0-9a-f]{64}$")
_GIT_SHA_RE = re.compile(r"^[0-9a-f]{40}$")
_JOB_ID_RE = re.compile(r"^[a-zA-Z0-9][a-zA-Z0-9_.-]{1,63}$")
_REL_PATH_RE = re.compile(r"^(?!.*(?:^|/)..?(?:/|$))[A-Za-z0-9_.-]+(?:/[A-Za-z0-9_.-]+)*$")

GENESIS_CHAIN_HASH = "0" * 64


class FactoryValidationError(ValueError):
    """Raised on any schema, policy, anti-elevation, or integrity violation."""


class StateTransitionError(ValueError):
    """Raised when an illegal pipeline state transition is attempted."""


class DuplicateJobError(ValueError):
    """Raised when a job_id is reused with a different manifest digest."""


class LeaseError(RuntimeError):
    """Raised when a worker cannot acquire, renew, or commit under a valid lease."""


class IsolationUnavailableError(RuntimeError):
    """Raised when OS-level network isolation cannot be established (fail closed)."""


def canonical_bytes(value: Any) -> bytes:
    return json.dumps(value, sort_keys=True, separators=(",", ":"), ensure_ascii=True).encode("utf-8")


def canonical_pretty(value: Any) -> str:
    return json.dumps(value, indent=2, sort_keys=True, ensure_ascii=True) + "\n"


def sha256_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def sha256_json(value: Any) -> str:
    return sha256_bytes(canonical_bytes(value))


def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(65536), b""):
            h.update(chunk)
    return h.hexdigest()


def _check_rel_path(val: Any, field: str) -> str:
    if not isinstance(val, str) or not _REL_PATH_RE.fullmatch(val):
        raise FactoryValidationError(f"{field}: must be a safe relative path without '..' (got {val!r})")
    return val


def _check_sha256(val: Any, field: str) -> str:
    if not isinstance(val, str) or not _SHA256_RE.fullmatch(val):
        raise FactoryValidationError(f"{field}: must be a 64-hex lowercase sha256 (got {val!r})")
    return val


def _check_git_sha(val: Any, field: str) -> str:
    if not isinstance(val, str) or not _GIT_SHA_RE.fullmatch(val):
        raise FactoryValidationError(f"{field}: must be a 40-hex lowercase git sha (got {val!r})")
    return val


def validate_job_manifest(manifest: Any) -> dict[str, Any]:
    """Fail-closed validation of a crust/factory-job/v1 manifest."""
    if not isinstance(manifest, dict):
        raise FactoryValidationError("manifest must be a JSON object")

    required_keys = {
        "schema",
        "job_id",
        "mode",
        "template",
        "source",
        "spec_path",
        "spec_sha256",
        "toolchain",
        "policy",
        "deliverables",
        "gates",
    }
    optional_keys = {"lean_model", "fixtures"}
    unknown = set(manifest.keys()) - (required_keys | optional_keys)
    if unknown:
        raise FactoryValidationError(f"unknown top-level manifest keys: {sorted(unknown)}")
    missing = required_keys - set(manifest.keys())
    if missing:
        raise FactoryValidationError(f"missing required manifest keys: {sorted(missing)}")

    if manifest["schema"] != JOB_SCHEMA:
        raise FactoryValidationError(f"unexpected schema {manifest['schema']!r}; expected {JOB_SCHEMA!r}")
    if not isinstance(manifest["job_id"], str) or not _JOB_ID_RE.fullmatch(manifest["job_id"]):
        raise FactoryValidationError(f"invalid job_id: {manifest['job_id']!r}")
    if manifest["mode"] != "offline":
        raise FactoryValidationError(f"unsupported mode {manifest['mode']!r}; M0/M1 permits 'offline' only")
    if manifest["template"] not in ALLOWED_TEMPLATES:
        raise FactoryValidationError(f"unsupported template {manifest['template']!r}")

    # Source pin validation
    src = manifest["source"]
    if not isinstance(src, dict):
        raise FactoryValidationError("source must be an object")
    src_req = {"repository", "commit", "tree_sha", "program_path", "program_sha256"}
    src_opt = {"network_target"}
    if set(src.keys()) - (src_req | src_opt):
        raise FactoryValidationError(f"unknown source keys: {sorted(set(src.keys()) - (src_req | src_opt))}")
    if src_req - set(src.keys()):
        raise FactoryValidationError(f"missing source keys: {sorted(src_req - set(src.keys()))}")
    if not isinstance(src["repository"], str) or len(src["repository"]) < 3:
        raise FactoryValidationError("source.repository must be a non-empty string")
    _check_git_sha(src["commit"], "source.commit")
    _check_git_sha(src["tree_sha"], "source.tree_sha")
    _check_rel_path(src["program_path"], "source.program_path")
    _check_sha256(src["program_sha256"], "source.program_sha256")
    net_target = src.get("network_target", "both")
    if net_target not in ("devnet", "mainnet", "both"):
        raise FactoryValidationError(f"source.network_target must be devnet|mainnet|both (got {net_target!r})")

    # Spec pin
    _check_rel_path(manifest["spec_path"], "spec_path")
    _check_sha256(manifest["spec_sha256"], "spec_sha256")

    # Optional Lean model pin
    lm = manifest.get("lean_model")
    if lm is not None:
        if not isinstance(lm, dict):
            raise FactoryValidationError("lean_model must be an object or null")
        lm_req = {"path", "sha256", "theorems", "allowed_axioms"}
        if set(lm.keys()) != lm_req:
            raise FactoryValidationError(f"lean_model must have exact keys {sorted(lm_req)}")
        _check_rel_path(lm["path"], "lean_model.path")
        _check_sha256(lm["sha256"], "lean_model.sha256")
        if not isinstance(lm["theorems"], list) or not lm["theorems"] or not all(isinstance(t, str) and t for t in lm["theorems"]):
            raise FactoryValidationError("lean_model.theorems must be a non-empty list of strings")
        if not isinstance(lm["allowed_axioms"], list) or not all(isinstance(a, str) for a in lm["allowed_axioms"]):
            raise FactoryValidationError("lean_model.allowed_axioms must be a list of strings")

    # Optional fixtures pin
    fx = manifest.get("fixtures")
    if fx is not None:
        if not isinstance(fx, dict) or set(fx.keys()) != {"path", "sha256"}:
            raise FactoryValidationError("fixtures must be an object with exact keys path, sha256")
        _check_rel_path(fx["path"], "fixtures.path")
        _check_sha256(fx["sha256"], "fixtures.sha256")

    # Toolchain pins
    tc = manifest["toolchain"]
    tc_req = {"crust_commit", "lean_version", "z3_version", "agave_commit"}
    if not isinstance(tc, dict) or set(tc.keys()) != tc_req:
        raise FactoryValidationError(f"toolchain must have exact keys {sorted(tc_req)}")
    _check_git_sha(tc["crust_commit"], "toolchain.crust_commit")
    if tc["lean_version"] is not None and not isinstance(tc["lean_version"], str):
        raise FactoryValidationError("toolchain.lean_version must be string or null")
    if not isinstance(tc["z3_version"], str) or not tc["z3_version"]:
        raise FactoryValidationError("toolchain.z3_version must be a non-empty string")
    if tc["agave_commit"] is not None and not isinstance(tc["agave_commit"], str):
        raise FactoryValidationError("toolchain.agave_commit must be string or null")

    # Policy boundary (fail closed on live writes or network)
    pol = manifest["policy"]
    pol_req = {"network", "allow_sign", "allow_broadcast", "max_cpu_seconds", "max_log_bytes"}
    if not isinstance(pol, dict) or set(pol.keys()) != pol_req:
        raise FactoryValidationError(f"policy must have exact keys {sorted(pol_req)}")
    if pol["network"] != "off":
        raise FactoryValidationError(f"policy.network must be 'off' in M0/M1 (got {pol['network']!r})")
    if pol["allow_sign"] is not False:
        raise FactoryValidationError("policy.allow_sign must be false in M0/M1; signing requires human authority")
    if pol["allow_broadcast"] is not False:
        raise FactoryValidationError("policy.allow_broadcast must be false in M0/M1; broadcast is prohibited")
    if type(pol["max_cpu_seconds"]) is not int or not (5 <= pol["max_cpu_seconds"] <= 600):
        raise FactoryValidationError("policy.max_cpu_seconds must be an integer between 5 and 600")
    if type(pol["max_log_bytes"]) is not int or not (4096 <= pol["max_log_bytes"] <= 2097152):
        raise FactoryValidationError("policy.max_log_bytes must be an integer between 4096 and 2097152")

    # Deliverables & gates
    deliv = manifest["deliverables"]
    if not isinstance(deliv, list) or not deliv or len(set(deliv)) != len(deliv):
        raise FactoryValidationError("deliverables must be a non-empty list of unique strings")
    if set(deliv) - ALLOWED_DELIVERABLES:
        raise FactoryValidationError(f"unknown deliverables: {sorted(set(deliv) - ALLOWED_DELIVERABLES)}")

    gates = manifest["gates"]
    if not isinstance(gates, list) or not gates or len(set(gates)) != len(gates):
        raise FactoryValidationError("gates must be a non-empty list of unique strings")
    if set(gates) - ALLOWED_GATES:
        raise FactoryValidationError(f"unknown gates: {sorted(set(gates) - ALLOWED_GATES)}")

    return manifest


def compute_passport_content_sha256(passport: dict[str, Any]) -> str:
    """Deterministic content digest independent of run timestamps and host environment."""
    normalized = {
        k: v
        for k, v in passport.items()
        if k not in ("content_sha256", "environment_evidence")
    }
    return sha256_json(normalized)


def validate_passport(passport: Any) -> dict[str, Any]:
    """Fail-closed validation of a crust/factory-passport/v1 receipt with anti-elevation checks."""
    if not isinstance(passport, dict):
        raise FactoryValidationError("passport must be a JSON object")

    required_keys = {
        "schema",
        "evidence_vocabulary_schema",
        "job_id",
        "job_sha256",
        "policy_sha256",
        "state",
        "release_candidate",
        "source",
        "spec_sha256",
        "artifacts",
        "gates",
        "executable_proof",
        "model_proof",
        "runtime_replay",
        "independent_review",
        "human_approval",
        "event_chain_head_sha256",
        "refusal_grounds",
        "verification_commands",
        "limits",
        "content_sha256",
        "environment_evidence",
    }
    missing = required_keys - set(passport.keys())
    if missing:
        raise FactoryValidationError(f"passport missing required keys: {sorted(missing)}")
    unknown = set(passport.keys()) - required_keys
    if unknown:
        raise FactoryValidationError(f"passport has unknown keys: {sorted(unknown)}")

    if passport["schema"] != PASSPORT_SCHEMA:
        raise FactoryValidationError(f"unexpected passport schema {passport['schema']!r}")
    if passport["evidence_vocabulary_schema"] != EVIDENCE_VOCABULARY_SCHEMA:
        raise FactoryValidationError(
            f"unexpected evidence_vocabulary_schema {passport['evidence_vocabulary_schema']!r}"
        )
    if passport["state"] not in ALL_STATES:
        raise FactoryValidationError(f"invalid pipeline state {passport['state']!r}")
    if type(passport["release_candidate"]) is not bool:
        raise FactoryValidationError("release_candidate must be a bool")

    _check_sha256(passport["job_sha256"], "job_sha256")
    _check_sha256(passport["policy_sha256"], "policy_sha256")
    _check_sha256(passport["spec_sha256"], "spec_sha256")
    _check_sha256(passport["event_chain_head_sha256"], "event_chain_head_sha256")
    _check_sha256(passport["content_sha256"], "content_sha256")

    # Deterministic content hash check
    expected_content_sha = compute_passport_content_sha256(passport)
    if passport["content_sha256"] != expected_content_sha:
        raise FactoryValidationError(
            f"passport content_sha256 mismatch: stored {passport['content_sha256']}, "
            f"computed {expected_content_sha}"
        )

    # Validate section evidence statuses
    for section in ("executable_proof", "model_proof", "runtime_replay", "independent_review"):
        sec = passport[section]
        if not isinstance(sec, dict):
            raise FactoryValidationError(f"{section} must be an object")
        st = sec.get("status")
        if st not in ALLOWED_EVIDENCE_STATUSES:
            raise FactoryValidationError(f"{section}.status {st!r} is not in ALLOWED_EVIDENCE_STATUSES")

    # Anti-elevation 1: model proof NEVER implies program equivalence
    mp = passport["model_proof"]
    if mp.get("implies_program_equivalence") is not False:
        raise FactoryValidationError(
            "silent elevation rejected: model_proof.implies_program_equivalence must be false"
        )

    # Anti-elevation 2: independent_review cannot be self-declared or byte-only
    ir = passport["independent_review"]
    env = passport["environment_evidence"]
    if ir["status"] == "independently_matched":
        if ir.get("verification_mode") != "full_recheck":
            raise FactoryValidationError(
                "silent elevation rejected: independently_matched requires verification_mode='full_recheck', "
                "not offline byte check alone"
            )
        orig_runner = env.get("runner_id") if isinstance(env, dict) else None
        indep_runner = ir.get("runner_id")
        if not indep_runner or indep_runner == orig_runner:
            raise FactoryValidationError(
                "silent elevation rejected: independent_review.runner_id must be distinct from original runner_id"
            )

    # Validate gates & anti-elevation 3: unknown/not_run/failed never count as release_candidate
    gates = passport["gates"]
    if not isinstance(gates, dict) or not gates:
        raise FactoryValidationError("gates must be a non-empty object")
    for gname, gval in gates.items():
        if gname not in ALLOWED_GATES:
            raise FactoryValidationError(f"unknown gate {gname!r}")
        if not isinstance(gval, dict) or gval.get("verdict") not in ALLOWED_GATE_VERDICTS:
            raise FactoryValidationError(f"invalid gate entry for {gname!r}: {gval!r}")
        if gval.get("evidence_status") not in ALLOWED_EVIDENCE_STATUSES:
            raise FactoryValidationError(f"invalid gate evidence_status for {gname!r}: {gval!r}")

    if passport["release_candidate"]:
        non_passing = [g for g, v in gates.items() if v["verdict"] != "passed"]
        if non_passing:
            raise FactoryValidationError(
                f"silent elevation rejected: release_candidate=true with non-passing gates {non_passing}"
            )
        if passport["state"] not in ("RELEASE_CANDIDATE", "OWNER_RELEASE_REVIEW"):
            raise FactoryValidationError(
                f"silent elevation rejected: release_candidate=true incompatible with state {passport['state']!r}"
            )
        if passport["refusal_grounds"]:
            raise FactoryValidationError(
                "silent elevation rejected: release_candidate=true with non-empty refusal_grounds"
            )
        net_iso = env.get("network_isolation") if isinstance(env, dict) else None
        if not isinstance(net_iso, dict) or net_iso.get("enforced") is not True:
            raise FactoryValidationError(
                "silent elevation rejected: release_candidate=true requires environment_evidence.network_isolation.enforced=true"
            )

    # Anti-elevation 4: human approval must be hash-bound and non-agent-generated
    ha = passport["human_approval"]
    if ha is not None:
        if not isinstance(ha, dict):
            raise FactoryValidationError("human_approval must be an object or null")
        if ha.get("agent_generated") is not False:
            raise FactoryValidationError(
                "silent elevation rejected: human_approval cannot be agent-generated"
            )
        if not isinstance(ha.get("approver_id"), str) or not ha["approver_id"]:
            raise FactoryValidationError("human_approval.approver_id must be a non-empty string")
        elf_sha = passport["artifacts"].get("program_so", {}).get("sha256")
        expected_bindings = {
            "job_sha256": passport["job_sha256"],
            "source_commit": passport["source"].get("commit"),
            "tree_sha": passport["source"].get("tree_sha"),
            "spec_sha256": passport["spec_sha256"],
            "policy_sha256": passport["policy_sha256"],
            "elf_sha256": elf_sha,
        }
        for k, exp in expected_bindings.items():
            if ha.get(k) != exp:
                raise FactoryValidationError(
                    f"human_approval invalidated: {k} mismatch (approval has {ha.get(k)!r}, passport has {exp!r})"
                )

    if not isinstance(passport["limits"], list) or not passport["limits"]:
        raise FactoryValidationError("limits must be a non-empty list of strings")

    return passport


@dataclass(frozen=True)
class Lease:
    job_id: str
    worker_id: str
    lease_id: str
    acquired_at: float
    expires_at: float


class FactoryJournal:
    """Transactional SQLite WAL CAS journal for M0/M1 job state, worker leases, and event chains."""

    def __init__(self, db_path: Path):
        self.db_path = Path(db_path)
        self.db_path.parent.mkdir(parents=True, exist_ok=True)
        self._init_db()

    def _connect(self) -> sqlite3.Connection:
        conn = sqlite3.connect(str(self.db_path), timeout=30.0, isolation_level=None)
        conn.row_factory = sqlite3.Row
        conn.execute("PRAGMA journal_mode=WAL;")
        conn.execute("PRAGMA synchronous=FULL;")
        conn.execute("PRAGMA foreign_keys=ON;")
        return conn

    def _init_db(self) -> None:
        conn = self._connect()
        try:
            conn.executescript(
                """
                CREATE TABLE IF NOT EXISTS jobs (
                    job_id TEXT PRIMARY KEY,
                    job_sha256 TEXT NOT NULL,
                    policy_sha256 TEXT NOT NULL,
                    source_commit TEXT NOT NULL,
                    tree_sha TEXT NOT NULL,
                    spec_sha256 TEXT NOT NULL,
                    state TEXT NOT NULL,
                    event_chain_head TEXT NOT NULL,
                    manifest_json TEXT NOT NULL,
                    created_at REAL NOT NULL,
                    updated_at REAL NOT NULL
                );

                CREATE TABLE IF NOT EXISTS leases (
                    job_id TEXT PRIMARY KEY REFERENCES jobs(job_id),
                    worker_id TEXT NOT NULL,
                    lease_id TEXT NOT NULL,
                    acquired_at REAL NOT NULL,
                    expires_at REAL NOT NULL
                );

                CREATE TABLE IF NOT EXISTS events (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    job_id TEXT NOT NULL REFERENCES jobs(job_id),
                    seq INTEGER NOT NULL,
                    from_state TEXT NOT NULL,
                    to_state TEXT NOT NULL,
                    source_commit TEXT NOT NULL,
                    tree_sha TEXT NOT NULL,
                    spec_sha256 TEXT NOT NULL,
                    artifact_hashes_json TEXT NOT NULL,
                    scope TEXT NOT NULL,
                    runner_id TEXT NOT NULL,
                    note TEXT NOT NULL,
                    prev_event_sha256 TEXT NOT NULL,
                    event_sha256 TEXT NOT NULL,
                    UNIQUE(job_id, seq)
                );

                CREATE TABLE IF NOT EXISTS approvals (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    job_id TEXT NOT NULL REFERENCES jobs(job_id),
                    approver_id TEXT NOT NULL,
                    job_sha256 TEXT NOT NULL,
                    source_commit TEXT NOT NULL,
                    tree_sha TEXT NOT NULL,
                    spec_sha256 TEXT NOT NULL,
                    policy_sha256 TEXT NOT NULL,
                    elf_sha256 TEXT NOT NULL,
                    scope TEXT NOT NULL,
                    approved_at REAL NOT NULL,
                    revoked INTEGER NOT NULL DEFAULT 0,
                    revoked_reason TEXT
                );
                """
            )
        finally:
            conn.close()

    def register_job(self, manifest: dict[str, Any], runner_id: str) -> tuple[str, bool]:
        """Idempotently register a validated job. Returns (job_sha256, already_existed).

        Raises DuplicateJobError if job_id exists with a different manifest digest.
        """
        validate_job_manifest(manifest)
        job_id = manifest["job_id"]
        job_sha = sha256_json(manifest)
        policy_sha = sha256_json(manifest["policy"])
        now = time.time()

        conn = self._connect()
        try:
            conn.execute("BEGIN IMMEDIATE")
            row = conn.execute("SELECT job_sha256 FROM jobs WHERE job_id = ?", (job_id,)).fetchone()
            if row is not None:
                if row["job_sha256"] != job_sha:
                    conn.execute("ROLLBACK")
                    raise DuplicateJobError(
                        f"job_id {job_id!r} already registered with digest {row['job_sha256']}, "
                        f"refusing conflicting digest {job_sha}"
                    )
                conn.execute("COMMIT")
                return job_sha, True

            conn.execute(
                """
                INSERT INTO jobs (
                    job_id, job_sha256, policy_sha256, source_commit, tree_sha,
                    spec_sha256, state, event_chain_head, manifest_json, created_at, updated_at
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    job_id,
                    job_sha,
                    policy_sha,
                    manifest["source"]["commit"],
                    manifest["source"]["tree_sha"],
                    manifest["spec_sha256"],
                    "IDEA",
                    GENESIS_CHAIN_HASH,
                    canonical_pretty(manifest),
                    now,
                    now,
                ),
            )
            conn.execute("COMMIT")
            return job_sha, False
        except Exception:
            if conn.in_transaction:
                conn.execute("ROLLBACK")
            raise
        finally:
            conn.close()

    def get_job(self, job_id: str) -> dict[str, Any] | None:
        conn = self._connect()
        try:
            row = conn.execute("SELECT * FROM jobs WHERE job_id = ?", (job_id,)).fetchone()
            return dict(row) if row is not None else None
        finally:
            conn.close()

    def acquire_lease(self, job_id: str, worker_id: str, ttl_seconds: float = 120.0, now: float | None = None) -> Lease:
        """Atomically acquire a worker lease for job_id, reclaiming any expired lease."""
        ts = time.time() if now is None else now
        lease_id = sha256_json({"job_id": job_id, "worker_id": worker_id, "ts": ts})[:24]
        expires = ts + ttl_seconds
        conn = self._connect()
        try:
            conn.execute("BEGIN IMMEDIATE")
            job = conn.execute("SELECT state FROM jobs WHERE job_id = ?", (job_id,)).fetchone()
            if job is None:
                conn.execute("ROLLBACK")
                raise LeaseError(f"unknown job_id {job_id!r}")
            existing = conn.execute("SELECT * FROM leases WHERE job_id = ?", (job_id,)).fetchone()
            if existing is not None:
                if existing["expires_at"] > ts:
                    conn.execute("ROLLBACK")
                    raise LeaseError(
                        f"job {job_id!r} already leased by {existing['worker_id']!r} "
                        f"until {existing['expires_at']:.2f}"
                    )
                conn.execute("DELETE FROM leases WHERE job_id = ?", (job_id,))
            conn.execute(
                "INSERT INTO leases (job_id, worker_id, lease_id, acquired_at, expires_at) VALUES (?, ?, ?, ?, ?)",
                (job_id, worker_id, lease_id, ts, expires),
            )
            conn.execute("COMMIT")
            return Lease(job_id=job_id, worker_id=worker_id, lease_id=lease_id, acquired_at=ts, expires_at=expires)
        except Exception:
            if conn.in_transaction:
                conn.execute("ROLLBACK")
            raise
        finally:
            conn.close()

    def renew_lease(self, lease: Lease, ttl_seconds: float = 120.0, now: float | None = None) -> Lease:
        ts = time.time() if now is None else now
        new_exp = ts + ttl_seconds
        conn = self._connect()
        try:
            conn.execute("BEGIN IMMEDIATE")
            row = conn.execute(
                "SELECT * FROM leases WHERE job_id = ? AND lease_id = ? AND worker_id = ?",
                (lease.job_id, lease.lease_id, lease.worker_id),
            ).fetchone()
            if row is None or row["expires_at"] <= ts:
                conn.execute("ROLLBACK")
                raise LeaseError(f"lease {lease.lease_id!r} for {lease.job_id!r} is missing or expired")
            conn.execute("UPDATE leases SET expires_at = ? WHERE job_id = ?", (new_exp, lease.job_id))
            conn.execute("COMMIT")
            return Lease(
                job_id=lease.job_id,
                worker_id=lease.worker_id,
                lease_id=lease.lease_id,
                acquired_at=lease.acquired_at,
                expires_at=new_exp,
            )
        except Exception:
            if conn.in_transaction:
                conn.execute("ROLLBACK")
            raise
        finally:
            conn.close()

    def release_lease(self, lease: Lease) -> None:
        conn = self._connect()
        try:
            conn.execute("BEGIN IMMEDIATE")
            conn.execute(
                "DELETE FROM leases WHERE job_id = ? AND lease_id = ? AND worker_id = ?",
                (lease.job_id, lease.lease_id, lease.worker_id),
            )
            conn.execute("COMMIT")
        finally:
            conn.close()

    def reclaim_expired_leases(self, now: float | None = None) -> list[str]:
        """Reclaim expired leases from lost/crashed workers and mark interrupted jobs recoverable."""
        ts = time.time() if now is None else now
        conn = self._connect()
        try:
            conn.execute("BEGIN IMMEDIATE")
            rows = conn.execute("SELECT job_id FROM leases WHERE expires_at <= ?", (ts,)).fetchall()
            reclaimed = [r["job_id"] for r in rows]
            if reclaimed:
                conn.execute("DELETE FROM leases WHERE expires_at <= ?", (ts,))
            conn.execute("COMMIT")
            return reclaimed
        except Exception:
            if conn.in_transaction:
                conn.execute("ROLLBACK")
            raise
        finally:
            conn.close()

    def append_transition(
        self,
        job_id: str,
        to_state: str,
        *,
        runner_id: str,
        scope: str,
        artifact_hashes: dict[str, str],
        note: str = "",
        lease: Lease | None = None,
    ) -> str:
        """Atomically transition job state and extend the deterministic hash chain."""
        if to_state not in ALL_STATES:
            raise StateTransitionError(f"unknown target state {to_state!r}")

        now = time.time()
        conn = self._connect()
        try:
            conn.execute("BEGIN IMMEDIATE")
            job = conn.execute("SELECT * FROM jobs WHERE job_id = ?", (job_id,)).fetchone()
            if job is None:
                conn.execute("ROLLBACK")
                raise StateTransitionError(f"unknown job_id {job_id!r}")

            if lease is not None:
                lrow = conn.execute(
                    "SELECT * FROM leases WHERE job_id = ? AND lease_id = ? AND worker_id = ?",
                    (job_id, lease.lease_id, lease.worker_id),
                ).fetchone()
                if lrow is None or lrow["expires_at"] <= now:
                    conn.execute("ROLLBACK")
                    raise LeaseError(f"cannot transition {job_id!r}: lease expired or stolen")

            from_state = job["state"]
            if to_state not in ALLOWED_TRANSITIONS.get(from_state, frozenset()):
                conn.execute("ROLLBACK")
                raise StateTransitionError(f"illegal transition {from_state!r} -> {to_state!r}")

            seq_row = conn.execute(
                "SELECT COALESCE(MAX(seq), 0) AS max_seq FROM events WHERE job_id = ?",
                (job_id,),
            ).fetchone()
            seq = int(seq_row["max_seq"]) + 1
            prev_hash = job["event_chain_head"]
            artifact_hashes_json = canonical_bytes(artifact_hashes).decode("utf-8")

            # Deterministic event hash independent of wall-clock timestamp
            event_payload = {
                "job_id": job_id,
                "seq": seq,
                "from_state": from_state,
                "to_state": to_state,
                "source_commit": job["source_commit"],
                "tree_sha": job["tree_sha"],
                "spec_sha256": job["spec_sha256"],
                "artifact_hashes": artifact_hashes,
                "scope": scope,
                "prev_event_sha256": prev_hash,
            }
            event_sha = sha256_json(event_payload)

            conn.execute(
                """
                INSERT INTO events (
                    job_id, seq, from_state, to_state, source_commit, tree_sha,
                    spec_sha256, artifact_hashes_json, scope, runner_id, note,
                    prev_event_sha256, event_sha256
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    job_id,
                    seq,
                    from_state,
                    to_state,
                    job["source_commit"],
                    job["tree_sha"],
                    job["spec_sha256"],
                    artifact_hashes_json,
                    scope,
                    runner_id,
                    note,
                    prev_hash,
                    event_sha,
                ),
            )
            conn.execute(
                "UPDATE jobs SET state = ?, event_chain_head = ?, updated_at = ? WHERE job_id = ?",
                (to_state, event_sha, now, job_id),
            )
            conn.execute("COMMIT")
            return event_sha
        except Exception:
            if conn.in_transaction:
                conn.execute("ROLLBACK")
            raise
        finally:
            conn.close()

    def get_events(self, job_id: str) -> list[dict[str, Any]]:
        conn = self._connect()
        try:
            rows = conn.execute(
                "SELECT * FROM events WHERE job_id = ? ORDER BY seq ASC",
                (job_id,),
            ).fetchall()
            return [dict(r) for r in rows]
        finally:
            conn.close()

    def verify_event_chain(self, job_id: str) -> tuple[bool, str]:
        """Recompute and verify every link in the job's event hash chain."""
        job = self.get_job(job_id)
        if job is None:
            return False, f"unknown job_id {job_id!r}"
        events = self.get_events(job_id)
        prev = GENESIS_CHAIN_HASH
        for idx, ev in enumerate(events, start=1):
            if ev["seq"] != idx:
                return False, f"sequence gap at seq={ev['seq']} (expected {idx})"
            if ev["prev_event_sha256"] != prev:
                return False, f"broken prev_event_sha256 at seq={idx}"
            payload = {
                "job_id": job_id,
                "seq": ev["seq"],
                "from_state": ev["from_state"],
                "to_state": ev["to_state"],
                "source_commit": ev["source_commit"],
                "tree_sha": ev["tree_sha"],
                "spec_sha256": ev["spec_sha256"],
                "artifact_hashes": json.loads(ev["artifact_hashes_json"]),
                "scope": ev["scope"],
                "prev_event_sha256": prev,
            }
            recomputed = sha256_json(payload)
            if recomputed != ev["event_sha256"]:
                return False, f"event_sha256 mismatch at seq={idx}"
            prev = recomputed
        if prev != job["event_chain_head"]:
            return False, "job event_chain_head does not match last event"
        return True, prev

    def record_human_approval(
        self,
        *,
        job_id: str,
        approver_id: str,
        job_sha256: str,
        source_commit: str,
        tree_sha: str,
        spec_sha256: str,
        policy_sha256: str,
        elf_sha256: str,
        scope: str,
    ) -> dict[str, Any]:
        """Record a hash-bound human approval (never agent-generated)."""
        if not approver_id or approver_id.startswith("agent:"):
            raise FactoryValidationError("approver_id must identify a human authority, not an agent")
        now = time.time()
        conn = self._connect()
        try:
            conn.execute("BEGIN IMMEDIATE")
            conn.execute(
                """
                INSERT INTO approvals (
                    job_id, approver_id, job_sha256, source_commit, tree_sha,
                    spec_sha256, policy_sha256, elf_sha256, scope, approved_at, revoked
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, 0)
                """,
                (
                    job_id,
                    approver_id,
                    job_sha256,
                    source_commit,
                    tree_sha,
                    spec_sha256,
                    policy_sha256,
                    elf_sha256,
                    scope,
                    now,
                ),
            )
            conn.execute("COMMIT")
        finally:
            conn.close()
        return {
            "approver_id": approver_id,
            "agent_generated": False,
            "job_sha256": job_sha256,
            "source_commit": source_commit,
            "tree_sha": tree_sha,
            "spec_sha256": spec_sha256,
            "policy_sha256": policy_sha256,
            "elf_sha256": elf_sha256,
            "scope": scope,
        }

    def check_approval_valid(
        self,
        approval: dict[str, Any],
        *,
        job_sha256: str,
        source_commit: str,
        tree_sha: str,
        spec_sha256: str,
        policy_sha256: str,
        elf_sha256: str,
    ) -> tuple[bool, list[str]]:
        """Check whether a human approval still binds the exact current digests."""
        reasons: list[str] = []
        if approval.get("agent_generated") is not False:
            reasons.append("agent_generated approval is prohibited")
        checks = {
            "job_sha256": job_sha256,
            "source_commit": source_commit,
            "tree_sha": tree_sha,
            "spec_sha256": spec_sha256,
            "policy_sha256": policy_sha256,
            "elf_sha256": elf_sha256,
        }
        for key, expected in checks.items():
            if approval.get(key) != expected:
                reasons.append(f"{key} changed (approved={approval.get(key)!r}, current={expected!r})")
        return (len(reasons) == 0), reasons
