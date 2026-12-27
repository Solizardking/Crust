#!/usr/bin/env python3
"""Execute stake_model.elf fixtures and compare with the Python reference.

Runs the same 19 shared fixtures (stake_model.generate_fixtures) on both
sides and compares accept/reject, error code, and post-state.  On a
rejection the post-state is compared too: a ``require`` failure must leave
the account data byte-for-byte unchanged (the reference mutates only after
all requires pass), so both sides' post-state is the unchanged input record.

The ELF runs on the pinned in-repo sBPF engine (verify/sbpf.py) with the
pinned ABI serializer (verify/abi.py, ACCOUNT_HEADER=88).  This is a local,
offline VM: no network, no LiteSVM, no deployment.

Usage (needs the repo .venv for z3-solver):
    cd research/crust-stake/stk04-evidence
    ../../../.venv/bin/python3 elf_harness.py
"""
import hashlib
import json
import struct
import sys
import time
import statistics
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]  # repo root
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(HERE))

from stake_model import (
    open_record, delegate_units, release_units, StakeRecord,
    generate_fixtures, OWNER_INT,
)
from verify.abi import AbiLayout, AccountAbi, InstructionAbi, INPUT, serialize_input, elf_text
from verify.sbpf import Engine, State, _concrete

# ---------------------------------------------------------------------------
# Pinned artifacts (verified at startup — Issue I)
# ---------------------------------------------------------------------------

ELF_PATH = HERE / "stake_model.elf"
EXPECTED_ELF_SHA256 = "a345411dfc02d1cc5db6bcab27114fe87e3085a061e05314cd90a3c7a5ffe952"
EXPECTED_SOURCE_SHA256 = "69c52bc3137a20bc1f7f1ae5ac92217f13857307c5e27ec6919c1ef4c7e322e4"
EXPECTED_PY_SHA256 = "6f7456305c0f0c52ec79129e4f88425de8f5e6c60223ef231b5a6006bbf5e9f3"

PROGRAM_ID = bytes([42]) * 32  # matches verify/abi.py PROGRAM_ID

# StakeRecord: tag(8) + owner key(32) + total u64(8) + delegated u64(8) = 56 bytes
RECORD_DATA_LEN = 56
RECORD_WORD_COUNT = (RECORD_DATA_LEN + 7) // 8  # 7

# Discriminators from stake_model.idl.json (sha256("global:<name>")[:8])
DISC_OPEN = bytes([228, 220, 155, 71, 199, 189, 60, 45])
DISC_DELEGATE = bytes([238, 16, 54, 17, 129, 124, 124, 44])
DISC_RELEASE = bytes([113, 198, 0, 232, 231, 65, 3, 169])

# Account type tag for StakeRecord: sha256("account:StakeRecord")[:8]
RECORD_TAG = int.from_bytes(hashlib.sha256(b"account:StakeRecord").digest()[:8], "little")

# Timing methodology (Issue F): warmup + repeated iterations, not single-shot
WARMUP = 3
ITERATIONS = 5

# ---------------------------------------------------------------------------
# ABI layouts per instruction
# ---------------------------------------------------------------------------

def make_layout(name, disc, signer_record, writable_record=True):
    """Build AbiLayout for one stake_model instruction."""
    return AbiLayout(
        name=name,
        accounts=(
            AccountAbi(
                data_len=RECORD_DATA_LEN,
                signer=signer_record,
                writable=writable_record,
                executable=False,
                lamports=10_000_000,
                owner_is_program=True,
                symbolic=False,
            ),
            AccountAbi(
                data_len=0,
                signer=True,
                writable=False,
                executable=False,
                lamports=10_000_000,
                owner_is_program=False,  # owned by System Program
                symbolic=False,
            ),
        ),
        instruction=InstructionAbi(
            length=16,  # 8-byte disc + 8-byte u64 arg
            opcode_offset=None,
            symbolic=False,
            discriminator_hex=disc.hex(),
        ),
        accept_r0=0,
        reject_r0=1,
        program_id=PROGRAM_ID,
    )

