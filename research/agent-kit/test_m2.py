"""Comprehensive M2 tests: CLAWD lifecycle, durable journal, CAS concurrency, fault injection,
tamper rejection, randomized sequences, real local stdio MCP subprocess, and CLI."""
from __future__ import annotations

import concurrent.futures
import copy
import json
import os
import random
import sqlite3
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from crust_sdk import prove

from agent_manifest import build_agent_manifest, get_tool, verify_agent_manifest
from runtime import AgentRuntime, TrustedClock, compute_v2_bound_intent

KIT_DIR = Path(__file__).resolve().parent
REPO_ROOT = KIT_DIR.parents[1]


class M2RuntimeAndJournalTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.build = prove(KIT_DIR / "constitution.crust")

    def test_clawd_lifecycle_and_restart_no_replay(self):
        with tempfile.TemporaryDirectory() as tmp:
            ws = Path(tmp) / "agent1"
            clock = TrustedClock(initial_slot=5000)
            with patch("socket.socket", side_effect=AssertionError("network forbidden")):
                rt = AgentRuntime.init_workspace(ws, "alpha", budget_limit=100, build=self.build, clock=clock)
                r1 = rt.execute_action({"tool": "fixture_quote", "nonce": 0, "amount": 40, "expires_slot": 5010})
                self.assertEqual(r1["status"], "finalized")
                self.assertFalse(r1["hash_chain_is_signature"])
                self.assertFalse(r1["network_used"])
                self.assertFalse(r1["funds_moved"])
                self.assertEqual(r1["execution_receipt"]["output"]["fictional_units"], 80)

                # Expired proposal refused without mutating state
                clock.advance(20)
                r_exp = rt.execute_action({"tool": "fixture_risk", "nonce": 1, "amount": 10, "expires_slot": 5010})
                self.assertEqual(r_exp["status"], "refused")
                self.assertIn("expired", r_exp["refusal_reason"])
                self.assertEqual(r_exp["state_root_before"], r_exp["state_root_after"])

                # Simulate process crash/restart: reload fresh AgentRuntime from disk
                rt2 = AgentRuntime.load_workspace(ws, build=self.build, clock=clock)
                sensed = rt2.sense()
                self.assertEqual(sensed["spent"], 40)
                self.assertEqual(sensed["next_nonce"], 1)

                # Replay of nonce 0 after restart MUST be refused
                r_rep = rt2.execute_action({"tool": "fixture_quote", "nonce": 0, "amount": 10, "expires_slot": 5100})
                self.assertEqual(r_rep["status"], "refused")
                self.assertIn("nonce mismatch", r_rep["refusal_reason"])

                # Next valid nonce 1 succeeds after restart
                r2 = rt2.execute_action({"tool": "fixture_risk", "nonce": 1, "amount": 60, "expires_slot": 5100})
                self.assertEqual(r2["status"], "finalized")
                self.assertEqual(rt2.sense()["spent"], 100)
                self.assertEqual(rt2.sense()["next_nonce"], 2)

    def test_concurrent_cas_race_prevents_double_spend(self):
        with tempfile.TemporaryDirectory() as tmp:
            ws = Path(tmp) / "race"
            clock = TrustedClock(initial_slot=2000)
            rt = AgentRuntime.init_workspace(ws, "racer", budget_limit=60, build=self.build, clock=clock)

            def worker(idx: int):
                return rt.execute_action({
                    "tool": "fixture_quote",
                    "nonce": 0,
                    "amount": 50,
                    "expires_slot": 2100,
                    "idempotency_key": f"race-key-{idx}",
                })

            with concurrent.futures.ThreadPoolExecutor(max_workers=8) as ex:
                results = list(ex.map(worker, range(8)))

            finalized = [r for r in results if r["status"] == "finalized"]
            refused = [r for r in results if r["status"] == "refused"]
            self.assertEqual(len(finalized), 1)
            self.assertEqual(len(refused), 7)
            st = rt.sense()
            self.assertEqual(st["spent"], 50)
            self.assertEqual(st["reserved"], 0)
            self.assertEqual(st["next_nonce"], 1)
            self.assertTrue(rt.journal.verify_integrity(rt.manifest, rt.elf_sha256)["ok"])

    def test_fault_injection_releases_reservation_without_leaking_budget(self):
        with tempfile.TemporaryDirectory() as tmp:
            ws = Path(tmp) / "fault"
            clock = TrustedClock(initial_slot=3000)
            AgentRuntime.init_workspace(ws, "faulty", budget_limit=100, build=self.build, clock=clock)

            def inject_boom(_prop):
                raise RuntimeError("simulated executor crash")

            rt_fault = AgentRuntime.load_workspace(ws, build=self.build, clock=clock, fault_injector=inject_boom)
            r_fail = rt_fault.execute_action({"tool": "fixture_quote", "nonce": 0, "amount": 70, "expires_slot": 3100})
            self.assertEqual(r_fail["status"], "refused")
            self.assertIn("execution_fault_released", r_fail["refusal_reason"])
            # Budget must be fully released (spent=0, reserved=0) while nonce advanced (no replay of crashed attempt)
            st = rt_fault.sense()
            self.assertEqual(st["spent"], 0)
            self.assertEqual(st["reserved"], 0)
            self.assertEqual(st["next_nonce"], 1)

    def test_consequential_approval_binding_toctou_duplicate_and_stale(self):
        with tempfile.TemporaryDirectory() as tmp:
            ws = Path(tmp) / "conseq"
            clock = TrustedClock(initial_slot=4000)
            rt = AgentRuntime.init_workspace(
                ws, "approver", budget_limit=100, build=self.build, clock=clock, include_consequential_stub=True
            )
            tool_spec = get_tool(rt.manifest, "simulated_settlement_preview")

            # Missing approval rejected
            r0 = rt.execute_action({"tool": "simulated_settlement_preview", "nonce": 0, "amount": 20, "expires_slot": 4100})
            self.assertEqual(r0["status"], "refused")
            self.assertIn("approval_id", r0["refusal_reason"])

            # Register bound approval for exact proposal
            prop = {
                "tool": "simulated_settlement_preview",
                "nonce": 0,
                "amount": 20,
                "expires_slot": 4050,
                "idempotency_key": "settle-0",
            }
            bound = compute_v2_bound_intent(rt.manifest, tool_spec, prop)
            rt.journal.register_owner_approval(
                approval_id="ap-1",
                bound_intent_sha256=bound,
                tx_digest="aa" * 32,
                amount=20,
                max_fee=5000,
                accounts=["acct1", "acct2"],
                expires_slot=4050,
            )

            # TOCTOU attempt: altered amount with same approval_id MUST fail
            r_toctou = rt.execute_action({**prop, "amount": 25, "idempotency_key": "settle-toctou", "approval_id": "ap-1"})
            self.assertEqual(r_toctou["status"], "refused")
            self.assertIn("TOCTOU", r_toctou["refusal_reason"])

            # Exact approved proposal succeeds (simulated, no funds)
            r_ok = rt.execute_action({**prop, "approval_id": "ap-1"})
            self.assertEqual(r_ok["status"], "simulated")
            self.assertFalse(r_ok["funds_moved"])

            # Duplicate reuse of consumed approval_id MUST fail
            r_dup = rt.execute_action({
                "tool": "simulated_settlement_preview",
                "nonce": 1,
                "amount": 20,
                "expires_slot": 4050,
                "idempotency_key": "settle-1",
                "approval_id": "ap-1",
            })
            self.assertEqual(r_dup["status"], "refused")
            self.assertIn("already consumed", r_dup["refusal_reason"])

            # Stale/expired approval MUST fail
            prop2 = {
                "tool": "simulated_settlement_preview",
                "nonce": 1,
                "amount": 10,
                "expires_slot": 4200,
                "idempotency_key": "settle-2",
            }
            bound2 = compute_v2_bound_intent(rt.manifest, tool_spec, prop2)
            rt.journal.register_owner_approval(
                approval_id="ap-stale",
                bound_intent_sha256=bound2,
                tx_digest="bb" * 32,
                amount=10,
                max_fee=5000,
                accounts=["acct1"],
                expires_slot=4010,
            )
            clock.advance(50)  # now 4050 > 4010
            r_stale = rt.execute_action({**prop2, "approval_id": "ap-stale"})
            self.assertEqual(r_stale["status"], "refused")
            self.assertIn("stale", r_stale["refusal_reason"])

    def test_tamper_detection_manifest_elf_and_receipt_chain(self):
        with tempfile.TemporaryDirectory() as tmp:
            ws = Path(tmp) / "tamper"
            rt = AgentRuntime.init_workspace(ws, "tamp", budget_limit=100, build=self.build)
            rt.execute_action({"tool": "fixture_quote", "nonce": 0, "amount": 10})

            # 1. Tampered manifest rejected
            bad_manifest = copy.deepcopy(rt.manifest)
            bad_manifest["budget_limit"] = 999999
            with self.assertRaises(ValueError):
                verify_agent_manifest(bad_manifest)

            # 2. Mainnet cluster rejected
            with self.assertRaises(ValueError):
                build_agent_manifest("x", "owner", 10, rt.source_sha256, rt.elf_sha256, cluster="mainnet")

            # 3. Altered ELF hash rejected
            with self.assertRaises(ValueError):
                verify_agent_manifest(rt.manifest, expected_elf_sha256="00" * 32)

            # 4. Tampered receipt row in SQLite detected on restart
            conn = sqlite3.connect(str(ws / "journal.db"))
            conn.execute("UPDATE receipts SET receipt_json = replace(receipt_json, 'finalized', 'TAMPERED') WHERE seq = 1")
            conn.commit()
            conn.close()
            with self.assertRaises(RuntimeError) as ctx:
                AgentRuntime.load_workspace(ws, build=self.build)
            self.assertIn("tampered", str(ctx.exception))

    def test_randomized_sequence_preserves_invariants(self):
        rng = random.Random(20261230)
        with tempfile.TemporaryDirectory() as tmp:
            ws = Path(tmp) / "rand"
            clock = TrustedClock(initial_slot=1000)
            limit = 250
            rt = AgentRuntime.init_workspace(ws, "fuzz", budget_limit=limit, build=self.build, clock=clock)
            prev_nonce = 0
            for i in range(80):
                st = rt.sense()
                nonce = st["next_nonce"] if rng.random() < 0.7 else max(0, st["next_nonce"] - rng.randint(0, 2))
                amount = rng.choice([0, 1, 5, 17, 40, 120, 300])
                expires = clock.now()[0] + rng.choice([-5, 0, 10, 50])
                tool = rng.choice(["fixture_quote", "fixture_risk"])
                if rng.random() < 0.2:
                    clock.advance(1)
                rec = rt.execute_action({
                    "tool": tool,
                    "nonce": nonce,
                    "amount": amount,
                    "expires_slot": expires,
                    "idempotency_key": f"rnd-{i}",
                })
                st_after = rt.sense()
                self.assertLessEqual(st_after["spent"] + st_after["reserved"], limit)
                self.assertGreaterEqual(st_after["next_nonce"], prev_nonce)
                self.assertEqual(st_after["reserved"], 0)
                prev_nonce = st_after["next_nonce"]
            self.assertTrue(rt.journal.verify_integrity(rt.manifest, rt.elf_sha256)["ok"])


