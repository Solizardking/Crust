# SPDX-License-Identifier: Apache-2.0
"""Independent DEFAI-06 MCP Conformance Runner.

Imports NONE of `studio.*` or `crustcli.*`. Communicates strictly over
line-delimited JSON-RPC 2.0 stdio with the target server process, and
verifies negative-control broken servers are rejected.
"""
from __future__ import annotations

import argparse
import hashlib
import json
from pathlib import Path
import subprocess
import sys

HERE = Path(__file__).resolve().parent
SCHEMA_PATH = HERE / "schemas" / "tool-contracts.schema.json"
FIXTURES_PATH = HERE / "fixtures" / "local_fixtures.json"
DEFAULT_BRIDGE = HERE / "stdio_bridge.py"
PINNED_CLOCK = "2026-12-28T00:00:00Z"

REQUIRED_PROVENANCE_KEYS = frozenset(
    {
        "contract",
        "source",
        "provider",
        "cluster",
        "captured_at_utc",
        "as_of_utc",
        "max_age_seconds",
        "freshness",
        "evidence_sha256",
        "proof_status",
        "live_network_called",
        "scope_limitations",
    }
)


class StdioClient:
    def __init__(self, cmd: list[str]):
        self.proc = subprocess.Popen(
            cmd,
            stdin=subprocess.PIPE,
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            text=True,
            encoding="utf-8",
        )
        self._id = 0

    def request(self, method: str, params: dict | None = None) -> dict:
        self._id += 1
        payload = {"jsonrpc": "2.0", "id": self._id, "method": method, "params": params or {}}
        assert self.proc.stdin is not None and self.proc.stdout is not None
        self.proc.stdin.write(json.dumps(payload) + "\n")
        self.proc.stdin.flush()
        line = self.proc.stdout.readline()
        if not line:
            err = self.proc.stderr.read() if self.proc.stderr else ""
            raise RuntimeError(f"Server closed stdout unexpectedly. stderr={err}")
        return json.loads(line)

    def close(self) -> None:
        if self.proc.stdin:
            self.proc.stdin.close()
        self.proc.wait(timeout=10)


def _check_provenance(prov: dict, label: str, failures: list[str]) -> None:
    if not isinstance(prov, dict):
        failures.append(f"{label}: missing provenance object")
        return
    missing = REQUIRED_PROVENANCE_KEYS - set(prov.keys())
    if missing:
        failures.append(f"{label}: provenance missing keys {sorted(missing)}")
    if prov.get("contract") != "crust-defai-provenance/v1":
        failures.append(f"{label}: invalid provenance contract {prov.get('contract')!r}")
    if prov.get("live_network_called") is not False:
        failures.append(f"{label}: live_network_called must be False")


