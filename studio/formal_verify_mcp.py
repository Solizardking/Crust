"""Crust MCP 2.0 Formal Verification API (Section 3A & 3B).

Provides safe synchronous discovery, strict duplicate-key-refusing receipt
verification, curated pinned Lean kernel checking, Solana program parity
lookup, safe local proof workflow guidance, and local async job prototype tools.

Never executes arbitrary caller-supplied source, shell commands, URLs, or paths.
Never deploys programs or implies a blanket verified badge.
"""
from __future__ import annotations

from datetime import datetime, timezone
import hashlib
import json
from pathlib import Path
import re
import os
import shutil
import subprocess

from studio import verification_jobs, verification_mcp
from studio.caller import require_local, strict_object

ROOT = Path(__file__).resolve().parents[1]
SHA256_RE = re.compile(r"^[0-9a-f]{64}$")
STANDARD_AXIOMS = frozenset({"propext", "Classical.choice", "Quot.sound"})
LOCAL_ONLY = frozenset({"crust_verify_prepare", "crust_verify_job_status", "crust_verify_artifact"})
FORBIDDEN_LEAN_TOKENS = re.compile(r"(sorry|admit|native_decide)")
MAX_RECEIPT_CHARS = 32_768
LEAN_TIMEOUT_SECONDS = 25

# Curated, server-owned targets only. No caller-supplied paths or shell args.
TARGETS = {
    "sbpf-hello": {
        "target_id": "sbpf-hello",
        "language": "crust",
        "kind": "sbpf_elf_and_z3_receipt",
        "program_name": "hello",
        "source_path": "native/examples/hello.crust",
        "compile_target": "sbpf-hello",
        "receipt_path": "verify/receipts/program-proofs.json",
        "compiler_pin": "crust-native-sbpf (main@a29d065e)",
        "z3_pin": "z3-solver (repo pinned)",
        "agave_pin": "agave 4.5.2 (local replay)",
        "artifact_profile": "sBPF v0 ELF",
        "proof_scope": "Compiled instruction-level Z3 specification check against verify/programs.py; not a full runtime/loader audit.",
        "assumptions": ["sBPF instruction semantics model", "Z3 solver soundness", "Solana input layout & rollback on error"],
        "not_run": ["Compute unit limit proof", "ELF loader verification", "Mainnet deployment audit"],
    },
    "sbpf-counter": {
        "target_id": "sbpf-counter",
        "language": "crust",
        "kind": "sbpf_elf_and_z3_receipt",
        "program_name": "counter",
        "source_path": "native/examples/counter.crust",
        "compile_target": "sbpf-counter",
        "receipt_path": "verify/receipts/program-proofs.json",
        "compiler_pin": "crust-native-sbpf (main@a29d065e)",
        "z3_pin": "z3-solver (repo pinned)",
        "agave_pin": "agave 4.5.2 (local replay)",
        "artifact_profile": "sBPF v0 ELF",
        "proof_scope": "Compiled instruction-level Z3 check: increments counter or rejects bad account / u64 overflow.",
        "assumptions": ["sBPF instruction semantics model", "Z3 solver soundness", "Solana account layout"],
        "not_run": ["Compute unit limit proof", "Loader verification"],
    },
    "sbpf-canary": {
        "target_id": "sbpf-canary",
        "language": "crust",
        "kind": "sbpf_elf_and_z3_receipt",
        "program_name": "checked-debit",
        "source_path": "native/examples/checked_debit.crust",
        "compile_target": "sbpf-canary",
        "receipt_path": "verify/receipts/program-proofs.json",
        "compiler_pin": "crust-native-sbpf (main@a29d065e)",
        "z3_pin": "z3-solver (repo pinned)",
        "agave_pin": "agave 4.5.2 (local replay)",
        "artifact_profile": "sBPF v0 ELF + checked-debit.abi.json",
        "proof_scope": "Compiled sBPF checked-debit conservation and underflow refusal.",
        "assumptions": ["sBPF instruction semantics model", "Z3 solver soundness"],
        "not_run": ["Whole-runtime CPI verification"],
    },
    "sbpf-finance": {
        "target_id": "sbpf-finance",
        "language": "crust",
        "kind": "sbpf_elf_and_z3_receipt",
        "program_name": "finance-full",
        "source_path": "native/examples/finance_amm.crust",
        "compile_target": "sbpf-finance-full",
        "receipt_path": "verify/receipts/finance-proofs.json",
        "compiler_pin": "crust-native-sbpf (main@a29d065e)",
        "z3_pin": "z3-solver (repo pinned)",
        "agave_pin": "agave 4.5.2 (local replay)",
        "artifact_profile": "sBPF v0 ELF",
        "proof_scope": "Compiled finance opcodes 3-8 checked with Z3 against verify/finance_spec.py. This is not the smaller Devnet program named finance.",
        "assumptions": ["sBPF semantics model", "Z3 solver soundness"],
        "not_run": ["Economic / market risk audit"],
    },
    "lean-once": {
        "target_id": "lean-once",
        "language": "lean4",
        "kind": "lean_model_theorem",
        "program_name": "Once",
        "source_path": "lean/Once.lean",
        "receipt_path": None,
        "compiler_pin": "Lean 4.36.0",
        "z3_pin": None,
        "agave_pin": None,
        "artifact_profile": "Lean 4 source module",
        "proof_scope": "Abstract Lean 4 model theorem only — NOT an end-to-end compiled sBPF ELF equivalence proof.",
        "assumptions": ["Lean 4 kernel soundness", "Standard Lean axioms only (propext, Classical.choice, Quot.sound)"],
        "not_run": ["Compiled sBPF ELF lowering correspondence"],
    },
    "lean-exact-canary": {
        "target_id": "lean-exact-canary",
        "language": "lean4",
        "kind": "lean_model_theorem",
        "program_name": "ExactCanary",
        "source_path": "native/ExactCanary.lean",
        "receipt_path": None,
        "compiler_pin": "Lean 4.36.0",
        "z3_pin": None,
        "agave_pin": None,
        "artifact_profile": "Lean 4 exact-byte theorem source",
        "proof_scope": "Exact-byte Lean 4 theorem over pinned canary instruction words.",
        "assumptions": ["Lean 4 kernel soundness", "Instruction semantics correspondence"],
        "not_run": ["Solana runtime loader verification"],
    },
    "lean-agent-constitution": {
        "target_id": "lean-agent-constitution",
        "language": "lean4",
        "kind": "lean_model_theorem",
        "program_name": "Constitution",
        "source_path": "research/agent-kit/Constitution.lean",
        "receipt_path": None,
        "compiler_pin": "Lean 4.36.0",
        "z3_pin": None,
        "agave_pin": None,
        "artifact_profile": "Lean 4 agent policy model",
        "proof_scope": "Abstract Lean 4 agent constitution model only — NOT compiled runtime enforcement.",
        "assumptions": ["Lean 4 kernel soundness"],
        "not_run": ["Runtime wallet/RPC enforcement"],
    },
}


