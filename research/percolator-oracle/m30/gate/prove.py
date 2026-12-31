"""Proves the whole compiled gate, from its first instruction, for every input the runtime could hand it.

As in M22, the input region is a list of unconstrained 64-bit words and Clock's result and fields are unconstrained, so nothing is
assumed about how accounts are laid out. ``wanted`` is written from the field tables in ``sources_model`` and shares no code with ``sources_gate``.

    python prove.py > proof.json              # the proof, then every single change to the program
"""
from concurrent.futures import ProcessPoolExecutor
import hashlib
import importlib.util
import json
from pathlib import Path
import struct
import sys

from solders.pubkey import Pubkey
import z3

from verify.abi import elf_text
from verify.sbpf import STACK, State, Unsupported, bv

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import sources_model as model                                                              # noqa: E402
from sources_gate import GET_CLOCK, SET_RETURN_DATA, compile_gate                             # noqa: E402

M22 = HERE.parent.parent / "m22"
sys.path.insert(0, str(M22))
_spec = importlib.util.spec_from_file_location("m22_prove", M22 / "prove.py")
m22 = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(m22)
raw, same, padded, Input = m22.raw, m22.same, m22.padded, m22.Input
RETURNED = 4


def wanted(clock_result, now):
    """(error code, the words of the return data) for any input. Written from Solana's input layout."""
    header = 1 + 3 + 4 + 32 + 32 + 8 + 8                       # marker, signer, writable, executable, spare, key, owner, lamports, length
    sizes = model.size(model.PYTH_FIELDS), model.size(model.CHAINLINK_FIELDS), 32
    at, starts = 8, []
    for size in sizes:
        starts.append(at)
        at += header + padded(size) + m22.RESERVE + 8
    length = at
    pyth, link, record = (start + header for start in starts)
    pyth_fields, link_fields = model.layout(model.PYTH_FIELDS), model.layout(model.CHAINLINK_FIELDS)

    def a(name):
        return raw(pyth + pyth_fields[name][0], pyth_fields[name][1])

    def b(name):
        return raw(link + link_fields[name][0], link_fields[name][1])

    number = lambda text: int.from_bytes(text, "little")
    shape = z3.And(raw(0, 8) == 3, raw(length, 8) == 0, *(z3.And(raw(start, 1) == 0xFF, raw(start + 2, 2) == 0, raw(start + 80, 8) == size) for start, size in zip(starts, sizes)))
    identity = z3.And(*(same(start + 8 + 32 * i, bytes(Pubkey.from_string(name))) for start, names in zip(starts, (model.PYTH, model.CHAINLINK)) for i, name in enumerate(names)),
                      raw(starts[2] + 40, 32) == raw(length + 8, 32), same(record, model.RECORD_TAG))
    answer = b("answer")
    content = z3.And(a("discriminator") == number(model.DISCRIMINATORS[0]), a("variant") == 1, a("feed_id") == number(bytes.fromhex(model.FEED)), a("exponent") == -8, a("unused") == 0,
                     b("discriminator") == number(model.DISCRIMINATORS[1]), b("version") == 2, b("state") == 1, b("decimals") == 8, b("live_length") == 1)
    halted, last_a, last_b = (raw(record + 8 * i, 8) for i in (1, 2, 3))
    price, seen = a("price"), a("publish_time")
    usable = z3.And(shape, identity, content, clock_result == 0, price >= 0, seen >= 0, now >= 0, answer >= 0, answer < 2**63)          # signed
    other, at_b = z3.Extract(63, 0, answer), z3.ZeroExt(32, b("timestamp"))
    wide = lambda x: z3.ZeroExt(64, x)                                                       # 128 bits: these products cannot wrap

    def one_source(base, last, observed, value):
        return ((base + 6, observed == 0), (base + 7, observed > now), (base + 8, now - observed > model.MAX_AGE), (base + 9, z3.ULE(observed, last)),
                (base + 10, value < model.FLOOR), (base + 11, value > model.CEILING))
    # This rule comes after the bounds on both prices, where 64 bits are enough: see products_fit.
    apart = lambda high, low: z3.UGT((high - low) * 10_000, low * model.APART_BPS)
    rules = ((7020, halted != 0), *one_source(7100, last_a, seen, price), (7112, z3.UGT(a("conf"), model.CEILING)),
             (7113, z3.UGT(wide(a("conf")) * 10_000, wide(price) * model.CONFIDENCE_BPS)), *one_source(7200, last_b, at_b, other),
             (7023, z3.If(price > other, apart(price, other), apart(other, price))))
    code = z3.BitVecVal(0, 64)
    for value, refused in reversed(rules):
        code = z3.If(refused, z3.BitVecVal(value, 64), code)
    middle = z3.Extract(63, 0, z3.UDiv(z3.UDiv(wide(price) + wide(other), z3.BitVecVal(2, 128)), z3.BitVecVal(100, 128)))
    return z3.If(usable, code, z3.BitVecVal(1, 64)), (middle, seen, at_b, z3.BitVecVal(model.PYTH_KNOWS_CONFIDENCE, 64))