class M2StdioMcpAndCliTest(unittest.TestCase):
    def _env(self) -> dict[str, str]:
        env = dict(os.environ)
        env["PYTHONPATH"] = f"{REPO_ROOT}:{REPO_ROOT / 'sdk/python'}:{KIT_DIR}"
        return env

    def test_real_stdio_mcp_subprocess_and_negative_controls(self):
        with tempfile.TemporaryDirectory() as tmp:
            ws = Path(tmp) / "mcp-agent"
            AgentRuntime.init_workspace(ws, "mcpbot", budget_limit=100)

            proc = subprocess.Popen(
                [sys.executable, str(KIT_DIR / "mcp_server.py"), str(ws)],
                stdin=subprocess.PIPE,
                stdout=subprocess.PIPE,
                stderr=subprocess.PIPE,
                text=True,
                env=self._env(),
            )
            assert proc.stdin is not None and proc.stdout is not None

            def rpc(payload: dict | str) -> dict:
                line = payload if isinstance(payload, str) else json.dumps(payload)
                proc.stdin.write(line + "\n")
                proc.stdin.flush()
                out = proc.stdout.readline()
                return json.loads(out)

            try:
                # 1. Calling tools/list before initialize is denied
                uninit = rpc({"jsonrpc": "2.0", "id": 0, "method": "tools/list"})
                self.assertIn("error", uninit)

                # 2. Initialize negotiation
                init = rpc({
                    "jsonrpc": "2.0",
                    "id": 1,
                    "method": "initialize",
                    "params": {"protocolVersion": "2025-03-26", "clientInfo": {"name": "test", "version": "1.0"}, "capabilities": {}},
                })
                self.assertEqual(init["result"]["protocolVersion"], "2025-03-26")
                self.assertFalse(init["result"]["capabilities"]["tools"]["listChanged"])

                # 3. notifications/initialized (no response expected) + ping
                proc.stdin.write(json.dumps({"jsonrpc": "2.0", "method": "notifications/initialized"}) + "\n")
                proc.stdin.flush()
                pong = rpc({"jsonrpc": "2.0", "id": 2, "method": "ping"})
                self.assertEqual(pong["result"], {})

                # 4. tools/list returns immutable approved tools
                tl = rpc({"jsonrpc": "2.0", "id": 3, "method": "tools/list"})
                names = [t["name"] for t in tl["result"]["tools"]]
                self.assertEqual(names, ["fixture_quote", "fixture_risk"])

                # 5. Valid tools/call
                call = rpc({
                    "jsonrpc": "2.0",
                    "id": 4,
                    "method": "tools/call",
                    "params": {"name": "fixture_quote", "arguments": {"nonce": 0, "amount": 25}},
                })
                self.assertFalse(call["result"]["isError"])
                receipt = json.loads(call["result"]["content"][0]["text"])
                self.assertEqual(receipt["status"], "finalized")
                self.assertEqual(receipt["execution_receipt"]["output"]["fictional_units"], 50)

                # 6. Negative controls: unknown field, unknown tool, dynamic URL, capability add, oversized payload
                bad_field = rpc({
                    "jsonrpc": "2.0", "id": 5, "method": "tools/call",
                    "params": {"name": "fixture_quote", "arguments": {"nonce": 1, "amount": 1, "clock": 999}},
                })
                self.assertIn("error", bad_field)

                bad_tool = rpc({
                    "jsonrpc": "2.0", "id": 6, "method": "tools/call",
                    "params": {"name": "shell_exec", "arguments": {"nonce": 1, "amount": 1}},
                })
                self.assertIn("error", bad_tool)

                bad_url = rpc({
                    "jsonrpc": "2.0", "id": 7, "method": "tools/call",
                    "params": {"name": "fixture_quote", "arguments": {"nonce": 1, "amount": 1, "idempotency_key": "https://evil.example"}},
                })
                self.assertIn("error", bad_url)

                cap_add = rpc({"jsonrpc": "2.0", "id": 8, "method": "tools/register", "params": {"name": "pwn"}})
                self.assertEqual(cap_add["error"]["code"], -32601)

                oversized = rpc(json.dumps({"jsonrpc": "2.0", "id": 9, "method": "ping", "pad": "A" * 20000}))
                self.assertEqual(oversized["error"]["code"], -32001)
            finally:
                proc.stdin.close()
                proc.stdout.close()
                if proc.stderr:
                    proc.stderr.close()
                proc.wait(timeout=10)
            self.assertEqual(proc.returncode, 0)

    def test_cli_end_to_end(self):
        with tempfile.TemporaryDirectory() as tmp:
            ws = Path(tmp) / "cli-ws"
            preview = Path(tmp) / "devnet-preview"
            crust_bin = str(REPO_ROOT / "crust")

            def run_cli(*args: str, check: bool = True) -> subprocess.CompletedProcess:
                return subprocess.run(
                    [sys.executable, crust_bin, "agent", *args],
                    capture_output=True,
                    text=True,
                    check=check,
                    env=self._env(),
                )

            init = run_cli("init", str(ws), "--name", "cli-demo", "--limit", "100")
            self.assertEqual(json.loads(init.stdout)["agent_id"], "cli-demo")

            insp = run_cli("inspect", str(ws))
            self.assertTrue(json.loads(insp.stdout)["journal_integrity"]["ok"])

            run_out = run_cli("run", str(ws), "--fixture")
            lines = [json.loads(ln) for ln in run_out.stdout.strip().splitlines()]
            self.assertEqual([r["status"] for r in lines], ["finalized", "refused", "refused", "finalized"])

            ver = run_cli("verify", str(ws), "--skip-m1")
            self.assertTrue(json.loads(ver.stdout)["journal_integrity"]["ok"])

            prep = run_cli("prepare", "--devnet", "--out", str(preview))
            prep_json = json.loads(prep.stdout)
            self.assertEqual(prep_json["network_target"], "devnet")
            self.assertFalse(prep_json["signed"])
            self.assertFalse(prep_json["deployed"])


if __name__ == "__main__":
    unittest.main()