def _now_iso() -> str:
    return datetime.now(timezone.utc).replace(microsecond=0).isoformat().replace("+00:00", "Z")


def parse_json_no_duplicate_keys(raw: str) -> dict:
    """Strictly parse a JSON object, refusing duplicate keys at every nesting level."""
    if type(raw) is not str or not 2 <= len(raw) <= MAX_RECEIPT_CHARS:
        raise ValueError(f"receipt_json must be a string of 2-{MAX_RECEIPT_CHARS} chars.")

    parsed = json.loads(raw, object_pairs_hook=strict_object)
    if type(parsed) is not dict:
        raise ValueError("Receipt JSON must be an object.")
    return parsed


def _read_repo_file(rel_path: str) -> tuple[bytes, str] | None:
    full = ROOT / rel_path
    try:
        if full.resolve() != full or not full.is_file():
            return None
        raw = full.read_bytes()
        return raw, hashlib.sha256(raw).hexdigest()
    except OSError:
        return None


def _lookup_recorded_elf(target: dict) -> dict | None:
    rpath = target.get("receipt_path")
    if not rpath:
        return None
    loaded = _read_repo_file(rpath)
    if not loaded:
        return None
    raw, receipt_sha = loaded
    data = json.loads(raw.decode("utf-8"))
    if rpath.endswith("program-proofs.json"):
        for item in data.get("programs", []):
            if item.get("program") == target["program_name"]:
                return {"receipt_sha256": receipt_sha, "record": item, "limits": data.get("limits", [])}
    elif rpath.endswith("finance-proofs.json"):
        return {"receipt_sha256": receipt_sha, "record": data, "limits": data.get("limits", data.get("scope", []))}
    return None


