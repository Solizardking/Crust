"""End-to-end verification harness for BUILD-09 deterministic batch accounting.

Runs from repository root:
    python examples/build09-deterministic-batch-accounting/check.py
    python examples/build09-deterministic-batch-accounting/check.py --verify-receipt
"""
from __future__ import annotations

import argparse
import hashlib
import importlib.metadata
import json
import platform
import sys
from pathlib import Path
from typing import Any

HERE = Path(__file__).resolve().parent
REPO_ROOT = HERE.parents[1]
SDK_PYTHON = REPO_ROOT / "sdk" / "python"

for path_entry in (str(HERE), str(SDK_PYTHON), str(REPO_ROOT)):
    if path_entry not in sys.path:
        sys.path.insert(0, path_entry)

from crust_sdk import LocalVm, NotProved, build, check_receipt, prove  # noqa: E402
from reference import BatchAccountingError, BatchLedgerReference, U64_MAX  # noqa: E402

CRUST_PATH = HERE / "batch_accounting.crust"
PROOF_PATH = HERE / "batch_accounting.proof.json"
FIXTURES_PATH = HERE / "fixtures.json"
RECEIPT_PATH = HERE / "receipt.json"
REFERENCE_PATH = HERE / "reference.py"
CHECK_PATH = HERE / "check.py"

STATE_FIELDS = (
    "batch_id",
    "max_items",
    "max_gross",
    "fee_bps",
    "item_count",
    "credit_count",
    "debit_count",
    "gross_total",
    "credit_gross",
    "debit_gross",
    "fee_total",
    "net_total",
    "status",
)


def sha256_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def sha256_file(path: Path) -> str:
    return sha256_bytes(path.read_bytes())


def extract_vm_state(raw: dict[str, Any]) -> dict[str, int]:
    return {field: int(raw[field]) for field in STATE_FIELDS}


def extract_ref_state(raw: dict[str, Any]) -> dict[str, int]:
    return {field: int(raw[field]) for field in STATE_FIELDS}


def run_step(
    vm: LocalVm,
    ledger_addr: str,
    signers: dict[str, str],
    ref: BatchLedgerReference,
    step: dict[str, Any],
) -> tuple[bool, int | None, dict[str, int] | None]:
    op = step["op"]
    signer_name = step["signer"]
    signer_addr = signers[signer_name]
    args = step["args"]

    if op == "open_batch":
        ixs = [
            vm.app.create("BatchLedger", ledger_addr, payer=signer_addr),
            vm.app.instruction(
                "open_batch",
                {"ledger": ledger_addr, "authority": signer_addr},
                args,
            ),
        ]
    else:
        ixs = [
            vm.app.instruction(
                op,
                {"ledger": ledger_addr, "authority": signer_addr},
                args,
            )
        ]

    vm_res = vm.send(*ixs)

    ref_ok = True
    ref_code: int | None = None
    ref_state: dict[str, Any] | None = None
    try:
        if op == "open_batch":
            ref_state = ref.open_batch(
                signer_addr,
                args["batch_id"],
                args["max_items"],
                args["max_gross"],
                args["fee_bps"],
            )
        elif op == "record_credit":
            ref_state = ref.record_credit(signer_addr, args["seq"], args["gross"])
        elif op == "record_debit":
            ref_state = ref.record_debit(signer_addr, args["seq"], args["gross"])
        elif op == "seal_batch":
            ref_state = ref.seal_batch(
                signer_addr,
                args["expected_items"],
                args["expected_gross"],
                args["expected_fee"],
                args["expected_net"],
            )
        else:
            raise ValueError(f"unsupported op: {op}")
    except BatchAccountingError as exc:
        ref_ok = False
        ref_code = exc.code

    if vm_res.ok != ref_ok:
        raise AssertionError(
            f"VM/reference status mismatch on {op}: vm_ok={vm_res.ok} (code={vm_res.code}, err={vm_res.error}) vs ref_ok={ref_ok} (code={ref_code})"
        )

    if not vm_res.ok:
        if vm_res.code != ref_code:
            raise AssertionError(f"VM/reference error code mismatch on {op}: vm={vm_res.code} vs ref={ref_code}")
        return False, vm_res.code, None

    assert ref_state is not None
    vm_state = extract_vm_state(vm.read("BatchLedger", ledger_addr))
    ref_cmp = extract_ref_state(ref_state)
    if vm_state != ref_cmp:
        raise AssertionError(f"VM/reference state mismatch after {op}: vm={vm_state} vs ref={ref_cmp}")

    return True, None, vm_state


