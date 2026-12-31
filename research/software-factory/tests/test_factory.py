"""Comprehensive M0 + M1 test suite for Crust Solana Software Factory.

Covers:
- M0 reproducibility (two clean runs -> identical ELF, IDL, clients, and normalized passport content_sha256)
- Independent verifier physical re-execution (Z3 + Lean 4 + LiteSVM) & refusal of self-certification
- Broken invariant negative control (missing spending limit check -> explicit refused state)
- Tamper detection (artifact ELF, receipt, manifest, SHA256SUMS, SQLite event chain)
- Hash-bound human approval invalidation on source/spec/policy/ELF change
- Fail-closed anti-elevation (model != program equivalence, byte-only != independent replay, not_run != release_candidate)
- Policy/security boundaries (network=off, no sign/broadcast, secret env stripping, log redaction, tool allowlist)
- M1 worker leases, lost-worker crash recovery, duplicate job_id rejection, illegal state transitions
- M1 bounded log truncation & subprocess timeout enforcement
- M1 concurrent jobs isolation
- Adapter CLI end-to-end (new -> plan -> run -> verify -> status)
"""
from __future__ import annotations

import concurrent.futures
import copy
import json
import os
import sqlite3
import subprocess
import sys
import time
from pathlib import Path

import pytest

SF_DIR = Path(__file__).resolve().parents[1]
REPO_ROOT = SF_DIR.parents[1]
if str(SF_DIR) not in sys.path:
    sys.path.insert(0, str(SF_DIR))

from controller import (  # noqa: E402
    DuplicateJobError,
    FactoryJournal,
    FactoryValidationError,
    IsolationUnavailableError,
    LeaseError,
    StateTransitionError,
    canonical_pretty,
    compute_passport_content_sha256,
    sha256_file,
    sha256_json,
    validate_job_manifest,
    validate_passport,
)
from runner import (  # noqa: E402
    NetworkIsolationSpec,
    build_sanitized_env,
    probe_network_isolation,
    redact_secrets,
    run_approved_tool,
    run_factory_job,
)
from verify import VerificationError, verify_bundle  # noqa: E402


def _make_valid_manifest(job_id: str = "agent_budget_test", program_rel: str = "examples/programs/agent_budget.crust") -> dict:
    base = json.loads((SF_DIR / "fixtures" / "agent_budget_job.json").read_text(encoding="utf-8"))
    base["job_id"] = job_id
    base["source"]["program_path"] = program_rel
    base["source"]["program_sha256"] = sha256_file(REPO_ROOT / program_rel)
    return base


def test_m0_reproducible_dual_runs_match_content_and_elf(tmp_path: Path) -> None:
    manifest = _make_valid_manifest("repro_job")
    mpath = tmp_path / "factory.json"
    mpath.write_text(canonical_pretty(manifest), encoding="utf-8")

    p1 = run_factory_job(mpath, repo_root=REPO_ROOT, out_dir=tmp_path / "run_a", runner_id="worker-a")
    p2 = run_factory_job(mpath, repo_root=REPO_ROOT, out_dir=tmp_path / "run_b", runner_id="worker-b")

    assert p1["state"] == "REFERENCE_REPLAYED"
    assert p2["state"] == "REFERENCE_REPLAYED"
    assert p1["release_candidate"] is False  # single runner never self-certifies
    assert p1["content_sha256"] == p2["content_sha256"]
    assert p1["artifacts"]["program_so"]["sha256"] == p2["artifacts"]["program_so"]["sha256"]
    assert p1["artifacts"]["idl_json"]["sha256"] == p2["artifacts"]["idl_json"]["sha256"]
    assert p1["runtime_replay"]["replay_digest"] == p2["runtime_replay"]["replay_digest"]
    assert p1["executable_proof"]["proved_count"] == 10
    assert p1["model_proof"]["proved_count"] == 2
    assert p1["model_proof"]["implies_program_equivalence"] is False
    assert p1["runtime_replay"]["passed_count"] == 9
    assert (tmp_path / "run_a" / "artifacts" / "agent_budget.so").read_bytes() == (
        tmp_path / "run_b" / "artifacts" / "agent_budget.so"
    ).read_bytes()