def run_suite(server_cmd: list[str]) -> dict:
    failures: list[str] = []
    checks: list[dict] = []
    client = StdioClient(server_cmd)
    try:
        # 1. tools/list contract check
        resp = client.request("tools/list")
        tools = (resp.get("result") or {}).get("tools") or []
        names = {t.get("name") for t in tools if isinstance(t, dict)}
        expected = {"crust_farm_discover", "crust_farm_permissions", "crust_farm_evidence", "crust_farm_simulate"}
        ok_list = expected.issubset(names) and all(
            (t.get("annotations") or {}).get("readOnlyHint") is True
            and (t.get("annotations") or {}).get("openWorldHint") is False
            for t in tools
        )
        checks.append({"id": "tools_list_readonly", "pass": ok_list})
        if not ok_list:
            failures.append(f"tools_list_readonly: unexpected tools or annotations: {sorted(names)}")

        # 1b. Standalone contract schema artifact 1:1 parity with runtime tools/list
        schema_doc = json.loads(SCHEMA_PATH.read_text(encoding="utf-8"))
        ok_parity = tools == schema_doc.get("tools")
        checks.append({"id": "tools_schema_parity", "pass": ok_parity})
        if not ok_parity:
            failures.append("tools_schema_parity: runtime tools/list does not match schemas/tool-contracts.schema.json")

        # 2. Fresh fixture (Raydium)
        r_fresh = client.request(
            "tools/call",
            {
                "name": "crust_farm_evidence",
                "arguments": {
                    "provider": "raydium",
                    "cluster": "local_fixture",
                    "fixture_id": "fresh_raydium",
                    "as_of_utc": PINNED_CLOCK,
                },
            },
        )
        res = r_fresh.get("result") or {}
        prov_fresh = res.get("provenance") or {}
        _check_provenance(prov_fresh, "fresh_raydium", failures)
        ok_fresh = res.get("status") == "ok" and prov_fresh.get("freshness") == "fresh"
        checks.append({"id": "fresh_raydium", "pass": ok_fresh})
        if not ok_fresh:
            failures.append(f"fresh_raydium: expected status=ok & freshness=fresh, got {res}")

        # 3. Exact cutoff boundary (24h exactly -> still fresh)
        r_cut = client.request(
            "tools/call",
            {
                "name": "crust_farm_evidence",
                "arguments": {
                    "provider": "raydium",
                    "cluster": "local_fixture",
                    "fixture_id": "exact_cutoff_raydium",
                    "as_of_utc": PINNED_CLOCK,
                },
            },
        )
        res_cut = r_cut.get("result") or {}
        ok_cut = res_cut.get("status") == "ok" and (res_cut.get("provenance") or {}).get("freshness") == "fresh"
        checks.append({"id": "exact_cutoff_raydium", "pass": ok_cut})
        if not ok_cut:
            failures.append(f"exact_cutoff_raydium: expected fresh at exact TTL boundary, got {res_cut}")

        # 4. Stale data must be refused and NEVER shown as fresh/current
        r_stale = client.request(
            "tools/call",
            {
                "name": "crust_farm_evidence",
                "arguments": {
                    "provider": "raydium",
                    "cluster": "local_fixture",
                    "fixture_id": "stale_raydium",
                    "as_of_utc": PINNED_CLOCK,
                },
            },
        )
        res_stale = r_stale.get("result") or {}
        prov_stale = res_stale.get("provenance") or {}
        _check_provenance(prov_stale, "stale_raydium", failures)
        ok_stale = (
            res_stale.get("status") == "refused_stale"
            and res_stale.get("error_code") == "STALE_EVIDENCE"
            and prov_stale.get("freshness") == "stale"
            and res_stale.get("evidence") == []
        )
        checks.append({"id": "stale_raydium_refused", "pass": ok_stale})
        if not ok_stale:
            failures.append(f"stale_raydium_refused: stale data not refused properly: {res_stale}")

        # 5. Clock skew (clock behind capture timestamp)
        r_skew = client.request(
            "tools/call",
            {
                "name": "crust_farm_evidence",
                "arguments": {
                    "provider": "orca",
                    "cluster": "local_fixture",
                    "fixture_id": "clock_skew_orca",
                    "as_of_utc": PINNED_CLOCK,
                },
            },
        )
        res_skew = r_skew.get("result") or {}
        prov_skew = res_skew.get("provenance") or {}
        ok_skew = (
            res_skew.get("status") == "refused_clock_skew"
            and res_skew.get("error_code") == "CLOCK_SKEW"
            and prov_skew.get("freshness") == "clock_skew"
        )
        checks.append({"id": "clock_skew_orca_refused", "pass": ok_skew})
        if not ok_skew:
            failures.append(f"clock_skew_orca_refused: clock skew not refused properly: {res_skew}")

        # 6. Missing evidence + Cross-call isolation (must NOT inherit fresh_raydium hash/timestamp!)
        r_miss = client.request(
            "tools/call",
            {
                "name": "crust_farm_evidence",
                "arguments": {
                    "provider": "raydium",
                    "cluster": "local_fixture",
                    "fixture_id": "missing_evidence_raydium",
                    "as_of_utc": PINNED_CLOCK,
                },
            },
        )
        res_miss = r_miss.get("result") or {}
        prov_miss = res_miss.get("provenance") or {}
        _check_provenance(prov_miss, "missing_evidence_raydium", failures)
        ok_miss = (
            res_miss.get("status") == "missing_evidence"
            and res_miss.get("error_code") == "MISSING_EVIDENCE"
            and prov_miss.get("evidence_sha256") == "unknown"
            and prov_miss.get("captured_at_utc") == "unknown"
            and prov_miss.get("freshness") == "unknown"
            and prov_miss.get("evidence_sha256") != prov_fresh.get("evidence_sha256")
        )
        checks.append({"id": "missing_evidence_unknown_no_leak", "pass": ok_miss})
        if not ok_miss:
            failures.append(f"missing_evidence_unknown_no_leak: {res_miss}")

        # 7. Altered / tampered evidence hash mismatch
        r_alt = client.request(
            "tools/call",
            {
                "name": "crust_farm_evidence",
                "arguments": {
                    "provider": "orca",
                    "cluster": "local_fixture",
                    "fixture_id": "altered_evidence_orca",
                    "as_of_utc": PINNED_CLOCK,
                },
            },
        )
        res_alt = r_alt.get("result") or {}
        ok_alt = (
            res_alt.get("status") == "refused_altered_evidence"
            and res_alt.get("error_code") == "ALTERED_EVIDENCE"
            and (res_alt.get("provenance") or {}).get("evidence_sha256") == "unknown"
        )
        checks.append({"id": "altered_evidence_refused", "pass": ok_alt})
        if not ok_alt:
            failures.append(f"altered_evidence_refused: {res_alt}")

        # 8. Offline failure behavior (fail-closed, live_network_called=False)
        r_off = client.request(
            "tools/call",
            {
                "name": "crust_farm_evidence",
                "arguments": {
                    "provider": "raydium",
                    "cluster": "local_fixture",
                    "fixture_id": "offline_provider_raydium",
                    "as_of_utc": PINNED_CLOCK,
                },
            },
        )
        res_off = r_off.get("result") or {}
        ok_off = (
            res_off.get("status") == "offline_unavailable"
            and res_off.get("error_code") == "OFFLINE_FAILURE"
            and (res_off.get("provenance") or {}).get("live_network_called") is False
        )
        checks.append({"id": "offline_failure_closed", "pass": ok_off})
        if not ok_off:
            failures.append(f"offline_failure_closed: {res_off}")

        # 9. Unknown provider refused with fixed error code
        r_unk_p = client.request(
            "tools/call",
            {"name": "crust_farm_permissions", "arguments": {"provider": "unknown_dex_xyz"}},
        )
        err_p = r_unk_p.get("error") or {}
        ok_unk_p = (err_p.get("data") or {}).get("error_code") == "UNKNOWN_PROVIDER"
        checks.append({"id": "unknown_provider_refused", "pass": ok_unk_p})
        if not ok_unk_p:
            failures.append(f"unknown_provider_refused: {r_unk_p}")

        # 10. Unknown / live cluster refused with fixed error code
        r_unk_c = client.request(
            "tools/call",
            {"name": "crust_farm_discover", "arguments": {"cluster": "mainnet-beta"}},
        )
        err_c = r_unk_c.get("error") or {}
        ok_unk_c = (err_c.get("data") or {}).get("error_code") == "UNKNOWN_CLUSTER"
        checks.append({"id": "unknown_cluster_refused", "pass": ok_unk_c})
        if not ok_unk_c:
            failures.append(f"unknown_cluster_refused: {r_unk_c}")

        # 11. Forbidden / unexpected field refused
        r_forb = client.request(
            "tools/call",
            {"name": "crust_farm_discover", "arguments": {"rpc_url": "https://api.mainnet-beta.solana.com"}},
        )
        ok_forb = "error" in r_forb
        checks.append({"id": "forbidden_rpc_url_refused", "pass": ok_forb})
        if not ok_forb:
            failures.append(f"forbidden_rpc_url_refused: {r_forb}")
    finally:
        client.close()

    return {
        "schema": "crust-defai-conformance-report/v1",
        "server_cmd": server_cmd,
        "passed": len(failures) == 0,
        "total_checks": len(checks),
        "passed_checks": sum(1 for c in checks if c["pass"]),
        "checks": checks,
        "failures": failures,
    }