def tools(make_tool) -> list[dict]:
    return [
        make_tool(
            "crust_verification_targets",
            "List curated formal verification targets, pinned compiler/Lean/Z3/Agave versions, artifact profiles, and proof scopes. Internal target IDs only.",
            {
                "language": {
                    "type": "string",
                    "enum": ["crust", "lean4"],
                    "description": "Optional language filter (crust or lean4).",
                },
            },
        ),
        make_tool(
            "crust_program_evidence",
            "Return catalog program evidence: exact source/receipt SHA-256, ABI/IDL profile, compiler pin, proof outcome, scope, assumptions, and not-run checks.",
            {
                "target_id": {
                    "type": "string",
                    "enum": sorted(TARGETS),
                    "description": "Curated internal target ID.",
                },
            },
            ["target_id"],
        ),
        make_tool(
            "crust_verify_receipt",
            "Compare the hash in a receipt JSON with the pinned target and with a fresh build. A match identifies the bytes; it proves nothing about them.",
            {
                "receipt_json": {
                    "type": "string",
                    "description": "Canonical JSON receipt string containing target_id and elf_sha256 (or source_sha256).",
                },
            },
            ["receipt_json"],
        ),
        make_tool(
            "crust_lean_check_receipt",
            "Inspect and optionally run the Lean 4 kernel over a curated pinned Lean target, rejecting sorry/admit/native_decide and reporting #print axioms.",
            {
                "target_id": {
                    "type": "string",
                    "enum": sorted(k for k, v in TARGETS.items() if v["language"] == "lean4"),
                    "description": "Curated pinned Lean target ID.",
                },
                "run_kernel": {
                    "type": "boolean",
                    "description": "Local Studio only: run Lean on the pinned file with a time limit (unknown if Lean is missing or too slow).",
                },
            },
            ["target_id"],
        ),
        make_tool(
            "crust_verify_solana_program",
            "Check a known catalog Solana program against its pinned ELF receipt; unknown targets or ELFs return unsupported with local verification workflow.",
            {
                "program_id_or_target": {
                    "type": "string",
                    "description": "Known target ID (e.g. sbpf-hello) or Devnet program name (hello, counter, checked-debit).",
                },
                "observed_elf_sha256": {
                    "type": "string",
                    "description": "Optional 64-char lowercase hex SHA-256 to compare against the pinned catalog ELF.",
                },
            },
            ["program_id_or_target"],
        ),
        make_tool(
            "crust_verify_prepare",
            "Local Studio only: record a verification job for a curated target. No worker is connected yet, so nothing is run or checked.",
            {
                "target_id": {"type": "string", "enum": sorted(TARGETS), "description": "Curated target ID."},
                "check_kind": {"type": "string", "enum": ["receipt_reproof", "lean_kernel", "elf_abi_check"], "description": "Bounded check kind."},
            },
            ["target_id"],
        ),
        make_tool(
            "crust_verify_job_status",
            "Local Studio only: read one of your verification jobs. A queued job has checked nothing.",
            {
                "job_id": {"type": "string", "description": "Verification job ID (vj_...)."},
            },
            ["job_id"],
        ),
        make_tool(
            "crust_verify_artifact",
            "Local Studio only: read the recorded request of one of your verification jobs. It is not a proof.",
            {
                "artifact_id": {"type": "string", "description": "Content-addressed artifact ID (sha256:...)."},
            },
            ["artifact_id"],
        ),
    ]


def verification_targets(args: dict) -> dict:
    lang = args.get("language")
    if lang is not None and lang not in ("crust", "lean4"):
        raise ValueError("Unsupported language filter.")
    rows = [t for t in TARGETS.values() if lang is None or t["language"] == lang]
    return {
        "schema": "crust/verification-targets/v1",
        "read_only": True,
        "generated_at": _now_iso(),
        "count": len(rows),
        "targets": rows,
        "note": "Internal target IDs only. Never accepts caller filesystem paths, URLs, or shell commands.",
    }


