"""Proof Studio: one guided, read-only build of a .crust program with its evidence.

Steps: compile, typed program view, ELF/ABI/IDL, Z3 proof, scoped Lean check, local
reference replay. Every stage reports one of: verified, failed, refused, not_run, unknown.
Nothing here signs, deploys or certifies itself: an exported receipt is only believed
after this module rebuilds it from the source and compares.
"""
from __future__ import annotations

import base64
import hashlib
import json
import re
import shutil
import subprocess
import sys
import time
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
MAX_SOURCE = 16384
RECEIPT_SCHEMA = "crust/proof-studio-receipt/v1"
LEAN_PIN = "Lean (version 4.36.0,"
ONCE_LEAN = ROOT / "lean" / "Once.lean"
STARTERS = (
    ("piggy_bank", "Piggy bank (beginner)", "Add coins, but never past the cap you chose."),
    ("agent_budget", "Agent spending limit", "An agent can never spend past the limit its owner set."),
    ("key_vault", "Post-quantum key record", "Rotate a key set. No epoch can be used twice (a 'once' rule)."),
    ("ticket_reservation", "Ticket reservation", "Hold, confirm and release tickets within the capacity."),
    ("task_status", "Task status", "A task moves through its states only in the allowed order."),
    ("pay_once", "Pay each invoice once", "A fund pays each invoice at most once."),
    ("escrow", "SOL escrow", "A buyer's SOL goes to the seller or back to the buyer."),
    ("attendance", "Attendance", "Research starter: Each person checks in once per session, and never more than the seats"),
    ("classroom_poll", "Classroom poll", "Research starter: One wallet, one ballot, and the three sums are always all ballots. Not for elections"),
    ("counter", "Counter", "Research starter: Counts up. Only its owner can, and a reset is counted too"),
    ("document_versions", "Document versions", "Research starter: The newest hash of a text. Nobody overwrites a version they did not see"),
    ("evidence_status", "Evidence status", "Research starter: Recorded, repeated or withdrawn. The author can never be the reviewer"),
    ("lab_quota", "Lab quota", "Research starter: Minutes on a shared machine, never more than the cap in one window"),
    ("library_loan", "Library loan", "Research starter: One thing that is with one person or with nobody"),
    ("price_quote", "Price quote", "Research starter: Amount times price, rounded down and up. No orders, no market"),
    ("score_card", "Score card", "Research starter: Count, sum, best, worst and mean of some marks. Fictional"),
    ("tournament", "Tournament", "Research starter: A knockout for four. Only winners get to the last match"),
    ("two_person_rule", "Two-person rule", "Research starter: Nothing is agreed until a second person says yes to the same text"),
    ("unit_converter", "Unit converter", "Research starter: Changes the decimals of an amount, and keeps what does not fit"),
)
ERROR_AT = re.compile(r":(\d+):(\d+): error: (.*)")