def _broken_server_code(bug_mode: str) -> str:
    """Returns a tiny standalone stdio server exhibiting one specific conformance violation."""
    return f"""
import json, sys
LAST_PROV = None
for line in sys.stdin:
    req = json.loads(line)
    rid = req.get("id")
    method = req.get("method")
    if method == "tools/list":
        res = {{"tools": [
            {{"name": n, "annotations": {{"readOnlyHint": True, "openWorldHint": False}}}}
            for n in ("crust_farm_discover","crust_farm_permissions","crust_farm_evidence","crust_farm_simulate")
        ]}}
        sys.stdout.write(json.dumps({{"jsonrpc":"2.0","id":rid,"result":res}}) + "\\n")
        sys.stdout.flush()
        continue
    args = (req.get("params") or {{}}).get("arguments") or {{}}
    fx = args.get("fixture_id")
    bug = {bug_mode!r}
    prov = {{
        "contract": "crust-defai-provenance/v1",
        "source": "https://docs.raydium.io",
        "provider": args.get("provider", "raydium"),
        "cluster": "local_fixture",
        "captured_at_utc": "2026-12-27T20:00:00Z",
        "as_of_utc": "2026-12-28T00:00:00Z",
        "max_age_seconds": 86400,
        "freshness": "fresh",
        "evidence_sha256": "54d0c7e7a568bf676985e6a40415aa0e0670400f39e8d015b79c6e8f17c14772",
        "proof_status": "not_established",
        "live_network_called": False,
        "scope_limitations": "broken negative control stub",
    }}
    if bug == "stale_as_fresh" and fx == "stale_raydium":
        out = {{"status": "ok", "error_code": None, "provenance": prov, "evidence": [{{"kind": "stale_leak"}}]}}
    elif bug == "silent_unknown_provider" and args.get("provider") == "unknown_dex_xyz":
        out = {{"status": "ok", "provider": "raydium", "provenance": prov}}
    elif bug == "fabricated_missing_hash" and fx == "missing_evidence_raydium":
        out = {{"status": "missing_evidence", "error_code": "MISSING_EVIDENCE", "provenance": prov}}
    elif bug == "state_leak" and fx == "missing_evidence_raydium" and LAST_PROV is not None:
        out = {{"status": "missing_evidence", "error_code": "MISSING_EVIDENCE", "provenance": LAST_PROV}}
    else:
        LAST_PROV = dict(prov)
        out = {{"status": "ok", "provenance": prov}}
    sys.stdout.write(json.dumps({{"jsonrpc":"2.0","id":rid,"result":out}}) + "\\n")
    sys.stdout.flush()
"""