def test_m0_independent_verifier_promotes_and_rejects_self_certification(tmp_path: Path) -> None:
    manifest = _make_valid_manifest("indep_job")
    mpath = tmp_path / "factory.json"
    mpath.write_text(canonical_pretty(manifest), encoding="utf-8")
    run_dir = tmp_path / "run"

    p = run_factory_job(mpath, repo_root=REPO_ROOT, out_dir=run_dir, runner_id="worker-1")
    receipt_path = run_dir / "receipt.json"

    # Offline byte check works but cannot promote
    bo = verify_bundle(receipt_path, repo_root=REPO_ROOT, expected_sha256=p["content_sha256"], bytes_only=True)
    assert bo["ok"] is True
    assert bo["mode"] == "offline_byte_check_only"
    with pytest.raises(VerificationError, match="cannot promote"):
        verify_bundle(receipt_path, repo_root=REPO_ROOT, bytes_only=True, promote=True)

    # Self-declared independence (same runner_id) is refused
    with pytest.raises(VerificationError, match="self-declared independence refused"):
        verify_bundle(receipt_path, repo_root=REPO_ROOT, verifier_runner_id="worker-1")

    # Expected digest mismatch is refused
    with pytest.raises(VerificationError, match="expected content_sha256"):
        verify_bundle(receipt_path, repo_root=REPO_ROOT, expected_sha256="0" * 64)

    # Distinct independent verifier physically re-runs all checks and promotes to RELEASE_CANDIDATE
    res = verify_bundle(
        receipt_path,
        repo_root=REPO_ROOT,
        expected_sha256=p["content_sha256"],
        verifier_runner_id="verifier-2",
        promote=True,
    )
    assert res["ok"] is True
    assert res["status"] == "independently_matched"
    assert res["executable_rechecked"] is True
    assert res["model_rechecked"] is True
    assert res["replay_rechecked"] is True
    assert res["promoted"] is True

    updated = json.loads(receipt_path.read_text(encoding="utf-8"))
    assert updated["state"] == "RELEASE_CANDIDATE"
    assert updated["release_candidate"] is True
    assert updated["gates"]["independent_review"]["evidence_status"] == "independently_matched"


def test_m0_broken_invariant_yields_explicit_refusal(tmp_path: Path) -> None:
    manifest = _make_valid_manifest(
        "broken_budget_job",
        program_rel="research/software-factory/fixtures/broken_agent_budget.crust",
    )
    mpath = tmp_path / "factory.json"
    mpath.write_text(canonical_pretty(manifest), encoding="utf-8")
    run_dir = tmp_path / "run_broken"

    passport = run_factory_job(mpath, repo_root=REPO_ROOT, out_dir=run_dir, runner_id="worker-broken")
    assert passport["state"] == "refused"
    assert passport["release_candidate"] is False
    assert passport["gates"]["bytecode_checked"]["verdict"] == "refused"
    assert any("spent <= limit" in g for g in passport["refusal_grounds"])
    assert not (run_dir / "artifacts" / "agent_budget.so").exists()

    # Independent verifier refuses to certify a refused bundle
    with pytest.raises(VerificationError, match="non-passing state"):
        verify_bundle(run_dir / "receipt.json", repo_root=REPO_ROOT, verifier_runner_id="verifier-2")


def test_m0_tampered_manifest_artifact_receipt_and_chain_rejected(tmp_path: Path) -> None:
    manifest = _make_valid_manifest("tamper_job")
    mpath = tmp_path / "factory.json"
    mpath.write_text(canonical_pretty(manifest), encoding="utf-8")
    run_dir = tmp_path / "run"
    run_factory_job(mpath, repo_root=REPO_ROOT, out_dir=run_dir, runner_id="worker-1")

    # 1. Tamper ELF artifact bytes
    elf_path = run_dir / "artifacts" / "agent_budget.so"
    orig_elf = elf_path.read_bytes()
    elf_path.write_bytes(orig_elf[:-1] + bytes([orig_elf[-1] ^ 0xFF]))
    with pytest.raises(VerificationError, match="SHA256SUMS mismatch"):
        verify_bundle(run_dir / "receipt.json", repo_root=REPO_ROOT, bytes_only=True)
    elf_path.write_bytes(orig_elf)

    # 2. Tamper receipt.json without recomputing content_sha256
    rpath = run_dir / "receipt.json"
    orig_receipt = rpath.read_text(encoding="utf-8")
    bad = json.loads(orig_receipt)
    bad["job_id"] = "forged_id"
    rpath.write_text(canonical_pretty(bad), encoding="utf-8")
    with pytest.raises(VerificationError, match="content_sha256 mismatch"):
        verify_bundle(rpath, repo_root=REPO_ROOT, bytes_only=True)
    rpath.write_text(orig_receipt)

    # 3. Tamper factory.json
    fpath = run_dir / "factory.json"
    orig_f = fpath.read_text(encoding="utf-8")
    fm = json.loads(orig_f)
    fm["policy"]["max_cpu_seconds"] = 99
    fpath.write_text(canonical_pretty(fm), encoding="utf-8")
    with pytest.raises(VerificationError, match="job_sha256"):
        verify_bundle(rpath, repo_root=REPO_ROOT, bytes_only=True)
    fpath.write_text(orig_f)

    # 4. Tamper SQLite event chain
    conn = sqlite3.connect(str(run_dir / "journal.sqlite3"))
    conn.execute("UPDATE events SET scope = 'tampered' WHERE seq = 1")
    conn.commit()
    conn.close()
    with pytest.raises(VerificationError, match="event chain tampered"):
        verify_bundle(rpath, repo_root=REPO_ROOT, bytes_only=True)