LAYOUTS = {
    "open": make_layout("open", DISC_OPEN, signer_record=True),
    "delegate": make_layout("delegate_units", DISC_DELEGATE, signer_record=False),
    "release": make_layout("release_units", DISC_RELEASE, signer_record=False),
}
DISCS = {"open": DISC_OPEN, "delegate": DISC_DELEGATE, "release": DISC_RELEASE}

# ---------------------------------------------------------------------------
# Python reference execution
# ---------------------------------------------------------------------------

def execute_python(fixture):
    """Run one fixture on the Python reference. Returns dict with accepted/error/state.

    On rejection the returned state is the *unchanged input record*: the
    reference returns (None, error) before any mutation, so the post-state
    of a rejected call is the input it was given.
    """
    action, owner = fixture["action"], fixture["owner"]
    if action == "open":
        record, error = open_record(owner, fixture["total"])
        if error is not None:
            # Unreachable in this model (open has no requires); the fresh
            # input record is all zeros, so report that as the post-state.
            return {"accepted": False, "error": error,
                    "owner": 0, "total": 0, "delegated": 0}
        return {"accepted": True, "error": 0,
                "owner": record.owner, "total": record.total, "delegated": record.delegated}

    record = StakeRecord(fixture["record_owner"], fixture["total"], fixture["delegated"])
    fn = delegate_units if action == "delegate" else release_units
    result, error = fn(record, owner, fixture["units"])
    if error is not None:
        return {"accepted": False, "error": error,
                "owner": record.owner, "total": record.total, "delegated": record.delegated}
    return {"accepted": True, "error": 0,
            "owner": result.owner, "total": result.total, "delegated": result.delegated}

# ---------------------------------------------------------------------------
# Crust ELF execution (pinned verify/sbpf.py engine)
# ---------------------------------------------------------------------------

def build_record_words(record_owner, total, delegated):
    """Build the 7-word StakeRecord data."""
    key_bytes = record_owner.to_bytes(32, "little") if isinstance(record_owner, int) else record_owner
    words = [RECORD_TAG]
    for i in range(4):
        words.append(int.from_bytes(key_bytes[i * 8:(i + 1) * 8], "little"))
    words.append(total & 0xFFFFFFFFFFFFFFFF)
    words.append(delegated & 0xFFFFFFFFFFFFFFFF)
    return words


def run_elf(image, layout, ix_bytes, record_words):
    """Run the ELF once and return (r0, post_record_words).

    Mirrors verify/sbpf.py execute_layout but also returns r0 so require
    failure codes (6000-6005) can be compared with the Python reference.
    Uses only pinned in-repo components: verify.abi + verify.sbpf.Engine.
    """
    text, _, entry_pc = elf_text(image)
    mem = serialize_input(layout, [record_words, []], ix_bytes)
    out = {}

    def on_exit(kind, s):
        out["kind"] = kind
        out["r0"] = s.reg[0]
        offs = layout.offsets()["account_data"]
        out["accounts"] = tuple(
            tuple(_concrete(s.mem[INPUT + off + 8 * i]) for i in range(acct.word_count))
            for acct, off in zip(layout.accounts, offs)
        )

    Engine(text).run(State(mem, pc=entry_pc), on_exit)

    r0 = _concrete(out.get("r0", -1))
    post = out.get("accounts", ())
    post_record = list(post[0]) if post else []
    return r0, post_record, out.get("kind")


def execute_elf(image, fixture):
    """Run one fixture on the ELF. Returns dict with accepted/error/state."""
    action = fixture["action"]
    layout, disc = LAYOUTS[action], DISCS[action]

    if action == "open":
        record_words = [0] * RECORD_WORD_COUNT  # fresh record: all zeros
    else:
        record_words = build_record_words(
            fixture["record_owner"], fixture["total"], fixture["delegated"])

    arg = fixture["total"] if action == "open" else fixture["units"]
    ix_bytes = disc + struct.pack("<Q", arg & 0xFFFFFFFFFFFFFFFF)

    try:
        r0, post, kind = run_elf(image, layout, ix_bytes, record_words)
    except Exception as e:  # Issue L: an execution error is NOT a rejection
        return {"accepted": False, "error": None, "exception": str(e)}

    accepted = (kind == "exit" and r0 == layout.accept_r0)
    if not accepted:
        # Rejection: still decode the post-state so compare() can verify the
        # require failed *before* any mutation (state must equal the input).
        state = {}
        if len(post) >= RECORD_WORD_COUNT:
            owner_key = b"".join(struct.pack("<Q", w) for w in post[1:5])
            state = {"owner": int.from_bytes(owner_key, "little"),
                     "total": post[5], "delegated": post[6]}
        return {"accepted": False, "error": r0, **state}

    if len(post) >= RECORD_WORD_COUNT:
        owner_key = b"".join(struct.pack("<Q", w) for w in post[1:5])
        return {
            "accepted": True, "error": 0,
            "owner": int.from_bytes(owner_key, "little"),
            "total": post[5],
            "delegated": post[6],
        }
    return {"accepted": True, "error": 0}

