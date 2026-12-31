"""Read-only Crust Solana Software Factory workspace backend for Crust Studio (M2 preview).

Reuses research/software-factory/ (controller.py, runner.py, receipt.json, fixtures/)
without creating a rival IDE. Never signs, broadcasts, deploys, or runs untrusted code.
"""
from __future__ import annotations

import importlib.util
import json
import sys
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[1]
SF_DIR = ROOT / "research" / "software-factory"


def _load_module(mod_name: str, path: Path):
    if mod_name in sys.modules:
        return sys.modules[mod_name]
    spec = importlib.util.spec_from_file_location(mod_name, path)
    if spec is None or spec.loader is None:
        raise ImportError(f"Cannot load {mod_name} from {path}")
    mod = importlib.util.module_from_spec(spec)
    sys.modules[mod_name] = mod
    spec.loader.exec_module(mod)
    return mod


def _load_factory_modules():
    # Load via file location so research/software-factory/verify.py never shadows top-level verify/.
    controller = _load_module("_crust_factory_controller", SF_DIR / "controller.py")
    sys.modules.setdefault("controller", controller)
    runner = _load_module("_crust_factory_runner", SF_DIR / "runner.py")
    return controller, runner


def templates() -> list[dict[str, Any]]:
    """Return the read-only Factory template gallery with known capabilities and limits."""
    return [
        {
            "id": "agent-budget",
            "name": "Agent Budget (Reference M0/M1)",
            "program_path": "examples/programs/agent_budget.crust",
            "lean_model_path": "examples/evidence-set/AgentBudget.lean",
            "spec_path": "research/software-factory/fixtures/SPEC.md",
            "mode": "offline",
            "capabilities": [
                "sBPF ELF compilation (1,744 B deterministic)",
                "Z3 compiled-byte & 9-rule proof (10/10 obligations)",
                "Separate hand-written Lean 4 model + #print axioms audit (2/2 theorems)",
                "Offline LiteSVM replay (9 deterministic accepted & refused fixtures)",
                "Rust, no_std CPI, TypeScript client generation via crust client-gen",
            ],
            "limits": [
                "Accounting ledger only; does not transfer SOL or SPL tokens.",
                "Model proof and compiled-program equivalence remain strictly separate.",
                "Mainnet and Devnet deployment, signing, and voting are disabled.",
            ],
        }
    ]


def overview() -> dict[str, Any]:
    """Return read-only Studio Factory Workspace overview from committed repository evidence."""
    controller, runner = _load_factory_modules()
    receipt_path = SF_DIR / "receipt.json"
    receipt_doc: dict[str, Any] | None = None
    receipt_valid = False
    receipt_error: str | None = None
    receipt_mtime_iso: str | None = None

    if receipt_path.is_file():
        receipt_mtime_iso = datetime.fromtimestamp(
            receipt_path.stat().st_mtime, tz=timezone.utc
        ).isoformat()
        try:
            loaded = json.loads(receipt_path.read_text(encoding="utf-8"))
            controller.validate_passport(loaded)
            receipt_doc = loaded
            receipt_valid = True
        except Exception as exc:
            receipt_error = str(exc)

    iso = runner.probe_network_isolation(probe_exec=False)
    return {
        "schema": "crust/studio-factory-overview/v1",
        "positioning": "Crust, the Solana Software Factory (product identity only; not affiliated with or endorsed by the Solana Foundation).",
        "read_only": True,
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "source_timestamp": receipt_mtime_iso,
        "worker_security_status": {
            "trusted_input_only_notice": "Workers are trusted-input-only until OS-level network isolation and bounded streaming logs are reviewed and merged.",
            "host_isolation_probe": iso.to_receipt_dict(),
        },
        "controls": {
            "mainnet_deploy_enabled": False,
            "devnet_deploy_enabled": False,
            "wallet_signing_enabled": False,
            "public_voting_enabled": False,
            "reason": "Mainnet, Devnet deployment, signing, and public voting remain NO-GO and require separate explicit human owner authority.",
        },
        "pipeline_states": list(controller.PIPELINE_STATES),
        "templates": templates(),
        "reference_passport": {
            "path": "research/software-factory/receipt.json",
            "valid": receipt_valid,
            "error": receipt_error,
            "passport": receipt_doc,
        },
        "cross_architecture_parity": {
            "linux_x86_64_locally_reproduced": {
                "elf_bytes": 1744,
                "elf_sha256": "2afa17716abdbae65e11837737a7a600998a3e5eb9177a9b37d283e5fcdcb02a",
                "replay_digest": "9fd3d6aab901d8359e98edf361fbb7666f221fd50f5326fcba69af333fd74bb9",
                "status": "independently_matched",
            },
            "macos_arm64_owner_reported": {
                "reported_source": "owner Mac arm64 run on #1335 merge 0b15f3b9",
                "elf_bytes": 1744,
                "elf_sha256_prefix": "2afa1771",
                "pytest_passed": "11/11",
                "sha256sums_passed": "13/13",
                "replay_digest_matched": True,
                "verifier_id": "verifier-mac-arm64",
                "status": "owner_reported",
            },
        },
    }


def verify_receipt_payload(passport: Any) -> dict[str, Any]:
    """Fail-closed validation of a crust/factory-passport/v1 JSON object (schema + digest + anti-elevation).

    Explicitly reports offline_schema_and_digest_check_only; does NOT claim full proof replay.
    """
    controller, _runner = _load_factory_modules()
    if not isinstance(passport, dict):
        return {
            "schema": "crust/studio-factory-verify/v1",
            "ok": False,
            "mode": "offline_schema_and_digest_check_only",
            "error": "receipt must be a JSON object",
        }
    try:
        controller.validate_passport(passport)
    except Exception as exc:
        return {
            "schema": "crust/studio-factory-verify/v1",
            "ok": False,
            "mode": "offline_schema_and_digest_check_only",
            "error": str(exc),
        }
    return {
        "schema": "crust/studio-factory-verify/v1",
        "ok": True,
        "mode": "offline_schema_and_digest_check_only",
        "note": "Validated schema, content_sha256, anti-elevation, and network_isolation.enforced. Full independent verification still requires re-running crust program, Lean 4, and LiteSVM.",
        "job_id": passport["job_id"],
        "state": passport["state"],
        "release_candidate": passport["release_candidate"],
        "content_sha256": passport["content_sha256"],
        "gates": passport["gates"],
        "network_isolation": passport.get("environment_evidence", {}).get("network_isolation"),
    }