def test_m0_source_spec_policy_change_invalidates_human_approval(tmp_path: Path) -> None:
    j = FactoryJournal(tmp_path / "j.sqlite3")
    manifest = _make_valid_manifest("approval_job")
    job_sha, _ = j.register_job(manifest, runner_id="w1")
    policy_sha = sha256_json(manifest["policy"])
    elf_sha = "a" * 64

    approval = j.record_human_approval(
        job_id="approval_job",
        approver_id="owner:Solizardking",
        job_sha256=job_sha,
        source_commit=manifest["source"]["commit"],
        tree_sha=manifest["source"]["tree_sha"],
        spec_sha256=manifest["spec_sha256"],
        policy_sha256=policy_sha,
        elf_sha256=elf_sha,
        scope="release_candidate",
    )
    ok, reasons = j.check_approval_valid(
        approval,
        job_sha256=job_sha,
        source_commit=manifest["source"]["commit"],
        tree_sha=manifest["source"]["tree_sha"],
        spec_sha256=manifest["spec_sha256"],
        policy_sha256=policy_sha,
        elf_sha256=elf_sha,
    )
    assert ok is True and reasons == []

    # Spec change invalidates approval
    ok2, reasons2 = j.check_approval_valid(
        approval,
        job_sha256=job_sha,
        source_commit=manifest["source"]["commit"],
        tree_sha=manifest["source"]["tree_sha"],
        spec_sha256="b" * 64,
        policy_sha256=policy_sha,
        elf_sha256=elf_sha,
    )
    assert ok2 is False
    assert any("spec_sha256" in r for r in reasons2)

    # Agent-generated approval is prohibited
    with pytest.raises(FactoryValidationError, match="human authority"):
        j.record_human_approval(
            job_id="approval_job",
            approver_id="agent:bot",
            job_sha256=job_sha,
            source_commit=manifest["source"]["commit"],
            tree_sha=manifest["source"]["tree_sha"],
            spec_sha256=manifest["spec_sha256"],
            policy_sha256=policy_sha,
            elf_sha256=elf_sha,
            scope="release_candidate",
        )


def test_m0_anti_elevation_invariants(tmp_path: Path) -> None:
    manifest = _make_valid_manifest("anti_elev_job")
    mpath = tmp_path / "factory.json"
    mpath.write_text(canonical_pretty(manifest), encoding="utf-8")
    passport = run_factory_job(mpath, repo_root=REPO_ROOT, out_dir=tmp_path / "run", runner_id="w1")

    # 1. Model proof claiming program equivalence is rejected
    bad1 = copy.deepcopy(passport)
    bad1["model_proof"]["implies_program_equivalence"] = True
    bad1["content_sha256"] = compute_passport_content_sha256(bad1)
    with pytest.raises(FactoryValidationError, match="implies_program_equivalence"):
        validate_passport(bad1)

    # 2. release_candidate=True while independent_review is not_run is rejected
    bad2 = copy.deepcopy(passport)
    bad2["state"] = "RELEASE_CANDIDATE"
    bad2["release_candidate"] = True
    bad2["content_sha256"] = compute_passport_content_sha256(bad2)
    with pytest.raises(FactoryValidationError, match="non-passing gates"):
        validate_passport(bad2)

    # 3. Byte-only check claiming independently_matched is rejected
    bad3 = copy.deepcopy(passport)
    bad3["independent_review"] = {
        "status": "independently_matched",
        "verdict": "passed",
        "verification_mode": "offline_byte_check_only",
        "runner_id": "verifier-2",
    }
    bad3["content_sha256"] = compute_passport_content_sha256(bad3)
    with pytest.raises(FactoryValidationError, match="full_recheck"):
        validate_passport(bad3)