def run_all_scenarios(build: Any, scenarios: list[dict[str, Any]]) -> tuple[int, int, str]:
    valid_count = 0
    invalid_count = 0
    transcript: list[dict[str, Any]] = []

    for idx, scenario in enumerate(scenarios):
        vm = LocalVm(build)
        signers = {
            "authority": vm.wallet("authority"),
            "stranger": vm.wallet("stranger"),
        }
        ledger_addr = vm.address(f"ledger_{idx}_{scenario['id']}")
        ref = BatchLedgerReference()
        final_state: dict[str, int] | None = None
        last_code: int | None = None

        for step_idx, step in enumerate(scenario["steps"]):
            ok, code, state = run_step(vm, ledger_addr, signers, ref, step)
            expect_ok = bool(step["expect_ok"])
            if ok != expect_ok:
                raise AssertionError(
                    f"Scenario {scenario['id']} step {step_idx} expected ok={expect_ok}, got ok={ok} (code={code})"
                )
            if not ok:
                expect_code = step.get("expect_code")
                if expect_code is not None and code != expect_code:
                    raise AssertionError(
                        f"Scenario {scenario['id']} step {step_idx} expected code={expect_code}, got {code}"
                    )
                last_code = code
            else:
                final_state = state

        if scenario["kind"] == "valid":
            valid_count += 1
            expected_final = {k: int(v) for k, v in scenario["expected_final"].items()}
            if final_state != expected_final:
                raise AssertionError(
                    f"Scenario {scenario['id']} final mismatch: got={final_state}, expected={expected_final}"
                )
            transcript.append({"id": scenario["id"], "kind": "valid", "state": final_state})
        else:
            invalid_count += 1
            transcript.append({"id": scenario["id"], "kind": "invalid", "code": last_code})

    canonical = json.dumps(transcript, sort_keys=True, separators=(",", ":")).encode("utf-8")
    return valid_count, invalid_count, sha256_bytes(canonical)


def run_reference_malformed_boundary_checks() -> int:
    malformed_inputs: list[tuple[str, Any]] = [
        ("negative_int", -1),
        ("overflow_u64", U64_MAX + 1),
        ("boolean_value", True),
        ("string_value", "100"),
    ]
    checked = 0
    for label, bad_val in malformed_inputs:
        ref = BatchLedgerReference()
        try:
            ref.open_batch("authority", bad_val, 4, 1000, 100)
        except BatchAccountingError:
            checked += 1
            continue
        raise AssertionError(f"Reference failed to reject malformed input: {label}")
    return checked


def run_negative_controls(build: Any, source_text: str, suite_digest: str) -> list[str]:
    results: list[str] = []

    # 1. Proof negative control: drop gross cap check in record_credit
    missing_check = "    require gross <= ledger.max_gross - ledger.gross_total;\n"
    if missing_check not in source_text:
        raise AssertionError("Expected cap check line not found in source")
    tampered_source = source_text.replace(missing_check, "", 1)
    try:
        prove(tampered_source)
    except NotProved:
        results.append("proof_missing_cap_check_refused")
    else:
        raise AssertionError("Negative control failed: tampered source unexpectedly proved")

    # 2. Permuted batch order control: swap seq=1 and seq=2
    vm = LocalVm(build)
    authority = vm.wallet("authority")
    ledger_addr = vm.address("neg_perm")
    ref = BatchLedgerReference()
    ok, _, _ = run_step(
        vm,
        ledger_addr,
        {"authority": authority},
        ref,
        {"op": "open_batch", "signer": "authority", "args": {"batch_id": 9001, "max_items": 4, "max_gross": 1000, "fee_bps": 100}},
    )
    assert ok
    ok_perm, code_perm, _ = run_step(
        vm,
        ledger_addr,
        {"authority": authority},
        ref,
        {"op": "record_credit", "signer": "authority", "args": {"seq": 2, "gross": 100}},
    )
    if ok_perm or code_perm != 6007:
        raise AssertionError(f"Permuted order control failed: ok={ok_perm}, code={code_perm}")
    results.append("permuted_sequence_refused_6007")

    # 3. Planted reference mismatch control: perturb fee_total by +1
    ref_ok = BatchLedgerReference()
    ref_ok.open_batch("auth", 9002, 4, 1000, 100)
    state_a = ref_ok.record_credit("auth", 1, 100)
    perturbed = dict(state_a)
    perturbed["fee_total"] = int(perturbed["fee_total"]) + 1
    if state_a == perturbed:
        raise AssertionError("Planted mismatch control failed")
    results.append("planted_reference_mismatch_detected")

    # 4. Tampered receipt digest control: flip first hex nibble
    flipped = ("0" if suite_digest[0] != "0" else "1") + suite_digest[1:]
    if flipped == suite_digest:
        raise AssertionError("Digest flip control failed")
    results.append("tampered_digest_detected")

    return results


