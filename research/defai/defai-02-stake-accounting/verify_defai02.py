#!/usr/bin/env python3
"""
DEFAI-02 (#812) Independent Stake Accounting Replay & Receipt Verifier.

Strictly offline, deterministic Python stdlib verifier:
  1. Replays all supported fictional stake lifecycle sequences (`fixtures/cases.json`),
     asserting exact post-states, floor-rounding dust conservation, global unit
     conservation, and monotonic epoch replay exclusion.
  2. Replays all unsupported/invalid refusal cases, asserting explicit rejection with
     exact error codes and zero state mutation.
  3. Verifies committed checked-byte proof receipt (`build/stake_accounting.proof.json`)
     and IDL (`build/stake_accounting.idl.json`) against `stake_accounting.crust`.
  4. Verifies `SHA256SUMS` digests across all committed evidence artifacts.
  5. Runs an in-memory negative tamper test confirming mutated inputs fail closed.

Usage:
  python3 verify_defai02.py --check
  python3 verify_defai02.py --check --reprove   # also invokes `crust program --receipt` (requires z3)
"""

from __future__ import annotations

import argparse
import copy
import dataclasses
import hashlib
import json
import subprocess
import sys
from pathlib import Path
from typing import Any

U64_MAX = (1 << 64) - 1
ROOT = Path(__file__).resolve().parent


class AccountingRefusal(Exception):
    def __init__(self, code: str, detail: str = "") -> None:
        super().__init__(f"{code}: {detail}" if detail else code)
        self.code = code


@dataclasses.dataclass
class StakeLedger:
    authority: str
    status: int
    next_epoch: int
    cooldown_end_epoch: int
    principal_deposited: int
    inactive_units: int
    warmup_units: int
    active_units: int
    cooling_units: int
    withdrawn_units: int
    slashed_units: int
    total_rewards_credited: int
    total_dust_retained: int
    total_reward_budget_seen: int

    def assert_invariants(self) -> None:
        assert 0 <= self.status <= 4, f"status out of range: {self.status}"
        for field in dataclasses.fields(self):
            val = getattr(self, field.name)
            if isinstance(val, int):
                assert 0 <= val <= U64_MAX, f"u64 bounds violated on {field.name}: {val}"
        assert self.total_rewards_credited + self.total_dust_retained == self.total_reward_budget_seen, (
            "reward+dust conservation violated"
        )
        buckets = (
            self.inactive_units
            + self.warmup_units
            + self.active_units
            + self.cooling_units
            + self.withdrawn_units
            + self.slashed_units
        )
        assert buckets == self.principal_deposited + self.total_rewards_credited, (
            f"unit conservation violated: buckets={buckets} vs total={self.principal_deposited + self.total_rewards_credited}"
        )


def checked_add(a: int, b: int) -> int:
    res = a + b
    if res > U64_MAX:
        raise AccountingRefusal("U64_OVERFLOW", f"{a} + {b} > U64_MAX")
    return res


def checked_muldiv_floor(a: int, b: int, c: int) -> int:
    if c <= 0:
        raise AccountingRefusal("DIV_BY_ZERO")
    res = (a * b) // c
    if res > U64_MAX:
        raise AccountingRefusal("U64_OVERFLOW", f"muldiv({a},{b},{c}) > U64_MAX")
    return res