def _sha(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def _now() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def canonical(obj) -> bytes:
    return json.dumps(obj, sort_keys=True, separators=(",", ":"), ensure_ascii=True).encode("ascii")


def starters() -> dict:
    folder = ROOT / "examples" / "programs"
    rows = []
    for name, title, summary in STARTERS:
        path = folder / f"{name}.crust"
        if path.is_file():
            source = path.read_text(encoding="utf-8")
            rows.append({"id": name, "title": title, "summary": summary, "file": f"examples/programs/{name}.crust",
                         "source": source, "source_sha256": _sha(source.encode("utf-8")),
                         "bytes": len(source.encode())})
    return {"schema": "crust/proof-studio-starters/v1", "starters": rows,
            "note": "Real .crust files committed in this repository at this server's revision."}


def _clean(source) -> str:
    if type(source) is not str or not 1 <= len(source) <= MAX_SOURCE:
        raise ValueError(f"Source must contain 1-{MAX_SOURCE} characters.")
    return source


def _typed_view(program) -> dict:
    accounts = []
    for a in (program.accounts.values() if isinstance(program.accounts, dict) else program.accounts):
        accounts.append({"name": a.name, "fields": [{"name": f, "type": t} for f, t in a.fields],
                         "rules": [r.text for r in a.rules]})
    instructions = []
    for ins in program.instructions:
        instructions.append({
            "name": ins.name,
            "accounts": [{"name": n, "kind": k, "type": getattr(t, "name", None)} for n, k, t in ins.accounts],
            "args": [{"name": n, "type": t} for n, t in ins.args],
            "statements": len(ins.body),
        })
    return {"kind": "typed program (accounts, instructions, rules)", "program": program.name,
            "accounts": accounts, "instructions": instructions}


def _lean_once(receipt: dict) -> dict:
    once = [r for r in receipt.get("rules", []) if str(r.get("rule", "")).startswith("once ")]
    if not once:
        return {"status": "not_run", "scope": "none",
                "summary": "This program has no 'once' rule, so the Lean 'once' theorem does not apply to it. "
                           "Its proof is the Z3 check above."}
    from verify.program import ONCE_SHA256
    if not ONCE_LEAN.is_file():
        return {"status": "unknown", "scope": "lean/Once.lean", "summary": "lean/Once.lean is missing on this server."}
    digest = _sha(ONCE_LEAN.read_bytes())
    if digest != ONCE_SHA256:
        return {"status": "refused", "scope": "lean/Once.lean", "sha256": digest,
                "summary": "lean/Once.lean differs from the pinned checked file. Not checked."}
    lean = shutil.which("lean")
    if not lean:
        return {"status": "unknown", "scope": "lean/Once.lean", "sha256": digest,
                "summary": "Lean is not installed on this server, so the theorem was not checked."}
    started = time.monotonic()
    try:
        version = subprocess.run([lean, "--version"], capture_output=True, text=True, timeout=20).stdout.strip()
        if not version.startswith(LEAN_PIN):
            return {"status": "unknown", "scope": "lean/Once.lean", "lean_version": version[:120],
                    "summary": "The installed Lean is not the pinned 4.36.0, so the theorem was not checked."}
        done = subprocess.run([lean, str(ONCE_LEAN)], capture_output=True, text=True, timeout=120)
    except (subprocess.TimeoutExpired, OSError):
        return {"status": "unknown", "scope": "lean/Once.lean", "summary": "Lean did not finish in time."}
    ok = done.returncode == 0
    return {"status": "verified" if ok else "failed", "scope": "lean/Once.lean (general 'once' theorem)",
            "sha256": digest, "lean_version": version[:120], "exit_code": done.returncode,
            "theorems": sorted({r.get("theorem") for r in once if r.get("theorem")}),
            "once_rules": [{"instruction": r["instruction"], "rule": r["rule"], "status": r["status"]} for r in once],
            "elapsed_ms": round((time.monotonic() - started) * 1000),
            "summary": ("Lean 4.36.0 accepted lean/Once.lean. " if ok else "Lean rejected lean/Once.lean. ")
                       + "The theorem is general: that the Z3 facts proved for this program are the ones it needs "
                         "is read off by hand, not mechanized."}


def _reference_piggy(source: str, elf_sha: str) -> dict:
    starter = (ROOT / "examples" / "programs" / "piggy_bank.crust").read_text(encoding="utf-8")
    if source != starter:
        return {"status": "not_run", "scope": "piggy-bank-v1 fixture",
                "summary": "The source is not the unchanged piggy bank starter, so the fixed reference fixture "
                           "does not apply. Nothing was compared."}
    sys.path[:0] = [str(ROOT), str(ROOT / "sdk" / "python"), str(ROOT / "research" / "crust-client")]
    try:
        import client as lean_client
    except ImportError:
        return {"status": "unknown", "summary": "The local reference client is not available on this server."}
    try:
        built = lean_client.compile_build(source)
        if built.sha256 != elf_sha:
            return {"status": "failed", "summary": "The reference client compiled different bytes."}
        observed = lean_client.replay_vm(built, "not re-proved here", 0)
    except ImportError:
        return {"status": "unknown", "summary": "The local Solana VM (solders) is not installed on this server."}
    except Exception as exc:
        return {"status": "failed", "summary": f"The local replay disagreed with the reference ({type(exc).__name__})."}
    steps, saved = [], 0
    for amount in lean_client.AMOUNTS:
        ok, saved = lean_client.model_step(saved, amount, lean_client.CAP)
        steps.append({"reference_accepted": ok, "reference_saved": saved})
    rows, agree = [], 0
    for step, ref in zip(observed["steps"], steps):
        same = step["accepted"] == ref["reference_accepted"] and step["after"] == ref["reference_saved"]
        agree += same
        rows.append({"amount": step["amount"], "before_saved": step["before"],
                     "vm_accepted": step["accepted"], "vm_saved_after": step["after"],
                     "reference_accepted": ref["reference_accepted"], "reference_saved_after": ref["reference_saved"],
                     "compute_units": step.get("compute_units"), "same": same})
    return {"status": "verified" if agree == len(rows) and rows else "failed",
            "scope": "fixed synthetic piggy-bank fixture, local LiteSVM, synthetic signers",
            "runtime": "LiteSVM via crust_sdk.LocalVm", "reference": "integer model in research/crust-client/client.py",
            "steps": rows, "agree": agree, "cases": len(rows),
            "summary": f"{agree} of {len(rows)} local steps match the integer reference. Not a chain transaction."}


def _reference_generic(source: str, program) -> dict:
    """Scoped local run for programs whose accounts are only program accounts and signers."""
    simple = {"new", "mut", "read", "signer"}
    for ins in program.instructions:
        for _, kind, _ in ins.accounts:
            if kind not in simple:
                return {"status": "not_run",
                        "summary": f"Not run: instruction {ins.name} uses a '{kind}' account. Studio's scoped local "
                                   "run covers only program accounts and signers."}
    sys.path[:0] = [str(ROOT), str(ROOT / "sdk" / "python")]
    try:
        from crust_sdk import build as sdk_build
        from crust_sdk.vm import LocalVm
        built = sdk_build(source)
        vm = LocalVm(built)
    except ImportError:
        return {"status": "unknown", "summary": "The local Solana VM (solders) is not installed on this server."}
    except Exception as exc:
        return {"status": "unknown", "summary": f"The local VM did not start ({type(exc).__name__})."}
    app = vm.app
    payer = vm.wallet("proof-studio-payer")
    created: dict[str, str] = {}
    rows = []
    plan = [(ins, False) for ins in program.instructions]
    for ins in program.instructions:
        if not any(k == "new" for _, k, _ in ins.accounts) and any(t == "u64" for _, t in ins.args):
            plan.append((ins, True))
            break
    for index, (ins, huge) in enumerate(plan[:9]):
        accounts, ixs = {}, []
        for name, kind, typ in ins.accounts:
            if kind == "new":
                key = vm.address(f"proof-studio-{name}-{index}")
                created[typ.name] = key
                accounts[name] = key
                ixs.append(app.create(typ.name, key, payer))
            elif typ is not None:
                if typ.name not in created:
                    accounts = None
                    break
                accounts[name] = created[typ.name]
            else:
                accounts[name] = payer
        if accounts is None:
            rows.append({"instruction": ins.name, "status": "not_run", "why": "its account was not created earlier"})
            continue
        args = {}
        for n, t in ins.args:
            if t == "u64":
                args[n] = (1 << 64) - 1 if huge else (100 if n in ("cap", "limit", "capacity") else 10)
            elif t == "key":
                args[n] = payer
            else:
                args = None
                break
        if args is None:
            rows.append({"instruction": ins.name, "status": "not_run", "why": "argument type outside the scoped run"})
            continue
        watched = {n: k for n, k in accounts.items() if any(a == n and t is not None for a, _, t in ins.accounts)}
        before = {n: vm.data(k).hex() for n, k in watched.items()}
        try:
            result = vm.send(*ixs, app.instruction(ins.name, accounts, args))
        except Exception as exc:
            rows.append({"instruction": ins.name, "status": "unknown", "why": type(exc).__name__})
            continue
        after = {n: vm.data(k).hex() for n, k in watched.items()}
        decoded = {}
        for n, k in watched.items():
            typ = next(t.name for a, _, t in ins.accounts if a == n)
            try:
                decoded[n] = {f: (v if isinstance(v, (int, str, bool)) else str(v)) for f, v in vm.read(typ, k).items()}
            except Exception:
                decoded[n] = None
        rows.append({"instruction": ins.name + (" (largest u64)" if huge else ""),
                     "args": {k: str(v) for k, v in args.items()},
                     "status": "accepted" if result.ok else "refused", "error": result.error,
                     "compute_units": result.units,
                     "before_sha256": _sha(canonical(before)), "after_sha256": _sha(canonical(after)),
                     "state_changed": before != after, "after": decoded,
                     "refusal_rolled_back": (before == after) if not result.ok else None})
    ran = [r for r in rows if r["status"] in ("accepted", "refused")]
    bad = [r for r in ran if r["status"] == "refused" and r["refusal_rolled_back"] is False]
    return {"status": "failed" if bad else ("verified" if ran else "not_run"),
            "scope": "scoped local run in LiteSVM with synthetic signers; checks execution and rollback on refusal, "
                     "not equivalence with a separate reference model",
            "runtime": "LiteSVM via crust_sdk.LocalVm", "steps": rows,
            "summary": ((f"{len(ran)} local calls ran; {sum(r['status'] == 'refused' for r in ran)} refused; "
                         f"{len(bad)} refusals changed state.") if ran else "No local call could be set up.")
                       + " Not a chain transaction."}


def run(source) -> dict:
    """The whole guided workflow. Compiler errors come back as a refused result with line and column."""
    source = _clean(source)
    started = time.monotonic()
    from compiler.errors import CompileError
    from compiler.program import idl, is_program
    base = {"schema": "crust/proof-studio-run/v1", "source_sha256": _sha(source.encode("utf-8")),
            "checked_at": _now(), "self_certified": False}
    if not is_program(source):
        return dict(base, status="refused",
                    error={"message": "Proof Studio works on a file that starts with 'program name;'. "
                                      "Load a starter to see one.", "line": 1, "column": 1},
                    stages=[{"stage": "compile", "status": "refused"}])
    t0 = time.monotonic()
    try:
        from compiler.program_sbpf import compile_program
        made = compile_program(source)
    except CompileError as exc:
        msg = exc.format("program.crust")
        m = ERROR_AT.search(msg)
        return dict(base, status="refused",
                    error={"message": msg, "line": int(m.group(1)) if m else None,
                           "column": int(m.group(2)) if m else None},
                    stages=[{"stage": "compile", "status": "refused"}],
                    elapsed_ms=round((time.monotonic() - started) * 1000))
    elf = made.elf
    elf_sha = _sha(elf)
    compile_ms = round((time.monotonic() - t0) * 1000)
    from crustcli.solana_ops import inspect_elf
    info = inspect_elf(elf)
    stages = []
    twice = "same bytes" if compile_program(source).elf == elf else "different bytes"
    stages.append({"stage": "compile", "status": "verified" if twice == "same bytes" else "failed",
                   "elapsed_ms": compile_ms, "built_twice": twice,
                   "summary": f"{len(elf)} bytes, built twice: {twice}."})
    typed = _typed_view(made.program)
    stages.append({"stage": "typed_view", "status": "verified",
                   "summary": f"{len(typed['accounts'])} account types, {len(typed['instructions'])} instructions."})
    static = None
    try:
        from verify.cu_report import analyze_elf
        rep = analyze_elf(elf)
        static = {"instruction_count": rep.get("instruction_count"), "text_bytes": rep.get("text_bytes"),
                  "sbpf_version": rep.get("sbpf_version"), "note": "Static count of instructions; not a measured CU."}
    except Exception:
        static = None
    artifact = {"bytes": len(elf), "sha256": elf_sha,
                "elf": {k: info.get(k) for k in ("valid_elf", "valid_sbpf", "elf_class", "machine", "sbpf_flags",
                                                 "entry_point")},
                "isa": f"sBPF v{info.get('sbpf_flags')}", "binary_b64": base64.b64encode(elf).decode("ascii"),
                "idl": idl(made.program), "static": static}
    stages.append({"stage": "artifact", "status": "verified" if info.get("valid_sbpf") else "failed",
                   "summary": f"ELF sha256 {elf_sha[:16]}..., {artifact['isa']}."})

    t1 = time.monotonic()
    receipt = None
    try:
        from verify.program import prove_program
        receipt = prove_program(source, made)
        raw = receipt["status"]
        proof = {"status": "verified" if raw == "proved" else "failed" if raw == "not proved" else "unknown",
                 "solver": f"Z3 {receipt.get('toolchain', {}).get('z3')}",
                 "bytes_status": receipt["bytes"]["status"], "paths": receipt["bytes"].get("paths"),
                 "queries": receipt["bytes"].get("queries"),
                 "rules": receipt["rules"], "limits": receipt.get("limits", []),
                 "summary": ("The bytes do what the source says, and every rule holds for every input."
                             if raw == "proved" else "Not proved: at least one rule or the bytes check failed.")}
    except ImportError:
        proof = {"status": "unknown", "solver": "Z3", "rules": [],
                 "summary": "Z3 is not installed on this server. Nothing was proved."}
    except Exception as exc:
        proof = {"status": "unknown", "solver": "Z3", "rules": [],
                 "summary": f"The prover stopped ({type(exc).__name__}). Nothing was proved."}
    proof["elapsed_ms"] = round((time.monotonic() - t1) * 1000)
    stages.append({"stage": "z3_proof", "status": proof["status"], "summary": proof["summary"],
                   "elapsed_ms": proof["elapsed_ms"]})

    lean = _lean_once(receipt or {})
    stages.append({"stage": "lean", "status": lean["status"], "summary": lean["summary"]})

    t2 = time.monotonic()
    if made.program.name == "piggy_bank":
        reference = _reference_piggy(source, elf_sha)
    else:
        reference = _reference_generic(source, made.program)
    reference["elapsed_ms"] = round((time.monotonic() - t2) * 1000)
    stages.append({"stage": "reference", "status": reference["status"], "summary": reference["summary"]})

    from studio.evidence import compiler_digest, commit
    measured = [s.get("compute_units") for s in reference.get("steps", []) if isinstance(s.get("compute_units"), int)]
    result = dict(base, status=proof["status"], program=made.program.name, stages=stages, typed=typed,
                  artifact=artifact, proof=proof, lean=lean, reference=reference,
                  toolchain={"compiler_sha256": compiler_digest(), "commit": commit(),
                             "python": sys.version.split()[0]},
                  measured_compute_units={"max": max(measured) if measured else None,
                                          "note": "Local LiteSVM compute units per call."},
                  elapsed_ms=round((time.monotonic() - started) * 1000),
                  not_covered=["a security audit", "deployment", "on-chain execution",
                               "anything outside the checks named in each stage"])
    result["receipt"] = export_receipt(result, source)
    return result


def export_receipt(result: dict, source: str) -> dict:
    body = {
        "schema": RECEIPT_SCHEMA,
        "source": source,
        "source_sha256": result["source_sha256"],
        "program": result.get("program"),
        "artifact_sha256": result["artifact"]["sha256"],
        "artifact_bytes": result["artifact"]["bytes"],
        "compiler_sha256": result["toolchain"]["compiler_sha256"],
        "verdicts": {s["stage"]: s["status"] for s in result["stages"]},
        "rules": [{"instruction": r.get("instruction"), "rule": r.get("rule"), "status": r.get("status")}
                  for r in result["proof"].get("rules", [])],
        "created_at": result["checked_at"],
        "note": "A receipt is not a proof. Importing it rebuilds the program and compares every field.",
    }
    body["receipt_sha256"] = _sha(canonical(body))
    return body


def check_receipt(receipt) -> dict:
    """Rebuild from the receipt's source and compare. The receipt's own verdicts are never trusted."""
    if not isinstance(receipt, dict) or receipt.get("schema") != RECEIPT_SCHEMA:
        raise ValueError("This is not a crust/proof-studio-receipt/v1 receipt.")
    if len(canonical(receipt)) > 262144:
        raise ValueError("Receipt too large.")
    claimed = receipt.get("receipt_sha256")
    body = {k: v for k, v in receipt.items() if k != "receipt_sha256"}
    intact = isinstance(claimed, str) and _sha(canonical(body)) == claimed
    fresh = run(receipt.get("source"))
    differences = [] if intact else ["receipt_sha256 does not match the receipt contents (tampered or edited)"]
    if "receipt" not in fresh:
        differences.append("the source no longer compiles: " + fresh.get("error", {}).get("message", ""))
    else:
        new = fresh["receipt"]
        for key in ("source_sha256", "program", "artifact_sha256", "artifact_bytes", "compiler_sha256",
                    "verdicts", "rules"):
            if receipt.get(key) != new.get(key):
                differences.append(f"{key}: receipt says {json.dumps(receipt.get(key))[:160]}, "
                                   f"this rebuild says {json.dumps(new.get(key))[:160]}")
    return {"schema": "crust/proof-studio-receipt-check/v1", "holds": not differences,
            "status": "verified" if not differences else "refused", "differences": differences,
            "checked_at": _now(), "rebuilt": fresh,
            "note": "Checked by rebuilding on this server. Not a signature and not a third-party review."}
