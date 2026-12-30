"""M2 CLAWD lifecycle runtime (SENSE -> THINK -> PROVE -> AUTHORIZE -> EXECUTE -> ATTEST -> LEARN).

Key security invariants:
- No caller-supplied clock or identity; trusted slot and verified agent/owner identity
  are supplied solely by the host runtime.
- Proposals are untrusted; unknown fields, oversized payloads, dynamic URLs/code,
  and capability-escalation attempts are denied fail-closed.
- AUD routing hint is optional telemetry/heuristic only, never a safety proof or authorization.
- Model/runtime cannot grant scopes, modify constitution, or access wallets/keys.
- Canonical versioned receipts (crust.agent-kit.receipt/v2) record exact proposal bytes,
  manifest/constitution/ELF digests, state roots, and verification results; hash chain
  is explicitly marked as integrity evidence, NOT a cryptographic signature.
"""
from __future__ import annotations

import hashlib
import json
import threading
import time
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Callable

from crust_sdk import LocalVm, address, prove

from agent_manifest import build_agent_manifest, get_tool, verify_agent_manifest
from journal import DurableJournal
from manifest_validator import U64_MAX, canonical_bytes, is_u64, sha256_json

ROOT = Path(__file__).resolve().parent
MAX_PROPOSAL_BYTES = 8192
ALLOWED_PROPOSAL_FIELDS = frozenset({"tool", "nonce", "amount", "expires_slot", "idempotency_key", "approval_id", "aud_hint"})
FORBIDDEN_VALUE_SUBSTRINGS = ("http://", "https://", "file://", "eval(", "exec(", "__import__")


class TrustedClock:
    """Host-controlled monotonic slot/time provider; never accepts caller-supplied time."""

    def __init__(self, initial_slot: int = 1000):
        self._slot = initial_slot
        self._lock = threading.Lock()

    def now(self) -> tuple[int, str]:
        with self._lock:
            slot = self._slot
            ts = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
            return slot, ts

    def advance(self, delta: int = 1) -> int:
        if delta < 0:
            raise ValueError("trusted clock cannot move backwards")
        with self._lock:
            self._slot += delta
            return self._slot


def compute_v2_bound_intent(manifest: dict[str, Any], tool_spec: dict[str, Any], proposal: dict[str, Any]) -> str:
    envelope = {
        "schema": "crust.agent-kit.bound-intent/v2",
        "agent_id": manifest["agent_id"],
        "owner_id": manifest["owner_id"],
        "manifest_sha256": manifest["manifest_sha256"],
        "constitution_elf_sha256": manifest["constitution_elf_sha256"],
        "tool_id": tool_spec["tool_id"],
        "tool_name": tool_spec["name"],
        "tool_version": tool_spec["version"],
        "action_kind": tool_spec["action_kind"],
        "schema_sha256": tool_spec["schema_sha256"],
        "implementation_sha256": tool_spec["implementation_sha256"],
        "proposal": {
            "tool": proposal["tool"],
            "nonce": proposal["nonce"],
            "amount": proposal["amount"],
            "expires_slot": proposal["expires_slot"],
            "idempotency_key": proposal["idempotency_key"],
        },
    }
    return sha256_json(envelope)