def apply_step(ledger: StakeLedger | None, step: dict[str, Any]) -> StakeLedger:
    op = step["op"]
    signer = step["signer"]

    if op == "open_ledger":
        if ledger is not None:
            raise AccountingRefusal("ALREADY_INITIALIZED")
        initial = int(step["initial_units"])
        open_epoch = int(step["open_epoch"])
        if initial <= 0:
            raise AccountingRefusal("ZERO_INITIAL_UNITS")
        if initial > U64_MAX or open_epoch < 0 or open_epoch >= U64_MAX:
            raise AccountingRefusal("U64_OVERFLOW")
        nxt = StakeLedger(
            authority=signer,
            status=0,
            next_epoch=checked_add(open_epoch, 1),
            cooldown_end_epoch=0,
            principal_deposited=initial,
            inactive_units=initial,
            warmup_units=0,
            active_units=0,
            cooling_units=0,
            withdrawn_units=0,
            slashed_units=0,
            total_rewards_credited=0,
            total_dust_retained=0,
            total_reward_budget_seen=0,
        )
        nxt.assert_invariants()
        return nxt

    if ledger is None:
        raise AccountingRefusal("NOT_INITIALIZED")

    if signer != ledger.authority:
        raise AccountingRefusal("UNAUTHORIZED_SIGNER")

    epoch = int(step["epoch"])
    if epoch < ledger.next_epoch:
        raise AccountingRefusal("STALE_OR_REPLAYED_EPOCH")
    if epoch >= U64_MAX:
        raise AccountingRefusal("U64_OVERFLOW")

    nxt = copy.deepcopy(ledger)

    if op == "begin_warmup":
        if nxt.status != 0:
            raise AccountingRefusal("INVALID_STATUS")
        if nxt.inactive_units <= 0 or nxt.warmup_units != 0:
            raise AccountingRefusal("INVALID_BUCKET_STATE")
        nxt.warmup_units = nxt.inactive_units
        nxt.inactive_units = 0
        nxt.status = 1
        nxt.next_epoch = checked_add(epoch, 1)

    elif op == "complete_activation":
        if nxt.status != 1:
            raise AccountingRefusal("INVALID_STATUS")
        if nxt.warmup_units <= 0 or nxt.active_units != 0:
            raise AccountingRefusal("INVALID_BUCKET_STATE")
        nxt.active_units = nxt.warmup_units
        nxt.warmup_units = 0
        nxt.status = 2
        nxt.next_epoch = checked_add(epoch, 1)

    elif op == "accrue_reward":
        if nxt.status != 2:
            raise AccountingRefusal("INVALID_STATUS")
        budget = int(step["reward_budget"])
        pool = int(step["pool_total_units"])
        if nxt.active_units <= 0:
            raise AccountingRefusal("ZERO_ACTIVE_STAKE")
        if budget <= 0:
            raise AccountingRefusal("ZERO_REWARD_BUDGET")
        if pool < nxt.active_units:
            raise AccountingRefusal("POOL_BELOW_ACTIVE")
        credit = checked_muldiv_floor(budget, nxt.active_units, pool)
        dust = budget - credit
        nxt.active_units = checked_add(nxt.active_units, credit)
        nxt.total_rewards_credited = checked_add(nxt.total_rewards_credited, credit)
        nxt.total_dust_retained = checked_add(nxt.total_dust_retained, dust)
        nxt.total_reward_budget_seen = checked_add(nxt.total_reward_budget_seen, budget)
        nxt.next_epoch = checked_add(epoch, 1)

    elif op == "record_slash":
        if nxt.status != 2:
            raise AccountingRefusal("INVALID_STATUS")
        bps = int(step["slash_bps"])
        if nxt.active_units <= 0:
            raise AccountingRefusal("ZERO_ACTIVE_STAKE")
        if bps <= 0 or bps > 10000:
            raise AccountingRefusal("INVALID_SLASH_BPS")
        penalty = checked_muldiv_floor(nxt.active_units, bps, 10000)
        if penalty <= 0:
            raise AccountingRefusal("ZERO_SLASH_PENALTY")
        nxt.active_units -= penalty
        nxt.slashed_units = checked_add(nxt.slashed_units, penalty)
        nxt.next_epoch = checked_add(epoch, 1)

    elif op == "begin_cooldown":
        if nxt.status != 2:
            raise AccountingRefusal("INVALID_STATUS")
        cd = int(step["cooldown_epochs"])
        if cd <= 0 or cd > 10:
            raise AccountingRefusal("INVALID_COOLDOWN_EPOCHS")
        if nxt.cooling_units != 0:
            raise AccountingRefusal("INVALID_BUCKET_STATE")
        nxt.cooling_units = nxt.active_units
        nxt.active_units = 0
        nxt.cooldown_end_epoch = checked_add(epoch, cd)
        nxt.status = 3
        nxt.next_epoch = checked_add(epoch, 1)

    elif op == "finalize_withdraw":
        if nxt.status != 3:
            raise AccountingRefusal("INVALID_STATUS")
        if epoch < nxt.cooldown_end_epoch:
            raise AccountingRefusal("COOLDOWN_NOT_ELAPSED")
        if nxt.withdrawn_units != 0:
            raise AccountingRefusal("INVALID_BUCKET_STATE")
        nxt.withdrawn_units = nxt.cooling_units
        nxt.cooling_units = 0
        nxt.status = 4
        nxt.next_epoch = checked_add(epoch, 1)

    else:
        raise AccountingRefusal("UNSUPPORTED_OPERATION", op)

    nxt.assert_invariants()
    return nxt