def pinned_build(target_id: str) -> str:
    """The hash of one catalog program, built now from its pinned source."""
    from studio.playground import _emit_sbpf
    t = TARGETS[target_id]
    source = (ROOT / t["source_path"]).read_text(encoding="utf-8")
    return hashlib.sha256(_emit_sbpf(source, t["compile_target"])).hexdigest()


def program_evidence(args: dict) -> dict:
    tid = args.get("target_id")
    if type(tid) is not str or tid not in TARGETS:
        raise ValueError("Unknown target_id.")
    t = TARGETS[tid]
    src = _read_repo_file(t["source_path"])
    rec = _lookup_recorded_elf(t)
    return {
        "schema": "crust/program-evidence/v1",
        "read_only": True,
        "generated_at": _now_iso(),
        "target_id": tid,
        "language": t["language"],
        "compiler_pin": t["compiler_pin"],
        "artifact_profile": t["artifact_profile"],
        "source": {
            "path": t["source_path"],
            "available": src is not None,
            "sha256": src[1] if src else None,
            "bytes": len(src[0]) if src else None,
        },
        "recorded_receipt": rec,
        "proof_scope": t["proof_scope"],
        "assumptions": t["assumptions"],
        "not_run": t["not_run"],
        "blanket_verified_badge": False,
    }


def verify_receipt(args: dict) -> dict:
    parsed = parse_json_no_duplicate_keys(args.get("receipt_json"))
    tid = parsed.get("target_id")
    if type(tid) is not str or tid not in TARGETS:
        return {
            "schema": "crust/verify-receipt/v1",
            "status": "unknown",
            "verified": False,
            "reason": "Unknown or unsupported target_id; cannot verify unpinned targets.",
            "self_attestation_accepted": False,
        }
    t = TARGETS[tid]
    if t["language"] == "crust":
        supplied_elf = parsed.get("elf_sha256")
        if type(supplied_elf) is not str or not SHA256_RE.fullmatch(supplied_elf):
            return {
                "schema": "crust/verify-receipt/v1",
                "status": "refused",
                "verified": False,
                "reason": "elf_sha256 must be a 64-character lowercase hex digest.",
                "self_attestation_accepted": False,
            }
        rec = _lookup_recorded_elf(t)
        if not rec or not rec.get("record", {}).get("elf_sha256"):
            return {
                "schema": "crust/verify-receipt/v1",
                "status": "unknown",
                "verified": False,
                "reason": "Pinned repository receipt unavailable.",
                "self_attestation_accepted": False,
            }
        expected_elf = rec["record"]["elf_sha256"]
        # Build the pinned source again, in the compiler's own process.
        from studio import sandbox
        try:
            recompiled_sha, rebuild = sandbox.run("pinned_build", tid), "done"
        except (ValueError, RuntimeError, OSError):
            recompiled_sha, rebuild = None, "failed"
        if supplied_elf == expected_elf and rebuild == "failed":
            return {
                "schema": "crust/verify-receipt/v1",
                "status": "unknown",
                "verified": False,
                "target_id": tid,
                "rebuild": rebuild,
                "reason": "The hash is the pinned one, but the fresh build gave no result. Nothing is concluded.",
                "self_attestation_accepted": False,
            }
        if supplied_elf == expected_elf and recompiled_sha == expected_elf:
            return {
                "schema": "crust/verify-receipt/v1",
                "status": "hash_match",
                "verified": False,
                "target_id": tid,
                "elf_sha256": expected_elf,
                "rebuild": rebuild,
                "recompiled_elf_sha256": recompiled_sha,
                "receipt_sha256": rec["receipt_sha256"],
                "proof_scope": t["proof_scope"],
                "self_attestation_accepted": False,
                "note": "The hash names the pinned program, and a fresh build gave the same bytes. The recorded proof was not run again here.",
            }
        return {
            "schema": "crust/verify-receipt/v1",
            "status": "mismatch",
            "verified": False,
            "target_id": tid,
            "supplied_elf_sha256": supplied_elf,
            "expected_elf_sha256": expected_elf,
            "recompiled_elf_sha256": recompiled_sha,
            "self_attestation_accepted": False,
            "reason": "Supplied ELF digest does not match pinned receipt / recompiled ELF.",
        }

    # Lean target receipt check
    supplied_src = parsed.get("source_sha256")
    if type(supplied_src) is not str or not SHA256_RE.fullmatch(supplied_src):
        return {
            "schema": "crust/verify-receipt/v1",
            "status": "refused",
            "verified": False,
            "reason": "source_sha256 must be a 64-character lowercase hex digest.",
            "self_attestation_accepted": False,
        }
    src = _read_repo_file(t["source_path"])
    if not src:
        return {
            "schema": "crust/verify-receipt/v1",
            "status": "unknown",
            "verified": False,
            "reason": "Pinned Lean source unavailable.",
            "self_attestation_accepted": False,
        }
    if supplied_src == src[1]:
        return {
            "schema": "crust/verify-receipt/v1",
            "status": "hash_match",
            "verified": False,
            "target_id": tid,
            "source_sha256": src[1],
            "self_attestation_accepted": False,
            "note": "The hash names the pinned Lean file. No proof was checked.",
        }
    return {
        "schema": "crust/verify-receipt/v1",
        "status": "mismatch",
        "verified": False,
        "target_id": tid,
        "supplied_source_sha256": supplied_src,
        "expected_source_sha256": src[1],
        "self_attestation_accepted": False,
    }


