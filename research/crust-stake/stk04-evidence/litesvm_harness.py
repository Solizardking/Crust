#!/usr/bin/env python3
"""Execute stake_model.elf fixtures via verify/sbpf.py and compare with Python reference.

Same 15 fixtures, same workload, both sides. Uses the Crust ABI serializer
(verify/abi.py) and sBPF engine (verify/sbpf.py) as the pinned local VM.

Usage:
    cd research/crust-stake/stk04-evidence
    python3 litesvm_harness.py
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

from stake_model import open_record, delegate_units, release_units, StakeRecord
from verify.abi import AbiLayout, AccountAbi, InstructionAbi, ACCOUNT_HEADER, _align8, serialize_input, elf_text
from verify.sbpf import execute_layout

# ---------------------------------------------------------------------------
# Constants
# ---------------------------------------------------------------------------

ELF_PATH = HERE / "stake_model.elf"
PROGRAM_ID = bytes([42]) * 32  # matches verify/abi.py PROGRAM_ID

# StakeRecord: tag(8) + owner key(32) + total u64(8) + delegated u64(8) = 56 bytes
RECORD_DATA_LEN = 56
RECORD_WORD_COUNT = _align8(RECORD_DATA_LEN) // 8  # 7

# Discriminators from stake_model.idl.json (sha256("global:<name>")[:8] little-endian)
DISC_OPEN = bytes([228, 220, 155, 71, 199, 189, 60, 45])
DISC_DELEGATE = bytes([238, 16, 54, 17, 129, 124, 124, 44])
DISC_RELEASE = bytes([113, 198, 0, 232, 231, 65, 3, 169])

# Account type tag for StakeRecord: sha256("account:StakeRecord")[:8] little-endian
RECORD_TAG = int.from_bytes(
    hashlib.sha256(b"account:StakeRecord").digest()[:8], "little"
)

# Owner account key: verify/abi.py uses bytes([ACCOUNT_KEY0 + index]) * 32
# Account 0 = record (key bytes([43])*32), account 1 = owner (key bytes([44])*32)
ACCOUNT_KEY0 = 43
OWNER_KEY_BYTES = bytes([ACCOUNT_KEY0 + 1]) * 32  # account 1 key
OWNER_INT = int.from_bytes(OWNER_KEY_BYTES, "little")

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

LAYOUT_OPEN = make_layout("open", DISC_OPEN, signer_record=True)
LAYOUT_DELEGATE = make_layout("delegate_units", DISC_DELEGATE, signer_record=False)
LAYOUT_RELEASE = make_layout("release_units", DISC_RELEASE, signer_record=False)

# Map action -> layout
LAYOUTS = {"open": LAYOUT_OPEN, "delegate": LAYOUT_DELEGATE, "release": LAYOUT_RELEASE}
DISCS = {"open": DISC_OPEN, "delegate": DISC_DELEGATE, "release": DISC_RELEASE}

# ---------------------------------------------------------------------------
# Fixtures (same 15 as measure_stk04.py)
# ---------------------------------------------------------------------------

def generate_fixtures():
    fixtures = []
    owner = OWNER_INT  # use the same owner representation as the ELF
    for total in [0, 1, 100, 1000, (1 << 64) - 1]:
        fixtures.append(dict(name=f"open_total_{total}", action="open",
                             owner=owner, total=total, delegated=0, units=0,
                             expected_error=None))
    for delegated in [0, 1, 50, 99, 100]:
        if delegated < 100:
            fixtures.append(dict(name=f"delegate_from_{delegated}", action="delegate",
                                 owner=owner, total=100, delegated=delegated, units=1,
                                 expected_error=None))
        else:
            fixtures.append(dict(name=f"delegate_from_{delegated}_exceeds", action="delegate",
                                 owner=owner, total=100, delegated=delegated, units=1,
                                 expected_error=6002))
        if delegated > 0:
            fixtures.append(dict(name=f"release_from_{delegated}", action="release",
                                 owner=owner, total=100, delegated=delegated, units=1,
                                 expected_error=None))
        else:
            fixtures.append(dict(name=f"release_from_{delegated}_exceeds", action="release",
                                 owner=owner, total=100, delegated=delegated, units=1,
                                 expected_error=6005))
    return fixtures

# ---------------------------------------------------------------------------
# Python reference execution
# ---------------------------------------------------------------------------

def execute_python(fixture):
    if fixture["action"] == "open":
        record, error = open_record(fixture["owner"], fixture["total"])
        if error is not None:
            return {"accepted": False, "error": error}
        return {"accepted": True,
                "owner": record.owner, "total": record.total, "delegated": record.delegated}
    elif fixture["action"] == "delegate":
        record = StakeRecord(fixture["owner"], fixture["total"], fixture["delegated"])
        result, error = delegate_units(record, fixture["owner"], fixture["units"])
        if error is not None:
            return {"accepted": False, "error": error}
        return {"accepted": True,
                "owner": result.owner, "total": result.total, "delegated": result.delegated}
    elif fixture["action"] == "release":
        record = StakeRecord(fixture["owner"], fixture["total"], fixture["delegated"])
        result, error = release_units(record, fixture["owner"], fixture["units"])
        if error is not None:
            return {"accepted": False, "error": error}
        return {"accepted": True,
                "owner": result.owner, "total": result.total, "delegated": result.delegated}
    return {"accepted": False, "error": "unknown"}

# ---------------------------------------------------------------------------
# Crust ELF execution via verify/sbpf.py
# ---------------------------------------------------------------------------

def build_record_words(owner_key, total, delegated):
    """Build the 7-word StakeRecord data."""
    # word 0: tag (8 bytes)
    # words 1-4: owner key (32 bytes)
    # word 5: total (8 bytes)
    # word 6: delegated (8 bytes)
    if isinstance(owner_key, int):
        key_bytes = owner_key.to_bytes(32, "little")
    else:
        key_bytes = owner_key
    words = [RECORD_TAG]
    for i in range(4):
        words.append(int.from_bytes(key_bytes[i * 8:(i + 1) * 8], "little"))
    words.append(total & 0xFFFFFFFFFFFFFFFF)
    words.append(delegated & 0xFFFFFFFFFFFFFFFF)
    return words

def execute_elf(image, fixture):
    """Execute one fixture against the Crust ELF."""
    layout = LAYOUTS[fixture["action"]]
    disc = DISCS[fixture["action"]]

    # Build initial record state
    if fixture["action"] == "open":
        # New record: all zeros
        record_words = [0] * RECORD_WORD_COUNT
    else:
        # Existing record with owner, total, delegated
        record_words = build_record_words(fixture["owner"], fixture["total"], fixture["delegated"])

    # Build instruction data: discriminator (8 bytes) + arg (8 bytes)
    arg = fixture["total"] if fixture["action"] == "open" else fixture["units"]
    ix_bytes = disc + struct.pack("<Q", arg & 0xFFFFFFFFFFFFFFFF)

    # Owner account: data_len=0, so no words
    owner_words = []

    accounts = [record_words, owner_words]

    try:
        accepted, post_accounts = execute_layout(
            image, layout, instruction=ix_bytes, accounts=accounts
        )
    except Exception as e:
        return {"accepted": False, "error": f"execute_layout failed: {e}"}

    if not accepted:
        return {"accepted": False}

    # Read post-state from record account
    post = post_accounts[0] if post_accounts else []
    if len(post) >= RECORD_WORD_COUNT:
        owner_key = b"".join(struct.pack("<Q", w) for w in post[1:5])
        total = post[5]
        delegated = post[6]
        return {
            "accepted": True,
            "owner": int.from_bytes(owner_key, "little"),
            "total": total,
            "delegated": delegated,
        }
    return {"accepted": True}

# ---------------------------------------------------------------------------
# Main
# ---------------------------------------------------------------------------

def main():
    # Load ELF
    image = ELF_PATH.read_bytes()
    elf_hash = hashlib.sha256(image).hexdigest()

    print("=" * 70)
    print("STK-04: Crust ELF Execution Harness (verify/sbpf.py)")
    print("=" * 70)
    print(f"\nELF: {ELF_PATH}")
    print(f"Size: {len(image)} bytes")
    print(f"SHA-256: {elf_hash}")

    fixtures = generate_fixtures()
    print(f"\nGenerated {len(fixtures)} fixtures")

    results = []
    passed = 0
    failed = 0
    py_times = []
    elf_times = []

    print("\n" + "-" * 70)
    print("Executing fixtures (Python vs Crust ELF):")
    print("-" * 70)

    for fx in fixtures:
        # Python
        t0 = time.perf_counter()
        py = execute_python(fx)
        py_times.append(time.perf_counter() - t0)

        # ELF
        t0 = time.perf_counter()
        elf = execute_elf(image, fx)
        elf_times.append(time.perf_counter() - t0)

        # Compare
        py_ok = py["accepted"]
        elf_ok = elf.get("accepted", False)

        if py_ok and elf_ok:
            # Both accepted: compare state
            state_match = (
                py.get("total") == elf.get("total")
                and py.get("delegated") == elf.get("delegated")
                and py.get("owner") == elf.get("owner")
            )
            match = state_match
            detail = "state_match" if state_match else f"STATE MISMATCH py={py} elf={elf}"
        elif not py_ok and not elf_ok:
            # Both rejected
            match = True
            detail = "both_reject"
        else:
            match = False
            detail = f"MISMATCH py_accept={py_ok} elf_accept={elf_ok}"

        if match:
            passed += 1
            icon = "✅"
        else:
            failed += 1
            icon = "❌"

        print(f"  {icon} {fx['name']}: py={'ok' if py_ok else 'reject'}, "
              f"elf={'ok' if elf_ok else 'reject'}  [{detail}]")

        results.append({
            "name": fx["name"],
            "action": fx["action"],
            "expected_error": fx["expected_error"],
            "python": py,
            "elf": elf,
            "match": match,
            "detail": detail,
        })

    # Summary
    print("\n" + "=" * 70)
    print("SUMMARY")
    print("=" * 70)
    print(f"Fixtures: {len(fixtures)}")
    print(f"Matched: {passed}/{len(fixtures)} ({100 * passed / len(fixtures):.1f}%)")
    print(f"Mismatched: {failed}/{len(fixtures)}")

    if py_times:
        print(f"\nPython timing (per fixture): median={statistics.median(py_times) * 1000:.3f} ms")
    if elf_times:
        print(f"ELF timing (per fixture):    median={statistics.median(elf_times) * 1000:.3f} ms")
    if py_times and elf_times:
        ratio = statistics.median(elf_times) / statistics.median(py_times)
        print(f"Ratio (ELF / Python): {ratio:.2f}x")

    # Save results
    output = {
        "schema": "crust/stk04-elf-harness/v1",
        "elf_path": str(ELF_PATH),
        "elf_size": len(image),
        "elf_sha256": elf_hash,
        "vm": "verify/sbpf.py Engine (pinned local sBPF interpreter)",
        "abi": "verify/abi.py serialize_input (ACCOUNT_HEADER=88)",
        "fixtures_total": len(fixtures),
        "fixtures_matched": passed,
        "fixtures_mismatched": failed,
        "match_rate": f"{100 * passed / len(fixtures):.1f}%",
        "timing_python_median_ms": statistics.median(py_times) * 1000 if py_times else None,
        "timing_elf_median_ms": statistics.median(elf_times) * 1000 if elf_times else None,
        "results": results,
    }
    out_path = HERE / "litesvm_results.json"
    out_path.write_text(json.dumps(output, indent=2))
    print(f"\nResults saved to: {out_path}")

    return 0 if failed == 0 else 1

if __name__ == "__main__":
    sys.exit(main())
