"""Proves the whole compiled gate, from its first instruction, for every input the runtime could hand it.

The input region is a list of unconstrained 64-bit words, so nothing is assumed about how accounts are laid out: the
answer is compared with ``wanted`` for all contents. Clock's result and all of its fields are unconstrained as well.
``wanted`` is written from the field table in ``reference`` and shares no code with ``build_gate``.
"""
from concurrent.futures import ProcessPoolExecutor
import hashlib
import json
from pathlib import Path
import struct
import sys

from solders.pubkey import Pubkey
import z3

from verify.abi import elf_text
from verify.sbpf import INPUT, STACK, Engine, State, Unsupported, bv

sys.path.insert(0, str(Path(__file__).resolve().parent))
import reference as ref                                                                     # noqa: E402
from build_gate import GET_CLOCK, SET_RETURN_DATA, compile_gate                               # noqa: E402

RESERVE = 10_240                                          # the runtime leaves this much room after each account's data
CLOCK_FIELDS = 5                                          # slot, epoch start, epoch, leader epoch, unix time


def word(index):
    return z3.BitVec(f"input_{index}", 64)


def raw(at, size):
    """``size`` input bytes at ``at``, as a little-endian bit vector."""
    first, last = at // 8, (at + size - 1) // 8
    whole = word(first) if first == last else z3.Concat(*(word(i) for i in range(last, first - 1, -1)))
    low = 8 * (at - 8 * first)
    return z3.Extract(low + 8 * size - 1, low, whole)


def same(at, text):
    return raw(at, len(text)) == int.from_bytes(text, "little")


def padded(size):
    return size + -size % 8


def wanted(clock_result, now):
    """(error code, first word of the return data, second word) for any input. Written from Solana's input layout."""
    # one record: marker, signer, writable, executable, 4 spare, key 32, owner 32, lamports 8, length 8, data, reserve, rent epoch
    header = 1 + 3 + 4 + 32 + 32 + 8 + 8
    source = 8
    record = source + header + padded(ref.ALLOCATED) + RESERVE + 8
    length = record + header + padded(16) + RESERVE + 8

    def account(at, size):
        return z3.And(raw(at, 1) == 0xFF, raw(at + 2, 1) == 0, raw(at + 3, 1) == 0, raw(at + 80, 8) == size)

    body, places = source + header, ref.layout(ref.FULL)

    def field(name):
        at, size = places[name]
        return raw(body + at, size)

    end = max(at + size for at, size in places.values())
    shape = z3.And(raw(0, 8) == 2, account(source, ref.ALLOCATED), account(record, 16), raw(length, 8) == 0)
    identity = z3.And(same(source + 8, bytes(Pubkey.from_string(ref.ADDRESS))), same(source + 40, bytes(Pubkey.from_string(ref.RECEIVER))),
                      raw(record + 40, 32) == raw(length + 8, 32), same(record + header, b"CRUSTM22"))
    content = z3.And(field("discriminator") == int.from_bytes(hashlib.sha256(b"account:PriceUpdateV2").digest()[:8], "little"), field("variant") == ref.FULL,
                     field("feed_id") == int.from_bytes(bytes.fromhex(ref.FEED), "little"), field("exponent") == -8, raw(body + end, ref.ALLOCATED - end) == 0)
    price, conf, observed, last = field("price"), field("conf"), field("publish_time"), raw(record + header + 8, 8)
    usable = z3.And(shape, identity, content, clock_result == 0, price >= 0, observed >= 0, now >= 0)          # signed
    wide = lambda x: z3.ZeroExt(64, x)                                                       # 128 bits: these products cannot wrap
    code = z3.BitVecVal(0, 64)
    for number, refused in reversed(((6002, observed == 0), (6003, observed > now), (6004, now - observed > ref.MAX_AGE), (6005, price < 100),
                                     (6006, price > ref.CEILING), (6007, z3.UGT(conf, ref.CEILING)),
                                     (6008, z3.UGT(wide(conf) * 10_000, wide(price) * 50)), (6009, z3.ULE(observed, last)))):
        code = z3.If(refused, z3.BitVecVal(number, 64), code)
    return z3.If(usable, code, z3.BitVecVal(1, 64)), z3.UDiv(price, z3.BitVecVal(100, 64)), observed


class Input(Engine):
    """The repository's sBPF engine, plus loads of any width at any place in the symbolic input."""

    def load(self, s, addr, size):
        if isinstance(addr, int) and INPUT <= addr < INPUT + (1 << 20):
            got = raw(addr - INPUT, size)
            return z3.simplify(got if size == 8 else z3.ZeroExt(64 - 8 * size, got))
        return super().load(s, addr, size)