# ---------------------------------------------------------------------------
# Comparison
# ---------------------------------------------------------------------------

def compare(py, elf, expected_error):
    """Compare Python vs ELF: accept/reject, error code, and post-state.

    Rejections are compared on *both* the error code and the post-state:
    a ``require`` failure fires before any write, so both sides must leave
    the record exactly as the fixture's input record.
    """
    if "exception" in elf:
        return False, f"ELF execution error: {elf['exception']}"

    # Normalize: success is r0=0 on both sides; expected None means success.
    expected = 0 if expected_error is None else expected_error

    # Issue D: error code must match the fixture's expected require code
    if py.get("error") != expected:
        return False, f"PY ERROR MISMATCH got={py.get('error')} expected={expected}"
    if elf.get("error") != expected:
        return False, f"ELF ERROR MISMATCH got={elf.get('error')} expected={expected}"

    if py["accepted"] != elf["accepted"]:
        return False, f"accept mismatch py={py['accepted']} elf={elf['accepted']}"

    # Post-state compared on BOTH paths (accept and reject).
    state_match = (
        py.get("total") == elf.get("total")
        and py.get("delegated") == elf.get("delegated")
        and py.get("owner") == elf.get("owner")
    )
    if not state_match:
        return False, f"STATE MISMATCH py={py} elf={elf}"
    if not py["accepted"]:
        return True, f"both_reject({expected})+state_unchanged"
    return True, "state_match"

# ---------------------------------------------------------------------------
# Main
# ---------------------------------------------------------------------------

def verify_pinned_hashes():
    """Fail fast if any artifact is missing or differs from its pinned SHA-256.

    Same exit contract as measure_stk04.py: a missing artifact or a drifted
    hash is a FAILED check that stops the run (main() then exits nonzero).
    """
    checks = [
        (ELF_PATH, EXPECTED_ELF_SHA256, "stake_model.elf"),
        (HERE.parent / "stake_model.crust", EXPECTED_SOURCE_SHA256, "stake_model.crust"),
        (HERE / "stake_model.py", EXPECTED_PY_SHA256, "stake_model.py"),
    ]
    ok = True
    for path, expected, label in checks:
        if not path.is_file():
            print(f"FATAL: required artifact missing: {label} (expected at {path})")
            ok = False
            continue
        actual = hashlib.sha256(path.read_bytes()).hexdigest()
        if actual != expected:
            print(f"FATAL: {label} hash mismatch\n  expected {expected}\n  actual   {actual}")
            ok = False
            continue
        print(f"  pinned hash OK: {label} {actual[:16]}...")
    return ok


