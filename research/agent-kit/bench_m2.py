"""Measured Linux x86_64 performance benchmarks for Crust Agent Kit (M1 + M2)."""
from __future__ import annotations

import json
import os
import platform
import resource
import statistics
import subprocess
import sys
import tempfile
import time
from pathlib import Path

KIT_DIR = Path(__file__).resolve().parent
REPO_ROOT = KIT_DIR.parents[1]
for p in (str(REPO_ROOT), str(REPO_ROOT / "sdk/python"), str(KIT_DIR)):
    if p not in sys.path:
        sys.path.insert(0, p)

from runtime import AgentRuntime
from verify_m1 import audit_lean_file, find_lean_436_cmd


def run_benchmarks() -> dict:
    env = dict(os.environ)
    env["PYTHONPATH"] = f"{REPO_ROOT}:{REPO_ROOT / 'sdk/python'}:{KIT_DIR}"

    # 1. CLI startup time (5 runs of crust agent --help)
    cli_times_ms = []
    for _ in range(5):
        t0 = time.perf_counter()
        subprocess.run([sys.executable, str(REPO_ROOT / "crust"), "agent", "--help"], capture_output=True, check=True, env=env)
        cli_times_ms.append((time.perf_counter() - t0) * 1000)

    # 2. Lean 4.36.0 proof check times
    lean_cmd, lean_ver = find_lean_436_cmd()
    m0_lean = audit_lean_file(lean_cmd, KIT_DIR / "Constitution.lean", "CrustAgent")
    m1_lean = audit_lean_file(lean_cmd, KIT_DIR / "ConstitutionM1.lean", "CrustAgentM1")

    with tempfile.TemporaryDirectory() as tmp:
        ws = Path(tmp) / "bench-ws"

        # 3. Cold time-to-first typed action (init workspace including prove + first execute_action)
        t0 = time.perf_counter()
        rt = AgentRuntime.init_workspace(ws, "bench-agent", budget_limit=100000)
        first_rec = rt.execute_action({"tool": "fixture_quote", "nonce": 0, "amount": 10})
        cold_first_action_ms = (time.perf_counter() - t0) * 1000

        # 4. Warm typed action latency (in-process)
        t1 = time.perf_counter()
        second_rec = rt.execute_action({"tool": "fixture_quote", "nonce": 1, "amount": 10})
        warm_inproc_action_ms = (time.perf_counter() - t1) * 1000

        # 5. Real stdio MCP cold & warm latency over pipes
        t_mcp_start = time.perf_counter()
        proc = subprocess.Popen(
            [sys.executable, str(KIT_DIR / "mcp_server.py"), str(ws)],
            stdin=subprocess.PIPE,
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            text=True,
            env=env,
        )
        assert proc.stdin is not None and proc.stdout is not None

        def rpc(msg: dict) -> dict:
            proc.stdin.write(json.dumps(msg) + "\n")
            proc.stdin.flush()
            return json.loads(proc.stdout.readline())

        rpc({"jsonrpc": "2.0", "id": 1, "method": "initialize", "params": {"protocolVersion": "2025-03-26"}})
        proc.stdin.write(json.dumps({"jsonrpc": "2.0", "method": "notifications/initialized"}) + "\n")
        proc.stdin.flush()
        first_mcp = rpc({
            "jsonrpc": "2.0", "id": 2, "method": "tools/call",
            "params": {"name": "fixture_quote", "arguments": {"nonce": 2, "amount": 5}},
        })
        cold_mcp_ms = (time.perf_counter() - t_mcp_start) * 1000

        warm_mcp_latencies_ms = []
        receipt_sizes = []
        for i in range(30):
            nonce = 3 + i
            ts = time.perf_counter()
            resp = rpc({
                "jsonrpc": "2.0", "id": 10 + i, "method": "tools/call",
                "params": {"name": "fixture_quote", "arguments": {"nonce": nonce, "amount": 1}},
            })
            warm_mcp_latencies_ms.append((time.perf_counter() - ts) * 1000)
            receipt_sizes.append(len(resp["result"]["content"][0]["text"].encode("utf-8")))

        proc.stdin.close()
        proc.wait(timeout=10)

        manifest_bytes = (ws / "agent-manifest.json").stat().st_size
        peak_rss_mb = round(resource.getrusage(resource.RUSAGE_SELF).ru_maxrss / 1024, 2)

    return {
        "schema": "crust.agent-kit.m2-benchmarks/v1",
        "host": {
            "platform": platform.platform(),
            "machine": platform.machine(),
            "python": platform.python_version(),
            "lean": lean_ver,
        },
        "cli_startup_ms": {
            "median": round(statistics.median(cli_times_ms), 2),
            "min": round(min(cli_times_ms), 2),
            "max": round(max(cli_times_ms), 2),
        },
        "proof_check_ms": {
            "lean_m0_direct": m0_lean["direct_check_ms"],
            "lean_m1_direct": m1_lean["direct_check_ms"],
        },
        "time_to_first_action_ms": {
            "cold_init_plus_first_action": round(cold_first_action_ms, 2),
            "warm_inprocess_action": round(warm_inproc_action_ms, 2),
        },
        "stdio_mcp_latency_ms": {
            "cold_spawn_init_plus_first_call": round(cold_mcp_ms, 2),
            "warm_mean": round(statistics.mean(warm_mcp_latencies_ms), 2),
            "warm_p50": round(statistics.median(warm_mcp_latencies_ms), 2),
            "warm_p95": round(sorted(warm_mcp_latencies_ms)[int(0.95 * len(warm_mcp_latencies_ms)) - 1], 2),
            "samples": len(warm_mcp_latencies_ms),
        },
        "artifact_bytes": {
            "constitution_elf_bytes": len(rt.build.elf),
            "agent_manifest_bytes": manifest_bytes,
            "receipt_v2_bytes_mean": round(statistics.mean(receipt_sizes), 1),
            "receipt_v2_bytes_min": min(receipt_sizes),
            "receipt_v2_bytes_max": max(receipt_sizes),
        },
        "peak_rss_mb": peak_rss_mb,
        "scope": "local offline fixture benchmark only; not deployed or mainnet",
    }


if __name__ == "__main__":
    print(json.dumps(run_benchmarks(), indent=2, sort_keys=True))
