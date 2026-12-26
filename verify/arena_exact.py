"""Concrete exact-interpreter replay of the sbpf-arena-amm ELF.

``verify.exact.Machine`` executes the compiled bytes. This module feeds it the
frozen Arena corpus and compares post-state, logs and abort behaviour with
``benchmarks/amm-arena/oracle.py``.

This is an independent interpreter check of the emitted ELF, not a symbolic
proof for every serialized input. A whole-program symbolic proof of
``sbpf-arena-amm`` is not claimed here.
"""
from __future__ import annotations

import struct
import sys
from pathlib import Path

from verify.exact import Machine, Unproved

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "benchmarks" / "amm-arena"))
import oracle  # noqa: E402

PROGRAM_ID = bytes([0xA0]) * 32
IX = 10360  # align8(96 + 24 + 10240)


class Bytes:
    def __init__(self, raw):
        self.raw = raw

    def word(self, off):
        return struct.unpack_from("<Q", self.raw, off)[0]

    def byte(self, off):
        return self.raw[off]


def serialize(state, tag, a, b, program_id=PROGRAM_ID):
    """One writable 24-byte pool and a 24-byte instruction, Arena layout."""
    buf = bytearray(IX + 8 + 24 + 32)
    struct.pack_into("<Q", buf, 0, 1)
    buf[10] = 1
    buf[16:48] = bytes([7]) * 32
    buf[48:80] = program_id
    struct.pack_into("<Q", buf, 80, 1_000_000)
    struct.pack_into("<Q", buf, 88, 24)
    buf[96:120] = struct.pack("<3Q", *state)
    struct.pack_into("<Q", buf, IX + 8, 24)
    struct.pack_into("<3Q", buf, IX + 16, tag, a, b)
    buf[IX + 40:IX + 72] = program_id
    return bytes(buf)


def _numbers(logs):
    for item in logs:
        if isinstance(item, tuple) and item and item[0] == "log64":
            return item[1]
    return None


def replay_corpus(elf, limit=8192):
    """Run the 105-call corpus on the exact interpreter. Returns a report dict."""
    state = (0, 0, 0)
    failures = []
    for call in oracle.corpus():
        machine = Machine(elf, Bytes(serialize(state, call["tag"], call["a"], call["b"])))
        try:
            kind, _pc = machine.run(limit=limit)
        except Unproved as error:
            failures.append(f"{call['name']}: interpreter left the model ({error})")
            continue
        nums = _numbers(machine.logs)
        if call["code"] == 0:
            post = (machine.final(96), machine.final(104), machine.final(112))
            if kind != "exit" or machine.reg[0] != 0 or post != tuple(call["state"]) or nums != call["numbers"]:
                failures.append(f"{call['name']}: interpreter disagreed with the oracle")
            state = call["state"]
        else:
            # Failed transactions roll back account writes; the committed pool
            # is the pre-call state. Slippage still has to emit its numbers line.
            if (kind != "exit" or machine.reg[0] != call["code"]
                    or nums != call["numbers"] or tuple(call["state"]) != tuple(state)):
                failures.append(
                    f"{call['name']}: expected code {call['code']} numbers {call['numbers']} "
                    f"rolled-back state {state}, got {kind} {machine.reg[0]} {nums}")
    abort = Machine(elf, Bytes(serialize((1, 10**12, 5 * 10**12), 1, (1 << 64) - 1, 0)))
    try:
        kind, _pc = abort.run(limit=limit)
        abort_ok = kind == "fault" and not any(
            item == b"mul_div: result does not fit 64 bits" for item in abort.logs)
    except Unproved as error:
        abort_ok = False
        failures.append(f"u64max abort: interpreter left the model ({error})")
    if not abort_ok and not any(f.startswith("u64max") for f in failures):
        failures.append("u64max amount did not abort without the mul_div log")
    return {
        "corpus": 105,
        "passed": 105 - sum(1 for f in failures if not f.startswith("u64max")),
        "abort_without_muldiv_log": abort_ok,
        "failures": failures,
        "claim": "concrete exact-interpreter agreement, not a symbolic proof",
    }