def products_fit():
    """Prices up to the ceiling cannot make a product of the last rule wrap in 64 bits."""
    solver, value = z3.Solver(), z3.BitVec("value", 64)
    solver.add(z3.ULE(value, model.CEILING), z3.Or(*(z3.ZeroExt(64, value * k) != z3.ZeroExt(64, value) * k for k in (10_000, model.APART_BPS))))
    return solver.check() == z3.unsat


def check(image, timeout_ms=20_000):
    """{"status": "proved" | "different" | "unknown", ...}"""
    text, _, entry = elf_text(image)
    engine = Input(text, timeout_ms=timeout_ms)
    calls = {k: engine.code[k][3] & 0xFFFFFFFF for k, row in enumerate(engine.code) if row[0] == 0x85 and row[1] >> 4 == 0}
    engine.code = [(0x95, 0, 0, 0) if k in calls else row for k, row in enumerate(engine.code)]      # stop there; ``stopped`` carries on
    clock_result, *clock = z3.BitVecs("clock_result " + " ".join(f"clock_{i}" for i in range(m22.CLOCK_FIELDS)), 64)
    code, words = wanted(clock_result, clock[4])
    count, found = {"exits": 0, "accepting_exits": 0, "clock_calls": 0, "return_data_calls": 0}, []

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
                if s.reg[2] != 8 * RETURNED:
                    found.append("different")
                    return
                returned = [engine.load(s, s.reg[1] + 8 * i, 8) for i in range(RETURNED)]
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
            right = z3.And(right, code == 0, *(bv(got) == word for got, word in zip(returned, words, strict=True)))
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


def main():
    image = compile_gate()
    proof = check(image, 60_000)
    if proof["status"] != "proved" or not proof["accepting_exits"] or not products_fit():
        raise SystemExit(json.dumps(proof))
    kinds, places, images = zip(*m22.altered(image))
    with ProcessPoolExecutor() as pool:
        answers = [r["status"] for r in pool.map(check, images, chunksize=2)]
    changes = {kind: {"tried": kinds.count(kind), "with_a_counterexample": sum(k == kind and a == "different" for k, a in zip(kinds, answers)),
                      "undecided": sum(k == kind and a == "unknown" for k, a in zip(kinds, answers)),
                      "still_proved_at": [n for k, n, a in zip(kinds, places, answers) if k == kind and a == "proved"]} for kind in dict.fromkeys(kinds)}
    print(json.dumps({
        "schema": "crust/percolator-m30-proof/v1", "elf_sha256": hashlib.sha256(image).hexdigest(), "elf_bytes": len(image), "z3": z3.get_version_string(),
        "proof": proof, "from_the_first_instruction": True, "input_bytes_unconstrained": True, "clock_result_and_fields_unconstrained": True,
        "error_codes_and_return_data_included": True, "products_of_the_last_rule_fit_in_64_bits": True, "one_change_at_a_time": changes,
        "syscalls_proved": False, "runtime_serialization_proved": False, "compiler_proved": False, "providers_authenticated": False}, indent=2))


if __name__ == "__main__":
    main()