def test_m0_live_write_network_and_secret_boundaries(monkeypatch: pytest.MonkeyPatch) -> None:
    base = _make_valid_manifest("policy_job")
    for field, bad_val in (("network", "on"), ("allow_sign", True), ("allow_broadcast", True)):
        m = copy.deepcopy(base)
        m["policy"][field] = bad_val
        with pytest.raises(FactoryValidationError):
            validate_job_manifest(m)

    monkeypatch.setenv("GITHUB_TOKEN", "ghp_secret12345678901234567890")
    monkeypatch.setenv("AWS_SECRET_ACCESS_KEY", "super-secret")
    monkeypatch.setenv("FIRECRAWL_API_KEY", "fc-1234567890abcdef1234567890")
    monkeypatch.setenv("OWS_PASSPHRASE", "never-leak")
    env = build_sanitized_env(REPO_ROOT)
    assert "GITHUB_TOKEN" not in env
    assert "AWS_SECRET_ACCESS_KEY" not in env
    assert "FIRECRAWL_API_KEY" not in env
    assert "OWS_PASSPHRASE" not in env
    assert env["CRUST_NETWORK"] == "off"

    redacted = redact_secrets("tok=ghp_1234567890abcdefghijklmnop key=fc-1234567890abcdef1234 auth=Bearer abcdef1234567890xyz")
    assert "ghp_" not in redacted
    assert "fc-" not in redacted
    assert "abcdef1234567890xyz" not in redacted
    assert "[REDACTED]" in redacted

    with pytest.raises(FactoryValidationError, match="unapproved executable"):
        run_approved_tool(["/bin/sh", "-c", "echo nope"], cwd=REPO_ROOT, env=env, timeout_seconds=5, max_log_bytes=4096)


def test_m1_lease_crash_recovery_and_duplicate_job_id(tmp_path: Path) -> None:
    j = FactoryJournal(tmp_path / "m1.sqlite3")
    m1 = _make_valid_manifest("lease_job")
    sha1, existed1 = j.register_job(m1, runner_id="w1")
    assert existed1 is False

    # Idempotent re-registration with identical digest
    sha2, existed2 = j.register_job(m1, runner_id="w1")
    assert sha1 == sha2 and existed2 is True

    # Conflicting digest for same job_id is refused
    m_conflict = copy.deepcopy(m1)
    m_conflict["policy"]["max_cpu_seconds"] = 60
    with pytest.raises(DuplicateJobError):
        j.register_job(m_conflict, runner_id="w2")

    # Active lease blocks second worker
    t0 = 1000.0
    l1 = j.acquire_lease("lease_job", worker_id="w1", ttl_seconds=10.0, now=t0)
    with pytest.raises(LeaseError, match="already leased"):
        j.acquire_lease("lease_job", worker_id="w2", ttl_seconds=10.0, now=t0 + 5.0)

    # Simulated lost/crashed worker: after TTL expiry, w2 reclaims lease cleanly
    reclaimed = j.reclaim_expired_leases(now=t0 + 15.0)
    assert reclaimed == ["lease_job"]
    l2 = j.acquire_lease("lease_job", worker_id="w2", ttl_seconds=10.0, now=t0 + 15.0)
    assert l2.worker_id == "w2" and l2.lease_id != l1.lease_id

    # Illegal state jump is refused
    with pytest.raises(StateTransitionError, match="illegal transition"):
        j.append_transition("lease_job", "RELEASE_CANDIDATE", runner_id="w2", scope="jump", artifact_hashes={})


def test_m1_bounded_logs_and_subprocess_timeout() -> None:
    env = build_sanitized_env(REPO_ROOT)
    big = run_approved_tool(
        [sys.executable, "-c", "print('A' * 10000)"],
        cwd=REPO_ROOT,
        env=env,
        timeout_seconds=10,
        max_log_bytes=4096,
    )
    assert big.returncode == 0
    assert big.truncated is True
    assert big.dropped_bytes > 0
    assert "[TRUNCATED]" in big.stdout

    slow = run_approved_tool(
        [sys.executable, "-c", "import time; time.sleep(5)"],
        cwd=REPO_ROOT,
        env=env,
        timeout_seconds=1,
        max_log_bytes=4096,
    )
    assert slow.timed_out is True
    assert slow.returncode == -9