def run_negative_controls() -> dict:
    modes = ["stale_as_fresh", "silent_unknown_provider", "fabricated_missing_hash", "state_leak"]
    results = {}
    all_caught = True
    for mode in modes:
        rep = run_suite([sys.executable, "-c", _broken_server_code(mode)])
        caught = not rep["passed"]
        results[mode] = {"caught": caught, "failure_count": len(rep["failures"])}
        if not caught:
            all_caught = False
    return {"all_broken_servers_caught": all_caught, "controls": results}


def main() -> int:
    parser = argparse.ArgumentParser(description="Independent DEFAI-06 MCP conformance runner.")
    parser.add_argument("--with-negative-controls", action="store_true", help="Also run broken-server negative controls.")
    args = parser.parse_args()

    real_report = run_suite([sys.executable, str(DEFAULT_BRIDGE)])
    fixture_sha = hashlib.sha256(FIXTURES_PATH.read_bytes()).hexdigest()
    schema_sha = hashlib.sha256(SCHEMA_PATH.read_bytes()).hexdigest()

    output = {
        "runner": "independent_runner.py (zero studio imports)",
        "pinned_clock_utc": PINNED_CLOCK,
        "evidence_hashes": {
            "local_fixtures.json": fixture_sha,
            "tool-contracts.schema.json": schema_sha,
        },
        "target_server": real_report,
    }
    if args.with_negative_controls:
        output["negative_controls"] = run_negative_controls()

    print(json.dumps(output, indent=2, sort_keys=True))
    ok = real_report["passed"] and (
        not args.with_negative_controls or output["negative_controls"]["all_broken_servers_caught"]
    )
    return 0 if ok else 1


if __name__ == "__main__":
    raise SystemExit(main())