def lean_check_receipt(args: dict, caller=None) -> dict:
    tid = args.get("target_id")
    run_kernel = args.get("run_kernel", False)
    if type(tid) is not str or tid not in TARGETS or TARGETS[tid]["language"] != "lean4":
        raise ValueError("Unknown curated Lean target_id.")
    if type(run_kernel) is not bool:
        raise ValueError("run_kernel must be a boolean.")
    if run_kernel:
        require_local(caller, "The Lean kernel check")

    t = TARGETS[tid]
    src = _read_repo_file(t["source_path"])
    if not src:
        return {
            "schema": "crust/lean-check-receipt/v1",
            "target_id": tid,
            "status": "unknown",
            "kernel_executed": False,
            "reason": "Pinned Lean source file not found.",
        }
    text = src[0].decode("utf-8", errors="replace")
    forbidden = sorted(set(FORBIDDEN_LEAN_TOKENS.findall(text)))
    if forbidden:
        return {
            "schema": "crust/lean-check-receipt/v1",
            "target_id": tid,
            "source_sha256": src[1],
            "status": "refused",
            "kernel_executed": False,
            "forbidden_tokens": forbidden,
            "reason": f"Refused: source contains unverified axiom/escape tokens: {', '.join(forbidden)}.",
            "model_vs_elf": "Abstract Lean model only; not a compiled sBPF ELF proof.",
        }

    if not run_kernel:
        return {
            "schema": "crust/lean-check-receipt/v1",
            "target_id": tid,
            "source_path": t["source_path"],
            "source_sha256": src[1],
            "status": "static_clean_kernel_not_run",
            "kernel_executed": False,
            "forbidden_tokens": [],
            "model_vs_elf": "Abstract Lean model only; pass run_kernel=true locally to invoke the Lean 4 kernel.",
        }

    lean_bin = shutil.which("lean")
    if not lean_bin:
        return {
            "schema": "crust/lean-check-receipt/v1",
            "target_id": tid,
            "source_sha256": src[1],
            "status": "unknown",
            "kernel_executed": False,
            "reason": "Lean toolchain not installed on this host.",
        }

    try:
        proc = subprocess.run(
            [lean_bin, str(ROOT / t["source_path"])],
            cwd=str(ROOT),
            env={k: os.environ[k] for k in ("PATH", "HOME", "ELAN_HOME", "LANG") if k in os.environ},
            capture_output=True,
            text=True,
            timeout=LEAN_TIMEOUT_SECONDS,
            check=False,
        )
    except subprocess.TimeoutExpired:
        return {
            "schema": "crust/lean-check-receipt/v1",
            "target_id": tid,
            "source_sha256": src[1],
            "status": "unknown",
            "kernel_executed": False,
            "reason": f"Lean kernel timed out after {LEAN_TIMEOUT_SECONDS}s.",
        }

    axioms = sorted({a.strip() for group in re.findall(r"depends on axioms: \[(.*?)\]", proc.stdout, re.S) for a in group.split(",")})
    shown = bool(axioms) or "does not depend on any axioms" in proc.stdout
    extra = sorted(set(axioms) - STANDARD_AXIOMS)
    status = ("failed" if proc.returncode else "refused" if extra else
              "verified_scoped" if shown else "accepted_axioms_not_shown")
    return {
        "schema": "crust/lean-check-receipt/v1",
        "target_id": tid,
        "source_path": t["source_path"],
        "source_sha256": src[1],
        "status": status,
        "kernel_executed": True,
        "exit_code": proc.returncode,
        "axioms_reported": axioms,
        "axioms_not_standard": extra,
        "stderr_excerpt": proc.stderr[:400] if proc.stderr else "",
        "model_vs_elf": "Lean kernel checked the abstract Lean source; this does not by itself prove compiled sBPF ELF equivalence.",
    }


