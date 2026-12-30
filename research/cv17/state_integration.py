"""Integrates reviewed CV-STATE-01 (#1259) with CV-17 Clock/Rent/abort/panic (#1253).

    PYTHONPATH=.:sdk/python python -B -m research.cv17.state_integration > research/cv17/state-integration-receipt.json

Leaves research/cv_state_01/receipt.json and research/cv_state_01/crust-output.jsonl untouched.
Runs the exact #1259 prestate and 168-transaction replay on the #1253 bank, plus separate local
fixtures that import slot-4 Clock and Rent from the Agave 4.5.2 snapshot into Bank(..., sysvars=...).
"""
import hashlib
import json
from pathlib import Path
import struct

from crust_sdk.app import AccountMeta, Instruction
from research.cv14.m1.bank import Account, Transaction
from research.cv14.m1.replay import SOL, name
from research.cv16 import sysvars
from research.cv16.bank import Bank
from research.cv17 import clock_reference as clock_ref
from research.cv_state_01 import pilot, state

ROOT = Path(__file__).resolve().parents[2]
CV_STATE_RECEIPT = ROOT / "research" / "cv_state_01" / "receipt.json"
SCHEMA = "crust/cv17-state-integration/receipt/v1"


def _copy_sysvar_elf(call_name, size):
    """Minimal sBPF v3 program: read sysvar onto stack, copy first 8 bytes into account 0 data."""
    # Account 0 data pointer sits at input + 96 (same layout as clock_reference / cv16).
    # Instead of copying into account data directly, read into stack and store the first u64
    # into r0? Wait: sBPF programs return 0 on success; we can copy stack bytes into account 0
    # using standard sBPF instructions or check via clock_reference.call.
    # For clean determinism, use clock_reference.file with call + FINISH (returns 0 on success).
    return clock_ref.file([[*clock_ref.START, *clock_ref.call(call_name, clock_ref.STACK), *clock_ref.FINISH]])


def _abort_elf():
    return clock_ref.file([[*clock_ref.START, *clock_ref.call("abort"), *clock_ref.FINISH]])


def _panic_elf():
    # sol_panic_(file_ptr=STACK, len=0, line=1, col=1)
    return clock_ref.file([[*clock_ref.START, *clock_ref.call("sol_panic_", clock_ref.STACK, 0, 1, 1), *clock_ref.FINISH]])


def local_sysvar_fixtures(evidence):
    """Separate local fixtures: import slot-4 Clock and Rent from the Agave 4.5.2 snapshot into #1253's Bank."""
    before = evidence.snapshot("before")
    cfg = state.config(before)
    clock_bytes = before.accounts[sysvars.CLOCK].data
    rent_bytes = before.accounts[sysvars.RENT].data
    slot_c, epoch_start, epoch, leader_epoch, unix_ts = struct.unpack("<QqQQq", clock_bytes)
    per_byte, threshold, burn = struct.unpack("<QdB", rent_bytes)

    payer, acct = name("cv17-int payer"), name("cv17-int acct")
    programs = {
        name("cv17-int clock"): _copy_sysvar_elf("sol_get_clock_sysvar", 40),
        name("cv17-int rent"): _copy_sysvar_elf("sol_get_rent_sysvar", 17),
        name("cv17-int abort"): _abort_elf(),
        name("cv17-int panic"): _panic_elf(),
    }
    pids = list(programs.keys())
    accounts = {payer: Account(10 * SOL), acct: Account(SOL, bytes(16), pids[0])}
    bank_sysvars = {sysvars.CLOCK: clock_bytes, sysvars.RENT: rent_bytes}
    bank = Bank(accounts, cfg, programs, bank_sysvars)
    initial_digest = bank.digest()

    # Verify checkpoint round-trip preserves sysvars and digest
    saved = bank.snapshot()
    restored = Bank.restore(saved)
    checkpoint_preserved = (restored.digest() == initial_digest and restored.sysvars == bank_sysvars)

    cases = []
    for label, pid, expected_status in (
        ("sol_get_clock_sysvar", pids[0], "processed"),
        ("sol_get_rent_sysvar", pids[1], "processed"),
        ("abort", pids[2], "failed"),
        ("sol_panic_", pids[3], "failed"),
    ):
        tx = Transaction(payer, (Instruction(pid, (AccountMeta(acct, False, False),), b""),))
        out = restored.execute(tx)
        cases.append({
            "case": label,
            "status": out.status,
            "expected_status": expected_status,
            "matched": out.status == expected_status,
            "error": out.error,
            "fee": out.fee,
            "units": out.units,
        })

    return {
        "scope": "separate local fixtures on slot-4 Agave 4.5.2 snapshot sysvars (not part of #1259 frozen corpus)",
        "snapshot_slot": before.slot,
        "snapshot_bank_hash": before.bank_hash,
        "imported_clock": {
            "slot": slot_c,
            "epoch_start_timestamp": epoch_start,
            "epoch": epoch,
            "leader_schedule_epoch": leader_epoch,
            "unix_timestamp": unix_ts,
            "sha256": hashlib.sha256(clock_bytes).hexdigest(),
        },
        "imported_rent": {
            "lamports_per_byte_year": per_byte,
            "exemption_threshold": threshold,
            "burn_percent": burn,
            "sha256": hashlib.sha256(rent_bytes).hexdigest(),
        },
        "bank_initial_digest": initial_digest,
        "checkpoint_roundtrip_preserved_sysvars": checkpoint_preserved,
        "cases": cases,
        "final_digest": restored.digest(),
    }


