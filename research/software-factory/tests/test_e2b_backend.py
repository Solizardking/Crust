"""Tests for the opt-in --sandbox e2b worker backend.

- Unit tests run offline with no API key.
- Live E2B sandbox test runs ONLY when E2B_API_KEY is set in env (skipped cleanly when absent),
  spins up 1 short sandbox with allow_internet_access=False, verifies TCP/UDP/DNS egress is blocked,
  compiles agent_budget.crust inside E2B, downloads & hash-verifies the byte-identical 1,744 B ELF,
  checks E2B_API_KEY never appears in receipt/logs, and kills the sandbox immediately.
"""
from __future__ import annotations

import json
import os
import sys
from pathlib import Path

import pytest

SF_DIR = Path(__file__).resolve().parents[1]
REPO_ROOT = SF_DIR.parents[1]
if str(SF_DIR) not in sys.path:
    sys.path.insert(0, str(SF_DIR))

from controller import FactoryValidationError, IsolationUnavailableError, canonical_pretty, sha256_file  # noqa: E402
from e2b_backend import _BoundedStreamCollector, run_factory_job_e2b  # noqa: E402


def test_e2b_requires_api_key_and_valid_template(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
    mpath = SF_DIR / "fixtures" / "agent_budget_job.json"
    monkeypatch.delenv("E2B_API_KEY", raising=False)
    with pytest.raises(IsolationUnavailableError, match="E2B_API_KEY"):
        run_factory_job_e2b(mpath, repo_root=REPO_ROOT, out_dir=tmp_path / "out")

    monkeypatch.setenv("E2B_API_KEY", "e2b_dummy_key_1234567890abcdef")
    with pytest.raises(FactoryValidationError, match="invalid E2B template"):
        run_factory_job_e2b(mpath, repo_root=REPO_ROOT, out_dir=tmp_path / "out2", template="bad template; rm -rf /")


def test_e2b_stream_collector_bounds_and_redacts_key() -> None:
    fake_key = "e2b_secret_test_key_99999999999999"
    col = _BoundedStreamCollector(max_bytes=128, api_key=fake_key)
    col.feed(f"hello {fake_key} " + "X" * 500)
    out = col.text()
    assert col.truncated is True
    assert col.dropped_bytes > 0
    assert fake_key not in out
    assert "[REDACTED]" in out
    assert "[TRUNCATED]" in out


@pytest.mark.skipif(not os.environ.get("E2B_API_KEY"), reason="E2B_API_KEY not set in environment")
def test_e2b_live_sandbox_blocks_egress_and_builds_identical_elf(tmp_path: Path) -> None:
    base = json.loads((SF_DIR / "fixtures" / "agent_budget_job.json").read_text(encoding="utf-8"))
    base["job_id"] = "agent_budget_e2b_live_test"
    mpath = tmp_path / "factory.json"
    mpath.write_text(canonical_pretty(base), encoding="utf-8")
    out_dir = tmp_path / "e2b_run"

    passport = run_factory_job_e2b(
        mpath,
        repo_root=REPO_ROOT,
        out_dir=out_dir,
        template="base",
        runner_id="worker-e2b-test",
        sandbox_timeout_seconds=120,
    )
    env_ev = passport["environment_evidence"]
    assert env_ev["backend"] == "e2b"
    assert env_ev["e2b_template"] == "base"
    assert env_ev["e2b_sandbox_id"]
    assert env_ev["network_isolation"]["enforced"] is True
    assert env_ev["network_isolation"]["mechanism"] == "e2b_allow_internet_access_false+unshare_rn"
    probe = env_ev["network_isolation"]["egress_probe"]
    for k in ("tcp_https", "tcp_http", "udp_public", "dns_lookup"):
        assert probe[k].startswith("BLOCKED:"), f"E2B did not block {k}: {probe}"

    # Must produce exact byte-identical 1,744 B ELF matching local Linux x86_64 and macOS arm64 builds
    assert passport["state"] == "BUILT"
    assert passport["release_candidate"] is False  # E2B is worker only, never independent verifier
    assert passport["artifacts"]["program_so"]["bytes"] == 1744
    assert passport["artifacts"]["program_so"]["sha256"] == "2afa17716abdbae65e11837737a7a600998a3e5eb9177a9b37d283e5fcdcb02a"
    assert sha256_file(out_dir / "artifacts" / "agent_budget.so") == "2afa17716abdbae65e11837737a7a600998a3e5eb9177a9b37d283e5fcdcb02a"

    # Key must NEVER appear anywhere in bundle outputs or logs
    api_key = os.environ["E2B_API_KEY"]
    for p in out_dir.rglob("*"):
        if p.is_file() and p.suffix in (".json", ".md", ".log", ""):
            text = p.read_text(encoding="utf-8", errors="replace")
            assert api_key not in text, f"E2B_API_KEY leaked into {p}"