def sha256_file(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def verify_fixtures(data: dict[str, Any]) -> tuple[int, int]:
    supported = data["supported_sequences"]
    refusals = data["unsupported_refusals"]

    for case in supported:
        ledger: StakeLedger | None = None
        for step in case["steps"]:
            ledger = apply_step(ledger, step)
        assert ledger is not None, f"{case['id']}: empty sequence"
        for k, expected_v in case["expected"].items():
            actual_v = getattr(ledger, k)
            if actual_v != expected_v:
                raise AssertionError(f"{case['id']}.{k}: expected {expected_v}, got {actual_v}")

    for case in refusals:
        ledger = None
        for step in case["setup"]:
            ledger = apply_step(ledger, step)
        snapshot = copy.deepcopy(ledger)
        try:
            apply_step(ledger, case["rejected_step"])
        except AccountingRefusal as exc:
            if exc.code != case["expected_error"]:
                raise AssertionError(
                    f"{case['id']}: expected refusal {case['expected_error']}, got {exc.code}"
                ) from None
            assert ledger == snapshot, f"{case['id']}: state mutated on refusal"
        else:
            raise AssertionError(f"{case['id']}: expected refusal {case['expected_error']} but step succeeded")

    return len(supported), len(refusals)


def verify_proof_receipt() -> dict[str, Any]:
    src = ROOT / "stake_accounting.crust"
    proof_path = ROOT / "build" / "stake_accounting.proof.json"
    idl_path = ROOT / "build" / "stake_accounting.idl.json"
    for p in (src, proof_path, idl_path):
        if not p.exists():
            raise AssertionError(f"Missing required artifact: {p.relative_to(ROOT)}")

    proof = json.loads(proof_path.read_text(encoding="utf-8"))
    idl = json.loads(idl_path.read_text(encoding="utf-8"))

    if proof.get("schema") != "crust/program-proof/v1":
        raise AssertionError(f"Unexpected receipt schema: {proof.get('schema')}")
    if proof.get("program") != "stake_accounting":
        raise AssertionError(f"Unexpected program name in proof receipt: {proof.get('program')}")
    if proof.get("source_sha256") != sha256_file(src):
        raise AssertionError("Proof receipt source_sha256 does not match stake_accounting.crust")
    if proof.get("status") != "proved":
        raise AssertionError(f"Proof receipt status is not 'proved': {proof.get('status')}")
    if proof.get("bytes", {}).get("status") != "proved":
        raise AssertionError("Proof receipt bytes correspondence is not 'proved'")
    rules = proof.get("rules", [])
    if len(rules) != 85 or any(r.get("status") != "proved" for r in rules):
        raise AssertionError(f"Expected 85/85 proved rules, got {len(rules)}")
    if not idl.get("instructions") or len(idl["instructions"]) != 7:
        raise AssertionError(f"Expected 7 instructions in IDL, got {len(idl.get('instructions', []))}")

    return proof


def verify_sha256sums() -> int:
    sums_path = ROOT / "SHA256SUMS"
    if not sums_path.exists():
        raise AssertionError("Missing SHA256SUMS")
    checked = 0
    for raw_line in sums_path.read_text(encoding="utf-8").splitlines():
        line = raw_line.strip()
        if not line:
            continue
        expected_hash, rel = line.split(None, 1)
        rel = rel.lstrip("*")
        target = ROOT / rel
        if not target.exists():
            raise AssertionError(f"SHA256SUMS references missing file: {rel}")
        actual_hash = sha256_file(target)
        if actual_hash != expected_hash:
            raise AssertionError(f"SHA-256 mismatch on {rel}: expected {expected_hash}, got {actual_hash}")
        checked += 1
    if checked < 5:
        raise AssertionError(f"Expected at least 5 hashed artifacts in SHA256SUMS, got {checked}")
    return checked


def run_negative_tamper_test(data: dict[str, Any]) -> None:
    tampered = copy.deepcopy(data)
    tampered["supported_sequences"][0]["expected"]["total_dust_retained"] += 1
    try:
        verify_fixtures(tampered)
    except AssertionError:
        return
    raise AssertionError("Negative tamper self-test failed: mutated expectation was not rejected")


def main() -> int:
    parser = argparse.ArgumentParser(description="DEFAI-02 independent verifier")
    parser.add_argument("--check", action="store_true", help="Run all offline conformance & integrity checks")
    parser.add_argument(
        "--reprove",
        action="store_true",
        help="Also invoke `crust program stake_accounting.crust --receipt build/stake_accounting.proof.json`",
    )
    args = parser.parse_args()
    if not args.check and not args.reprove:
        parser.print_help()
        return 2

    fixtures_path = ROOT / "fixtures" / "cases.json"
    data = json.loads(fixtures_path.read_text(encoding="utf-8"))

    n_sup, n_ref = verify_fixtures(data)
    run_negative_tamper_test(data)
    proof = verify_proof_receipt()
    n_sums = verify_sha256sums()

    if args.reprove:
        repo_root = ROOT.parents[2]
        cmd = [
            sys.executable,
            str(repo_root / "crust"),
            "program",
            str(ROOT / "stake_accounting.crust"),
            "--receipt",
            str(ROOT / "build" / "stake_accounting.proof.json"),
        ]
        res = subprocess.run(cmd, cwd=str(repo_root), capture_output=True, text=True)
        if res.returncode != 0:
            print(res.stdout)
            print(res.stderr, file=sys.stderr)
            raise AssertionError(f"Crust receipt reproof failed (exit {res.returncode})")

    print(
        f"PASS DEFAI-02 --check: supported={n_sup}, refusals={n_ref}, "
        f"tamper_guard=ok, proof_rules={len(proof['rules'])}/{len(proof['rules'])}, "
        f"elf_sha256={proof.get('elf_sha256', '')[:16]}..., sha256sums={n_sums}"
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