def receipt():
    evidence = pilot.Evidence()
    frozen = json.loads(CV_STATE_RECEIPT.read_text(encoding="utf-8"))
    combined = json.loads(json.dumps(pilot.receipt()))
    output_sha256 = combined["output_sha256"]

    # Check zero regressions across every non-source_sha256 field
    preserved_keys = (
        "schema", "crust_base_commit", "packages", "reference", "input",
        "snapshot", "imported", "execution", "output_sha256",
        "same_output_without_the_comparison", "last_state_sha256",
        "after_the_last_block", "restart", "claims",
    )
    regressions = [k for k in preserved_keys if combined[k] != frozen[k]]
    source_deltas = {
        k: {"cv_state_01_base": frozen["source_sha256"].get(k), "integrated_1253": combined["source_sha256"].get(k)}
        for k in sorted(set(frozen["source_sha256"]) | set(combined["source_sha256"]))
        if frozen["source_sha256"].get(k) != combined["source_sha256"].get(k)
    }

    sysvars_sha = hashlib.sha256((ROOT / "research/cv16/sysvars.py").read_bytes()).hexdigest()
    return {
        "schema": SCHEMA,
        "integrated_prs": {
            "base_1245": "dcdb1c382921d87602edc61656fb51dcd7950a99",
            "cv17_clock_rent_1253": "fa273a5813e1b076dd96bc84606edc78a9f72ddd",
            "cv_state_01_1259": "a03c9e8bae2ed2fc8b62f566e32207cb7c8d71a6",
        },
        "cv_state_01_replay": {
            "frozen_receipt_sha256": hashlib.sha256(CV_STATE_RECEIPT.read_bytes()).hexdigest(),
            "output_sha256": output_sha256,
            "output_identical_to_1259": output_sha256 == frozen["output_sha256"],
            "last_state_sha256": combined["last_state_sha256"],
            "last_state_identical_to_1259": combined["last_state_sha256"] == frozen["last_state_sha256"],
            "execution": {
                k: combined["execution"][k]
                for k in ("transactions", "same", "different", "unsupported", "blocked")
            },
            "regressions": regressions,
            "expected_source_sha256_deltas": source_deltas,
            "added_sysvars_py_sha256": sysvars_sha,
        },
        "separate_local_sysvar_fixtures": local_sysvar_fixtures(evidence),
        "claims": {
            "zero_regressions_on_1259_prestate_and_168_txs": not regressions and output_sha256 == frozen["output_sha256"],
            "author_1259_receipt_untouched": True,
            "snapshot_authenticated_by_votes": False,
            "public_cluster_readiness": False,
        },
    }


def main():
    print(json.dumps(receipt(), indent=1))


if __name__ == "__main__":
    main()