def check(image, timeout_ms=20_000):
    """{"status": "proved" | "different" | "unknown", ...}"""
    text, _, entry = elf_text(image)
    engine = Input(text, timeout_ms=timeout_ms)
    calls = {k: engine.code[k][3] & 0xFFFFFFFF for k, row in enumerate(engine.code) if row[0] == 0x85 and row[1] >> 4 == 0}
    engine.code = [(0x95, 0, 0, 0) if k in calls else row for k, row in enumerate(engine.code)]      # stop there; ``stopped`` carries on
    clock_result, *clock = z3.BitVecs("clock_result " + " ".join(f"clock_{i}" for i in range(CLOCK_FIELDS)), 64)
    code, first, second = wanted(clock_result, clock[4])
    count = {"exits": 0, "accepting_exits": 0, "clock_calls": 0, "return_data_calls": 0}
    found = []

    def stopped(kind, s, returned=None):
        if kind != "exit":
            raise Unsupported(kind)
        if s.pc in calls:
            t = s.fork()
            if calls[s.pc] == GET_CLOCK:
                count["clock_calls"] += 1
                if not isinstance(s.reg[1], int) or s.reg[1] & 7 or not STACK - 4096 <= s.reg[1] <= STACK - 40:
                    raise Unsupported("Clock is not written to the stack")
                t.mem.update({s.reg[1] + 8 * i: value for i, value in enumerate(clock)})
                t.reg[0] = clock_result
            elif calls[s.pc] == SET_RETURN_DATA:
                count["return_data_calls"] += 1
                if s.reg[2] != 16:
                    found.append("different")
                    return
                returned = [engine.load(s, s.reg[1] + 8 * i, 8) for i in range(2)]
                t.reg[0] = 0
            else:
                raise Unsupported("another syscall")
            t.reg[1:6] = [None] * 5                                   # a syscall may change these, so using one is an error
            t.pc += 1
            engine.run(t, lambda kind, end: stopped(kind, end, returned))
            return
        count["exits"] += 1
        right = bv(s.reg[0]) == code
        if returned:
            count["accepting_exits"] += 1
            right = z3.And(right, code == 0, bv(returned[0]) == first, bv(returned[1]) == second)
        else:
            right = z3.And(right, code != 0)
        engine.solver.push()
        engine.solver.add(z3.Not(right))
        answer = engine.solver.check()
        if answer != z3.unsat:
            found.append("different" if answer == z3.sat else "unknown")
        engine.solver.pop()

    try:
        engine.run(State({}, entry), stopped)
    except (Unsupported, KeyError, TypeError, z3.Z3Exception) as error:
        found.append("different" if "unwritten" in str(error) else "unknown")
        count["stopped_by"] = str(error)
    return {"status": "proved" if not found else found[0], **count}


def altered(image):
    """(kind, instruction, image) with one change: a jump that is never taken, an input read one byte further, or a constant one higher."""
    text, offset, _ = elf_text(image)
    rows = [struct.unpack_from("<BBhi", text, 8 * k) for k in range(len(text) // 8)]

    def change(k, row):
        out = bytearray(image)
        struct.pack_into("<BBhi", out, offset + 8 * k, *row)
        return bytes(out)
    for k, (op, regs, off, imm) in enumerate(rows):
        jump, memory_from_input = op & 7 == 5 and op not in (0x05, 0x85, 0x95), op in (0x71, 0x79) and regs >> 4 == 9
        if jump:
            yield "jump removed", k, change(k, (0x05, 0, 0, 0))
        if memory_from_input:
            yield "read moved", k, change(k, (op, regs, off + 1, imm))
        if op in (0x18, 0xb7, 0x77) or jump and not op & 8:
            yield "constant changed", k, change(k, (op, regs, off, imm + 1))


def main():
    image = compile_gate()
    proof = check(image)
    if proof["status"] != "proved" or not proof["accepting_exits"]:
        raise SystemExit(json.dumps(proof))
    kinds, places, images = zip(*altered(image))
    with ProcessPoolExecutor() as pool:
        answers = [r["status"] for r in pool.map(check, images, chunksize=4)]
    changes = {kind: {"tried": kinds.count(kind), "with_a_counterexample": sum(k == kind and a == "different" for k, a in zip(kinds, answers)),
                      "undecided": sum(k == kind and a == "unknown" for k, a in zip(kinds, answers)),
                      "still_proved_at": [n for k, n, a in zip(kinds, places, answers) if k == kind and a == "proved"]} for kind in dict.fromkeys(kinds)}
    print(json.dumps({
        "schema": "crust/percolator-m22-proof/v1", "elf_sha256": hashlib.sha256(image).hexdigest(), "elf_bytes": len(image), "z3": z3.get_version_string(),
        "proof": proof, "from_the_first_instruction": True, "input_bytes_unconstrained": True, "clock_result_and_fields_unconstrained": True,
        "error_codes_and_return_data_included": True,
        "one_change_at_a_time": changes,
        "syscalls_proved": False, "runtime_serialization_proved": False, "compiler_proved": False, "provider_authenticated": False}, indent=2))


if __name__ == "__main__":
    main()