def test_m1_concurrent_jobs_isolation(tmp_path: Path) -> None:
    m1 = _make_valid_manifest("conc_job_1")
    m2 = _make_valid_manifest("conc_job_2")
    p1_path = tmp_path / "m1.json"
    p2_path = tmp_path / "m2.json"
    p1_path.write_text(canonical_pretty(m1), encoding="utf-8")
    p2_path.write_text(canonical_pretty(m2), encoding="utf-8")

    with concurrent.futures.ThreadPoolExecutor(max_workers=2) as pool:
        f1 = pool.submit(run_factory_job, p1_path, repo_root=REPO_ROOT, out_dir=tmp_path / "out1", runner_id="w-c1")
        f2 = pool.submit(run_factory_job, p2_path, repo_root=REPO_ROOT, out_dir=tmp_path / "out2", runner_id="w-c2")
        r1 = f1.result()
        r2 = f2.result()

    assert r1["job_id"] == "conc_job_1" and r1["state"] == "REFERENCE_REPLAYED"
    assert r2["job_id"] == "conc_job_2" and r2["state"] == "REFERENCE_REPLAYED"
    assert r1["artifacts"]["program_so"]["sha256"] == r2["artifacts"]["program_so"]["sha256"]


def test_m0_cli_end_to_end(tmp_path: Path) -> None:
    cli = str(SF_DIR / "cli.py")
    demo = tmp_path / "demo"
    run_dir = tmp_path / "run"
    for cmd in (
        [sys.executable, cli, "new", "--template", "agent-budget", "--out", str(demo), "--repo-root", str(REPO_ROOT)],
        [sys.executable, cli, "plan", str(demo / "factory.json"), "--repo-root", str(REPO_ROOT)],
        [sys.executable, cli, "run", str(demo / "factory.json"), "--local-only", "--out", str(run_dir), "--repo-root", str(REPO_ROOT)],
        [sys.executable, cli, "verify", str(run_dir / "receipt.json"), "--bytes-only", "--repo-root", str(REPO_ROOT)],
        [sys.executable, cli, "verify", str(run_dir / "receipt.json"), "--promote", "--verifier-id", "cli-verifier", "--repo-root", str(REPO_ROOT)],
        [sys.executable, cli, "status", str(run_dir)],
    ):
        proc = subprocess.run(cmd, capture_output=True, text=True, check=False)
        assert proc.returncode == 0, f"cmd failed: {cmd}\nSTDOUT: {proc.stdout}\nSTDERR: {proc.stderr}"


def test_security_netns_blocks_outbound_tcp_udp_dns_and_loopback() -> None:
    import socket
    iso = probe_network_isolation()
    assert iso.enforced is True, f"OS network isolation must be available on test host: {iso}"
    env = build_sanitized_env(REPO_ROOT)

    # Start a real listening TCP server on host 127.0.0.1 to prove sandboxed child cannot reach host loopback
    srv = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    srv.bind(("127.0.0.1", 0))
    srv.listen(1)
    host_port = srv.getsockname()[1]
    try:
        probe_code = f"""
import json, socket
results = {{}}
for name, fn in (
    ("tcp_public", lambda: socket.create_connection(("1.1.1.1", 53), timeout=1)),
    ("tcp_loopback", lambda: socket.create_connection(("127.0.0.1", {host_port}), timeout=1)),
    ("udp_public", lambda: (lambda s: (s.settimeout(1), s.sendto(b"hi", ("1.1.1.1", 53))))(socket.socket(socket.AF_INET, socket.SOCK_DGRAM))),
    ("dns_lookup", lambda: socket.getaddrinfo("example.com", 80)),
):
    try:
        fn()
        results[name] = "REACHABLE"
    except OSError as exc:
        results[name] = f"BLOCKED:{{type(exc).__name__}}:{{exc.errno}}"
print(json.dumps(results))
"""
        res = run_approved_tool(
            [sys.executable, "-c", probe_code],
            cwd=REPO_ROOT,
            env=env,
            timeout_seconds=15,
            max_log_bytes=8192,
            isolation=iso,
        )
        assert res.returncode == 0, f"probe failed: {res.stderr}"
        assert res.isolation_enforced is True
        parsed = json.loads(res.stdout.strip())
        for k in ("tcp_public", "tcp_loopback", "udp_public", "dns_lookup"):
            assert parsed[k].startswith("BLOCKED:"), f"{k} was NOT blocked inside sandbox: {parsed[k]}"
    finally:
        srv.close()