def verify_solana_program(args: dict) -> dict:
    key = args.get("program_id_or_target")
    observed_sha = args.get("observed_elf_sha256")
    if type(key) is not str or not 1 <= len(key) <= 64:
        raise ValueError("Invalid program_id_or_target.")
    if observed_sha is not None and (type(observed_sha) is not str or not SHA256_RE.fullmatch(observed_sha)):
        raise ValueError("observed_elf_sha256 must be 64 lowercase hex characters.")

    alias_map = {
        "hello": "sbpf-hello",
        "counter": "sbpf-counter",
        "checked-debit": "sbpf-canary",
    }
    tid = alias_map.get(key, key)
    if tid not in TARGETS or TARGETS[tid]["language"] != "crust":
        return {
            "schema": "crust/verify-solana-program/v1",
            "status": "unsupported",
            "program_id_or_target": key,
            "reason": "Unknown program or unpinned ELF. Only curated catalog targets are supported.",
            "local_workflow": verification_mcp.workflow(),
        }
    ev = program_evidence({"target_id": tid})
    expected_sha = ev["recorded_receipt"]["record"]["elf_sha256"] if ev.get("recorded_receipt") else None
    parity = None
    if observed_sha is not None and expected_sha is not None:
        parity = "exact_elf_match" if observed_sha == expected_sha else "elf_mismatch"
    return {
        "schema": "crust/verify-solana-program/v1",
        "status": "catalog_supported",
        "target_id": tid,
        "expected_elf_sha256": expected_sha,
        "observed_elf_sha256": observed_sha,
        "byte_parity": parity,
        "proof_scope": ev["proof_scope"],
        "note": "Exact ELF byte parity identifies the artifact; it is NOT a full security audit or deployment authorization.",
    }



def call(name: str, args: dict, caller=None) -> dict:
    if name == "crust_verification_targets":
        return verification_targets(args)
    if name == "crust_program_evidence":
        return program_evidence(args)
    if name == "crust_verify_receipt":
        return verify_receipt(args)
    if name == "crust_lean_check_receipt":
        return lean_check_receipt(args, caller)
    if name == "crust_verify_solana_program":
        return verify_solana_program(args)
    if name == "crust_verify_prepare":
        return verification_jobs.DEFAULT_MANAGER.prepare_job(
            caller,
            target_id=args["target_id"],
            check_kind=args.get("check_kind", "receipt_reproof"),
        )
    if name == "crust_verify_job_status":
        try:
            return verification_jobs.DEFAULT_MANAGER.get_job(
                caller,
                job_id=args["job_id"],
            )
        except KeyError as exc:
            return {"schema": "crust/verification-job/v2", "status": "not_found", "error": exc.args[0]}
    if name == "crust_verify_artifact":
        try:
            return verification_jobs.DEFAULT_MANAGER.get_artifact(
                caller,
                artifact_id=args["artifact_id"],
            )
        except KeyError as exc:
            return {"schema": "crust/verification-artifact/v2", "status": "not_found", "error": exc.args[0]}
    raise ValueError(f"Unknown formal_verify_mcp tool: {name}")