def main():
    print("=" * 70)
    print("STK-04: Crust ELF Execution Harness (verify/sbpf.py)")
    print("=" * 70)

    print("\nPinned artifact verification:")
    if not verify_pinned_hashes():
        return 2

    image = ELF_PATH.read_bytes()
    elf_hash = hashlib.sha256(image).hexdigest()
    print(f"\nELF: stake_model.elf  size={len(image)} bytes  sha256={elf_hash}")

    fixtures = generate_fixtures()
    print(f"Shared fixtures from stake_model.py: {len(fixtures)}")

    results = []
    passed = failed = 0

    print("\n" + "-" * 70)
    print("Correctness: Python reference vs compiled ELF")
    print("-" * 70)

    for fx in fixtures:
        py = execute_python(fx)
        elf = execute_elf(image, fx)
        match, detail = compare(py, elf, fx["expected_error"])

        passed += match
        failed += not match
        icon = "OK " if match else "FAIL"
        print(f"  [{icon}] {fx['name']}: py={'ok' if py['accepted'] else 'reject'}"
              f"(err={py.get('error')}), elf={'ok' if elf['accepted'] else 'reject'}"
              f"(err={elf.get('error')})  [{detail}]")

        results.append({
            "name": fx["name"], "action": fx["action"],
            "expected_error": fx["expected_error"],
            "python": py, "elf": elf, "match": match, "detail": detail,
        })

    # ------------------------------------------------------------------
    # Timing (Issue F): warmup + repeated iterations, both sides
    # ------------------------------------------------------------------
    print("\n" + "-" * 70)
    print(f"Timing: {WARMUP} warmup + {ITERATIONS} iterations per fixture")
    print("-" * 70)

    py_times, elf_times = [], []
    for fx in fixtures:
        for _ in range(WARMUP):
            execute_python(fx)
            execute_elf(image, fx)
        for _ in range(ITERATIONS):
            t0 = time.perf_counter()
            execute_python(fx)
            py_times.append(time.perf_counter() - t0)
            t0 = time.perf_counter()
            execute_elf(image, fx)
            elf_times.append(time.perf_counter() - t0)

    def stats(times):
        return {
            "samples": len(times),
            "median_ms": statistics.median(times) * 1000,
            "mean_ms": statistics.mean(times) * 1000,
            "stdev_ms": (statistics.stdev(times) * 1000) if len(times) > 1 else 0.0,
        }

    py_stats, elf_stats = stats(py_times), stats(elf_times)
    ratio = elf_stats["median_ms"] / py_stats["median_ms"] if py_stats["median_ms"] else None

    print(f"  Python: median={py_stats['median_ms']:.3f} ms  mean={py_stats['mean_ms']:.3f} ms"
          f"  stdev={py_stats['stdev_ms']:.3f} ms  n={py_stats['samples']}")
    print(f"  ELF:    median={elf_stats['median_ms']:.3f} ms  mean={elf_stats['mean_ms']:.3f} ms"
          f"  stdev={elf_stats['stdev_ms']:.3f} ms  n={elf_stats['samples']}")
    print(f"  Ratio (ELF / Python): {ratio:.1f}x")

    # ------------------------------------------------------------------
    print("\n" + "=" * 70)
    print("SUMMARY")
    print("=" * 70)
    print(f"Fixtures: {len(fixtures)}")
    print(f"Matched:  {passed}/{len(fixtures)} ({100 * passed / len(fixtures):.1f}%)")
    print(f"Failed:   {failed}/{len(fixtures)}")

    # Relative path (Issue J) — no machine-specific absolute paths
    rel_elf = str(ELF_PATH.relative_to(ROOT))

    output = {
        "schema": "crust/stk04-elf-harness/v2",
        "elf_path": rel_elf,
        "elf_size": len(image),
        "elf_sha256": elf_hash,
        "vm": "verify/sbpf.py Engine (pinned local sBPF interpreter)",
        "abi": "verify/abi.py serialize_input (ACCOUNT_HEADER=88)",
        "timing_method": f"{WARMUP} warmup + {ITERATIONS} iterations per fixture",
        "fixtures_total": len(fixtures),
        "fixtures_matched": passed,
        "fixtures_mismatched": failed,
        "match_rate": f"{100 * passed / len(fixtures):.1f}%",
        "timing_python": py_stats,   # Issue M: mean stored alongside median
        "timing_elf": elf_stats,
        "timing_ratio_median": ratio,
        "results": results,
    }
    out_path = HERE / "elf_results.json"
    payload = json.dumps(output, indent=2)
    out_path.write_text(payload)

    # Issue E: results receipt carries its own SHA-256
    results_hash = hashlib.sha256(payload.encode()).hexdigest()
    print(f"\nResults saved to: {out_path.name}")
    print(f"Results SHA-256: {results_hash}")

    return 0 if failed == 0 else 1


if __name__ == "__main__":
    sys.exit(main())