def test_security_bounded_streaming_logs_cap_memory_and_kill_runaway() -> None:
    import resource
    env = build_sanitized_env(REPO_ROOT)
    rss_before_kb = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss

    # Emit far more than max_log_bytes (attempting ~64 MB of stdout)
    res = run_approved_tool(
        [sys.executable, "-c", "import sys; chunk = b'X' * 65536\nfor _ in range(1024): sys.stdout.buffer.write(chunk); sys.stdout.buffer.flush()"],
        cwd=REPO_ROOT,
        env=env,
        timeout_seconds=15,
        max_log_bytes=4096,
    )
    rss_after_kb = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss
    assert res.truncated is True
    assert res.dropped_bytes > 0
    assert res.runaway_killed is True
    assert len(res.stdout.encode("utf-8")) <= 4096 + 64
    assert (rss_after_kb - rss_before_kb) < 16384, f"RSS grew by {rss_after_kb - rss_before_kb} KB"

    # Secret split across 4096-byte chunk boundary is still redacted
    secret_script = "import sys; sys.stdout.write('A' * 4088 + 'ghp_1234567890abcdefghijklmnop' + 'Z' * 20)"
    res2 = run_approved_tool(
        [sys.executable, "-c", secret_script],
        cwd=REPO_ROOT,
        env=env,
        timeout_seconds=10,
        max_log_bytes=8192,
    )
    assert res2.returncode == 0
    assert "ghp_1234567890abcdefghijklmnop" not in res2.stdout
    assert "[REDACTED]" in res2.stdout


def test_security_env_var_only_rejected_and_fail_closed_when_unisolated(tmp_path: Path) -> None:
    env = build_sanitized_env(REPO_ROOT)
    assert env["CRUST_NETWORK"] == "off"
    unisolated = NetworkIsolationSpec(
        enforced=False,
        mechanism="unisolated",
        prefix_argv=(),
        sandbox_binary=None,
        reason="simulated host without unshare/bwrap/sandbox-exec",
    )

    # Env-var-only path MUST be rejected fail closed
    with pytest.raises(IsolationUnavailableError, match="refusing to run unisolated"):
        run_approved_tool(
            [sys.executable, "-c", "print(1)"],
            cwd=REPO_ROOT,
            env=env,
            timeout_seconds=10,
            max_log_bytes=4096,
            isolation=unisolated,
        )

    # Probe with missing binaries returns unisolated
    probed_none = probe_network_isolation(platform_name="linux", which_fn=lambda _name: None)
    assert probed_none.enforced is False and probed_none.mechanism == "unisolated"

    # Factory job fails closed to state=blocked when isolation is unavailable
    manifest = _make_valid_manifest("unisolated_job")
    mpath = tmp_path / "factory.json"
    mpath.write_text(canonical_pretty(manifest), encoding="utf-8")
    passport = run_factory_job(
        mpath,
        repo_root=REPO_ROOT,
        out_dir=tmp_path / "run_blocked",
        runner_id="worker-uniso",
        isolation_probe=lambda: unisolated,
    )
    assert passport["state"] == "blocked"
    assert passport["release_candidate"] is False
    assert passport["environment_evidence"]["network_isolation"]["enforced"] is False
    assert passport["environment_evidence"]["network_isolation"]["status"] == "blocked"

    # validate_passport rejects RELEASE_CANDIDATE if network_isolation.enforced is False
    m_ok = _make_valid_manifest("uniso_rc_check")
    m_ok_path = tmp_path / "factory_ok.json"
    m_ok_path.write_text(canonical_pretty(m_ok), encoding="utf-8")
    run_dir = tmp_path / "run_ok"
    run_factory_job(m_ok_path, repo_root=REPO_ROOT, out_dir=run_dir, runner_id="w-ok")
    verify_bundle(run_dir / "receipt.json", repo_root=REPO_ROOT, verifier_runner_id="v-ok", promote=True)
    rc_passport = json.loads((run_dir / "receipt.json").read_text(encoding="utf-8"))
    assert rc_passport["release_candidate"] is True
    rc_passport["environment_evidence"]["network_isolation"]["enforced"] = False
    with pytest.raises(FactoryValidationError, match="network_isolation.enforced=true"):
        validate_passport(rc_passport)