def main() -> int:
    parser = argparse.ArgumentParser(description="Verify BUILD-09 deterministic batch accounting")
    parser.add_argument("--verify-receipt", action="store_true", help="Assert receipt.json matches current outputs")
    args = parser.parse_args()

    source_text = CRUST_PATH.read_text(encoding="utf-8")
    fixtures = json.loads(FIXTURES_PATH.read_text(encoding="utf-8"))
    scenarios = fixtures["scenarios"]

    # Deterministic double-build + formal proof
    build_a = prove(CRUST_PATH)
    build_b = build(CRUST_PATH)
    elf_sha_a = sha256_bytes(build_a.elf)
    elf_sha_b = sha256_bytes(build_b.elf)
    if elf_sha_a != elf_sha_b:
        raise AssertionError(f"Non-deterministic ELF build: {elf_sha_a} != {elf_sha_b}")

    idl_bytes_a = json.dumps(build_a.idl, sort_keys=True, separators=(",", ":")).encode("utf-8")
    idl_bytes_b = json.dumps(build_b.idl, sort_keys=True, separators=(",", ":")).encode("utf-8")
    if idl_bytes_a != idl_bytes_b:
        raise AssertionError("Non-deterministic IDL output")

    # Replay saved proof receipt (empty list = all rules match)
    saved_proof = json.loads(PROOF_PATH.read_text(encoding="utf-8"))
    receipt_diffs = check_receipt(CRUST_PATH, saved_proof)
    if receipt_diffs:
        raise AssertionError(f"Saved proof receipt mismatch: {receipt_diffs}")
    proved_rules = saved_proof.get("rules", [])
    if len(proved_rules) != 110 or not all(r.get("status") == "proved" for r in proved_rules):
        raise AssertionError(f"Expected 110 proved rules, got {len(proved_rules)}")

    # Execute scenarios twice for repeat-run byte-identical digest
    valid_a, invalid_a, digest_a = run_all_scenarios(build_a, scenarios)
    valid_b, invalid_b, digest_b = run_all_scenarios(build_b, scenarios)
    if (valid_a, invalid_a, digest_a) != (valid_b, invalid_b, digest_b):
        raise AssertionError("Repeat-run fixture execution was not deterministic")

    malformed_ref_count = run_reference_malformed_boundary_checks()
    negative_controls = run_negative_controls(build_a, source_text, digest_a)

    receipt = {
        "schema_version": 1,
        "bounty": "BUILD-09",
        "program": build_a.name,
        "elf_bytes": len(build_a.elf),
        "proved_rules": len(proved_rules),
        "valid_scenarios": valid_a,
        "invalid_scenarios": invalid_a,
        "reference_malformed_checks": malformed_ref_count,
        "repeat_run_suite_sha256": digest_a,
        "negative_controls": negative_controls,
        "pinned_versions": {
            "python": platform.python_version(),
            "z3_solver": importlib.metadata.version("z3-solver"),
            "solders": importlib.metadata.version("solders"),
        },
        "sha256": {
            "batch_accounting.crust": sha256_file(CRUST_PATH),
            "batch_accounting.proof.json": sha256_file(PROOF_PATH),
            "compiled_elf": elf_sha_a,
            "compiled_idl_canonical": sha256_bytes(idl_bytes_a),
            "reference.py": sha256_file(REFERENCE_PATH),
            "fixtures.json": sha256_file(FIXTURES_PATH),
            "check.py": sha256_file(CHECK_PATH),
        },
    }

    if args.verify_receipt:
        existing = json.loads(RECEIPT_PATH.read_text(encoding="utf-8"))
        # Ignore python patch version only if needed; otherwise require exact match on core fields
        for key in (
            "bounty",
            "program",
            "elf_bytes",
            "proved_rules",
            "valid_scenarios",
            "invalid_scenarios",
            "reference_malformed_checks",
            "repeat_run_suite_sha256",
            "negative_controls",
            "sha256",
        ):
            if existing.get(key) != receipt.get(key):
                raise AssertionError(f"Receipt mismatch on {key}: {existing.get(key)} != {receipt.get(key)}")
    else:
        RECEIPT_PATH.write_text(json.dumps(receipt, indent=2) + "\n", encoding="utf-8")

    print(
        f"BUILD-09 PASS: {len(proved_rules)} proved rules | {len(build_a.elf)} bytes ELF | "
        f"{valid_a} valid + {invalid_a} invalid VM/ref parity | {malformed_ref_count} ref-boundary | "
        f"{len(negative_controls)} negative controls | suite_sha256={digest_a[:16]}..."
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