class AgentRuntime:
    """Trustworthy local M2 runtime binding manifest, compiled constitution, LocalVm, and SQLite journal."""

    def __init__(
        self,
        workspace_dir: Path,
        manifest: dict[str, Any],
        build=None,
        clock: TrustedClock | None = None,
        fault_injector: Callable[[dict[str, Any]], None] | None = None,
    ):
        self.workspace_dir = Path(workspace_dir)
        self.workspace_dir.mkdir(parents=True, exist_ok=True)
        self.constitution_path = ROOT / "constitution.crust"
        self.build = build if build is not None else prove(self.constitution_path)
        self.source_sha256 = self.build.receipt["source_sha256"]
        self.elf_sha256 = self.build.sha256

        verify_agent_manifest(
            manifest,
            expected_source_sha256=self.source_sha256,
            expected_elf_sha256=self.elf_sha256,
        )
        self.manifest = manifest
        self.clock = clock if clock is not None else TrustedClock()
        self.fault_injector = fault_injector
        self.journal = DurableJournal(self.workspace_dir / "journal.db")
        self.journal.initialize_agent(self.manifest)

        # Verify persisted journal integrity immediately on startup / restart recovery
        check = self.journal.verify_integrity(self.manifest, self.elf_sha256)
        if not check["ok"]:
            raise RuntimeError(f"journal integrity check failed on startup: {check['issues']}")

        self._vm_lock = threading.Lock()
        self._init_local_vm()
        self._telemetry: list[dict[str, Any]] = []

    def _init_local_vm(self) -> None:
        """Initialize compiled LocalVm constitution gate synced to durable journal state."""
        self.vm = LocalVm(self.build)
        self.vm_owner = self.vm.wallet(f"m2-owner-{self.manifest['owner_id']}")
        self.vm_agent = self.vm.wallet(f"m2-agent-{self.manifest['agent_id']}")
        self.vm_gate = self.vm.address(f"m2-gate-{self.manifest['agent_id']}")
        res = self.vm.send(
            self.vm.app.create("Constitution", self.vm_gate, payer=self.vm_owner),
            self.vm.app.instruction(
                "open",
                {"gate": self.vm_gate, "owner": self.vm_owner},
                {"agent": self.vm_agent, "limit": self.manifest["budget_limit"]},
            ),
        )
        if not res.ok:
            raise RuntimeError(f"LocalVm open failed: {res.error}")
        # Replay committed fixture admissions from journal receipts to keep VM nonce/spent aligned after restart
        for rec in self.journal.list_receipts():
            if rec.get("status") == "finalized" and rec.get("capability_id") in (1, 2):
                r = self.vm.send(
                    self.vm.app.instruction(
                        "admit",
                        {"gate": self.vm_gate, "agent": self.vm_agent},
                        {
                            "tool": rec["capability_id"],
                            "nonce": rec["nonce"],
                            "amount": rec["proposal"]["amount"],
                            "intent": address(bytes.fromhex(rec["bound_intent_sha256"])),
                        },
                    )
                )
                if not r.ok:
                    raise RuntimeError(f"LocalVm replay recovery failed at nonce {rec['nonce']}: {r.error}")

    @classmethod
    def init_workspace(
        cls,
        workspace_dir: Path,
        agent_id: str,
        owner_id: str = "local-owner",
        budget_limit: int = 100,
        cluster: str = "local-fixture",
        include_consequential_stub: bool = False,
        build=None,
        clock: TrustedClock | None = None,
    ) -> "AgentRuntime":
        workspace_dir = Path(workspace_dir)
        workspace_dir.mkdir(parents=True, exist_ok=True)
        built = build if build is not None else prove(ROOT / "constitution.crust")
        manifest = build_agent_manifest(
            agent_id=agent_id,
            owner_id=owner_id,
            budget_limit=budget_limit,
            constitution_source_sha256=built.receipt["source_sha256"],
            constitution_elf_sha256=built.sha256,
            cluster=cluster,
            include_consequential_stub=include_consequential_stub,
        )
        (workspace_dir / "agent-manifest.json").write_text(
            json.dumps(manifest, indent=2, sort_keys=True) + "\n",
            encoding="utf-8",
        )
        return cls(workspace_dir, manifest, build=built, clock=clock)

    @classmethod
    def load_workspace(
        cls,
        workspace_dir: Path,
        build=None,
        clock: TrustedClock | None = None,
        fault_injector: Callable[[dict[str, Any]], None] | None = None,
    ) -> "AgentRuntime":
        workspace_dir = Path(workspace_dir)
        manifest = json.loads((workspace_dir / "agent-manifest.json").read_text(encoding="utf-8"))
        return cls(workspace_dir, manifest, build=build, clock=clock, fault_injector=fault_injector)

    # ---- Stage 1: SENSE (read-only receipts & state)
    def sense(self) -> dict[str, Any]:
        slot, ts = self.clock.now()
        st = self.journal.get_state()
        return {
            "stage": "SENSE",
            "agent_id": self.manifest["agent_id"],
            "owner_id": self.manifest["owner_id"],
            "target_cluster": self.manifest["target_cluster"],
            "manifest_sha256": self.manifest["manifest_sha256"],
            "constitution_source_sha256": self.source_sha256,
            "constitution_elf_sha256": self.elf_sha256,
            "trusted_slot": slot,
            "trusted_time_utc": ts,
            "budget_limit": st["budget_limit"],
            "spent": st["spent"],
            "reserved": st["reserved"],
            "remaining": st["budget_limit"] - st["spent"] - st["reserved"],
            "next_nonce": st["next_nonce"],
            "state_root": st["state_root"],
            "last_receipt_sha256": st["last_receipt_sha256"],
        }

    # ---- Stage 2: THINK (validate untrusted proposal fail-closed)
    def _validate_untrusted_proposal(self, raw_proposal: dict[str, Any], trusted_slot: int) -> tuple[dict[str, Any], dict[str, Any]]:
        if type(raw_proposal) is not dict:
            raise ValueError("proposal must be a JSON object")
        raw_bytes = canonical_bytes(raw_proposal)
        if len(raw_bytes) > MAX_PROPOSAL_BYTES:
            raise ValueError(f"proposal exceeds max payload size ({MAX_PROPOSAL_BYTES} bytes)")
        unknown = set(raw_proposal.keys()) - ALLOWED_PROPOSAL_FIELDS
        if unknown:
            raise ValueError(f"proposal contains unknown or forbidden fields: {sorted(unknown)}")
        for k, v in raw_proposal.items():
            if isinstance(v, str):
                low = v.lower()
                for bad in FORBIDDEN_VALUE_SUBSTRINGS:
                    if bad in low:
                        raise ValueError(f"forbidden dynamic code or URL in field {k!r}")

        tool_name = raw_proposal.get("tool")
        if type(tool_name) is not str:
            raise ValueError("tool must be a string")
        tool_spec = get_tool(self.manifest, tool_name)

        nonce = raw_proposal.get("nonce")
        amount = raw_proposal.get("amount")
        if not is_u64(nonce) or not is_u64(amount):
            raise ValueError("nonce and amount must be valid u64 integers")

        expires_slot = raw_proposal.get("expires_slot", trusted_slot + 100)
        if not is_u64(expires_slot):
            raise ValueError("expires_slot must be a valid u64 integer")

        idempotency_key = raw_proposal.get("idempotency_key")
        if idempotency_key is None:
            idempotency_key = sha256_json({
                "agent_id": self.manifest["agent_id"],
                "tool": tool_name,
                "nonce": nonce,
                "amount": amount,
                "expires_slot": expires_slot,
            })[:32]
        elif type(idempotency_key) is not str or not (1 <= len(idempotency_key) <= 128):
            raise ValueError("idempotency_key must be a 1..128 char string")

        approval_id = raw_proposal.get("approval_id")
        if approval_id is not None and (type(approval_id) is not str or not (1 <= len(approval_id) <= 128)):
            raise ValueError("approval_id must be a 1..128 char string")

        normalized = {
            "tool": tool_name,
            "nonce": nonce,
            "amount": amount,
            "expires_slot": expires_slot,
            "idempotency_key": idempotency_key,
            "approval_id": approval_id,
            "aud_hint": raw_proposal.get("aud_hint"),
        }
        return normalized, tool_spec

    # ---- Full 7-stage CLAWD lifecycle: SENSE -> THINK -> PROVE -> AUTHORIZE -> EXECUTE -> ATTEST -> LEARN
    def execute_action(self, raw_proposal: dict[str, Any]) -> dict[str, Any]:
        t0 = time.perf_counter()
        # 1. SENSE
        sensed = self.sense()
        trusted_slot = sensed["trusted_slot"]
        trusted_time_utc = sensed["trusted_time_utc"]

        # 2. THINK (untrusted proposal validation)
        proposal, tool_spec = self._validate_untrusted_proposal(raw_proposal, trusted_slot)
        proposal_bytes_sha256 = sha256_json(proposal)

        # 3. PROVE (bounded manifest/ELF/intent checks)
        verify_agent_manifest(
            self.manifest,
            expected_source_sha256=self.source_sha256,
            expected_elf_sha256=self.elf_sha256,
        )
        bound_intent_sha256 = compute_v2_bound_intent(self.manifest, tool_spec, proposal)

        # 4. AUTHORIZE (deterministic CAS in durable journal + compiled LocalVm gate for tools 1 & 2)
        cas = self.journal.reserve_cas(
            tool_spec=tool_spec,
            nonce=proposal["nonce"],
            amount=proposal["amount"],
            expires_slot=proposal["expires_slot"],
            trusted_slot=trusted_slot,
            idempotency_key=proposal["idempotency_key"],
            bound_intent_sha256=bound_intent_sha256,
            approval_id=proposal["approval_id"],
        )

        if not cas["admitted"]:
            receipt = self.journal.append_receipt({
                "schema": "crust.agent-kit.receipt/v2",
                "lifecycle": ["SENSE", "THINK", "PROVE", "AUTHORIZE", "ATTEST", "LEARN"],
                "agent_id": self.manifest["agent_id"],
                "owner_id": self.manifest["owner_id"],
                "capability_id": tool_spec["tool_id"],
                "tool_name": tool_spec["name"],
                "tool_version": tool_spec["version"],
                "target_cluster": self.manifest["target_cluster"],
                "manifest_sha256": self.manifest["manifest_sha256"],
                "constitution_source_sha256": self.source_sha256,
                "constitution_elf_sha256": self.elf_sha256,
                "proof_model_ref": "research/agent-kit/ConstitutionM1.lean",
                "proposal": proposal,
                "proposal_bytes_sha256": proposal_bytes_sha256,
                "bound_intent_sha256": bound_intent_sha256,
                "trusted_slot": trusted_slot,
                "trusted_time_utc": trusted_time_utc,
                "expires_slot": proposal["expires_slot"],
                "nonce": proposal["nonce"],
                "idempotency_key": proposal["idempotency_key"],
                "state_root_before": cas["state_root_before"],
                "state_root_after": cas["state_root_after"],
                "status": "refused",
                "refusal_reason": cas["reason"],
                "execution_receipt": None,
                "independent_verification": {"ok": True, "checks": ["cas_atomic_refuse_invariant"]},
                "hash_chain_is_signature": False,
                "network_used": False,
                "funds_moved": False,
            })
            self._learn(receipt, time.perf_counter() - t0)
            return receipt

        reservation_id = cas["reservation_id"]
        vm_units = 0
        # 5. EXECUTE (compiled LocalVm gate + pinned offline fixture handler; release on fault)
        try:
            if tool_spec["tool_id"] in (1, 2):
                with self._vm_lock:
                    vm_res = self.vm.send(
                        self.vm.app.instruction(
                            "admit",
                            {"gate": self.vm_gate, "agent": self.vm_agent},
                            {
                                "tool": tool_spec["tool_id"],
                                "nonce": proposal["nonce"],
                                "amount": proposal["amount"],
                                "intent": address(bytes.fromhex(bound_intent_sha256)),
                            },
                        )
                    )
                if not vm_res.ok:
                    raise RuntimeError(f"LocalVm gate refused after CAS: {vm_res.error}")
                vm_units = vm_res.units

            if self.fault_injector is not None:
                self.fault_injector(proposal)

            if tool_spec["name"] == "fixture_quote":
                exec_output = {"fictional_units": proposal["amount"] * 2, "read_only": True}
                status_final = "finalized"
            elif tool_spec["name"] == "fixture_risk":
                exec_output = {"fictional_exposure": proposal["amount"], "read_only": True}
                status_final = "finalized"
            elif tool_spec["name"] == "simulated_settlement_preview":
                exec_output = {
                    "simulated": True,
                    "approval_id": proposal["approval_id"],
                    "amount": proposal["amount"],
                    "funds_moved": False,
                }
                status_final = "simulated"
            else:
                raise RuntimeError(f"unregistered handler for {tool_spec['name']!r}")

            # 6. ATTEST (reconcile commit + independent readback)
            settled = self.journal.reconcile_commit(reservation_id, proposal["amount"], trusted_slot)
            integrity = self.journal.verify_integrity(self.manifest, self.elf_sha256)
            receipt = self.journal.append_receipt({
                "schema": "crust.agent-kit.receipt/v2",
                "lifecycle": ["SENSE", "THINK", "PROVE", "AUTHORIZE", "EXECUTE", "ATTEST", "LEARN"],
                "agent_id": self.manifest["agent_id"],
                "owner_id": self.manifest["owner_id"],
                "capability_id": tool_spec["tool_id"],
                "tool_name": tool_spec["name"],
                "tool_version": tool_spec["version"],
                "target_cluster": self.manifest["target_cluster"],
                "manifest_sha256": self.manifest["manifest_sha256"],
                "constitution_source_sha256": self.source_sha256,
                "constitution_elf_sha256": self.elf_sha256,
                "proof_model_ref": "research/agent-kit/ConstitutionM1.lean",
                "proposal": proposal,
                "proposal_bytes_sha256": proposal_bytes_sha256,
                "bound_intent_sha256": bound_intent_sha256,
                "trusted_slot": trusted_slot,
                "trusted_time_utc": trusted_time_utc,
                "expires_slot": proposal["expires_slot"],
                "nonce": proposal["nonce"],
                "idempotency_key": proposal["idempotency_key"],
                "state_root_before": cas["state_root_before"],
                "state_root_after": settled["state_root"],
                "status": status_final,
                "refusal_reason": None,
                "execution_receipt": {
                    "reservation_id": reservation_id,
                    "compute_units": vm_units,
                    "output": exec_output,
                },
                "independent_verification": {
                    "ok": integrity["ok"],
                    "checks": ["manifest_sha256", "constitution_elf_sha256", "journal_state_root", "receipt_hash_chain"],
                },
                "hash_chain_is_signature": False,
                "network_used": False,
                "funds_moved": False,
            })
            self._learn(receipt, time.perf_counter() - t0)
            return receipt
        except Exception as exc:
            # Fault during EXECUTE: release reservation so budget is never leaked
            released = self.journal.reconcile_release(reservation_id, trusted_slot)
            receipt = self.journal.append_receipt({
                "schema": "crust.agent-kit.receipt/v2",
                "lifecycle": ["SENSE", "THINK", "PROVE", "AUTHORIZE", "EXECUTE_FAULT", "ATTEST", "LEARN"],
                "agent_id": self.manifest["agent_id"],
                "owner_id": self.manifest["owner_id"],
                "capability_id": tool_spec["tool_id"],
                "tool_name": tool_spec["name"],
                "tool_version": tool_spec["version"],
                "target_cluster": self.manifest["target_cluster"],
                "manifest_sha256": self.manifest["manifest_sha256"],
                "constitution_source_sha256": self.source_sha256,
                "constitution_elf_sha256": self.elf_sha256,
                "proof_model_ref": "research/agent-kit/ConstitutionM1.lean",
                "proposal": proposal,
                "proposal_bytes_sha256": proposal_bytes_sha256,
                "bound_intent_sha256": bound_intent_sha256,
                "trusted_slot": trusted_slot,
                "trusted_time_utc": trusted_time_utc,
                "expires_slot": proposal["expires_slot"],
                "nonce": proposal["nonce"],
                "idempotency_key": proposal["idempotency_key"],
                "state_root_before": cas["state_root_before"],
                "state_root_after": released["state_root"],
                "status": "refused",
                "refusal_reason": f"execution_fault_released: {exc}",
                "execution_receipt": {"reservation_id": reservation_id, "released": True},
                "independent_verification": {"ok": True, "checks": ["reservation_released_on_fault"]},
                "hash_chain_is_signature": False,
                "network_used": False,
                "funds_moved": False,
            })
            self._learn(receipt, time.perf_counter() - t0)
            return receipt

    # ---- Stage 7: LEARN (read-only telemetry; strictly zero self-modification of authority)
    def _learn(self, receipt: dict[str, Any], elapsed_s: float) -> None:
        self._telemetry.append({
            "tool": receipt["tool_name"],
            "status": receipt["status"],
            "elapsed_ms": round(elapsed_s * 1000, 3),
            "authority_modified": False,
        })
