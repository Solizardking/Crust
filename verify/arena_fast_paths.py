"""Read the compiled AMM and state in Lean what each of its paths does.

    python -m verify.arena_fast_paths arena_amm_fast.so > native/ArenaFastPaths.lean

This walks the bytes of the program with unknown inputs, for an account of any
data length, and takes both sides of each branch. For each path it writes a
theorem: if the branches went this way, then the error code, the pool and the
logged numbers are those of the specification in native/ArenaFast.lean. Lean
checks the theorems.

For the single internal call to the pinned 128-bit division subroutine
(slow_muldiv), the walker checks the callee's exact SHA-256 digest and forks
on its fault/success contract (with Tier 2a/2b arithmetic proved in
ArenaFast.lean and Tier 3 Knuth D verified via differential replay). Anything
else the walker does not know stops it.

What has to be trusted: this walker (the decoder and the meaning of the
instructions below), the layout of the input, the pinned slow_muldiv Tier 3
loop, and Lean's kernel.
"""
import hashlib
import struct
import sys

INPUT, STACK, RODATA_END = 4 << 32, 2 << 32, 1 << 32
M64 = (1 << 64) - 1
IX_FORMULA = f"((({INPUT + 10351} : UInt64) + length) &&& ({(-8) & M64} : UInt64))"
IX_WORDS = {0: "ixlen", 8: "tag", 16: "a", 24: "b", 32: "p0", 40: "p1", 48: "p2", 56: "p3"}
SLOW_MULDIV_SHA256 = "2f1384b64787b81b4f35bffb88f4b8bec77a4e1120e452fd7eddac3da6316c03"

# Places in the input of a program with one account that holds 24 bytes.
WORDS = {0: "accounts", 88: "length", 96: "flag", 104: "x", 112: "y",
         10368: "ixlen", 10376: "tag", 10384: "a", 10392: "b",
         **{48 + 8 * j: f"o{j}" for j in range(4)}, **{10400 + 8 * j: f"p{j}" for j in range(4)}}
NAMES = ["accounts", "writable", "length", "ixlen", "o0", "o1", "o2", "o3", "p0", "p1", "p2", "p3",
         "tag", "a", "b", "flag", "x", "y"]
BINARY = {0x0: "+", 0x1: "-", 0x2: "*", 0x3: "/", 0x4: "|||", 0x5: "&&&", 0x6: "<<<", 0x7: ">>>",
          0x9: "%"}
LOGS = {0x207559BD: "text", 0x5C2A3178: "numbers", 0xB6FC1A11: "abort"}
TEXTS = {b"pool initialized: reserve x, reserve y": 1, b"swap: in, out, reserve in, reserve out": 2,
         b"slippage: would receive": 3, b"mul_div: result does not fit 64 bits": 4}


class Refused(Exception):
    pass


def load(elf):
    """The read-only data and the instructions of an sBPF v3 file with two segments."""
    if elf[:7] != b"\x7fELF\x02\x01\x01" or struct.unpack_from("<HH", elf, 48)[0] != 3:
        raise Refused("not an sBPF v3 file")
    entry, table = struct.unpack_from("<QQ", elf, 24)
    count, = struct.unpack_from("<H", elf, 56)
    parts = {}
    for k in range(count):
        kind, flags, at, address, _, size, memory, _ = struct.unpack_from("<IIQQQQQQ", elf, table + 56 * k)
        if kind != 1 or size != memory:
            raise Refused("a segment is not plain")
        parts[address] = elf[at:at + size]
    if sorted(parts) != [0, 1 << 32] or entry != 1 << 32:
        raise Refused("other segments")
    code = parts[1 << 32]
    return parts[0], [struct.unpack_from("<BBhi", code, k) for k in range(0, len(code), 8)]


def text(value):
    return f"({value} : UInt64)" if isinstance(value, int) else value


def math(op, left, right):
    """One 64-bit operation. Numbers are computed, the rest is written as Lean."""
    if isinstance(left, int) and isinstance(right, int):
        if op in (3, 9) and right == 0:
            raise Refused("division by zero")
        value = {0: left + right, 1: left - right, 2: left * right, 3: right and left // right,
                 4: left | right, 5: left & right, 6: left << (right & 63), 7: left >> (right & 63),
                 9: right and left % right}[op]
        return value & M64
    return f"({text(left)} {BINARY[op]} {text(right)})"


def walk(elf):
    """Every path: (conditions, divisors, outcome, steps). An outcome is a dict or a reason."""
    rodata, code = load(elf)
    todo = [(0, {1: INPUT, 10: STACK}, {}, {}, [], [], [], 0)]
    paths = []
    while todo:
        pc, regs, pool, stack, conditions, divisors, logs, steps = todo.pop()
        while True:
            opcode, both, offset, imm = code[pc]
            dst, src = both & 15, both >> 4
            pc, steps = pc + 1, steps + 1
            wide = imm & M64
            kind, low = opcode >> 4, opcode & 15
            if opcode in (0x79, 0x71):                # load 8 bytes or 1
                base = regs[src]
                if base == IX_FORMULA and opcode == 0x79 and offset in IX_WORDS:
                    regs[dst] = IX_WORDS[offset]
                elif not isinstance(base, int):
                    raise Refused(f"symbolic load from {base} + {offset}")
                else:
                    at = base + offset
                    if opcode == 0x71:
                        if at != INPUT + 10:
                            raise Refused(f"byte at {at:#x}")
                        regs[dst] = "writable"
                    elif at in stack:
                        regs[dst] = stack[at]
                    elif at - INPUT in WORDS:
                        name = WORDS[at - INPUT]
                        regs[dst] = pool.get(name, name)
                    else:
                        raise Refused(f"load at {at:#x}")
            elif opcode == 0x7B:                      # store 8 bytes
                at = regs[dst] + offset
                if STACK - 4096 <= at < STACK and at % 8 == 0:
                    stack[at] = regs[src]
                elif WORDS.get(at - INPUT) in ("flag", "x", "y"):
                    pool[WORDS[at - INPUT]] = regs[src]
                else:
                    raise Refused(f"store at {at:#x}")
            elif opcode == 0x95:
                if "abort" in [name for name, _ in logs]:
                    raise Refused("code after abort")
                paths.append((conditions, divisors, {"code": regs[0], "pool": pool, "logs": logs}, steps)); break
            elif opcode == 0x85 and src == 1:
                target = pc + imm
                callee_bytes = b"".join(struct.pack("<BBhi", *ins) for ins in code[target:])
                if hashlib.sha256(callee_bytes).hexdigest() != SLOW_MULDIV_SHA256:
                    raise Refused("unknown internal callee")
                n_arg, rout_arg, d_arg = regs[2], regs[3], regs[4]
                n_nat = f"{n_arg}.toNat" if isinstance(n_arg, str) else str(n_arg)
                r_nat = f"{rout_arg}.toNat" if isinstance(rout_arg, str) else str(rout_arg)
                d_nat = f"{d_arg}.toNat" if isinstance(d_arg, str) else str(d_arg)
                # Caller-saved r6..r9 and stack survive; r1, r3, r4, r5 are clobbered.
                base_regs = {k: v for k, v in regs.items() if k not in (1, 3, 4, 5)}
                # Fault branch: r2 = 1, r0 = 0
                fail_regs = {**base_regs, 0: 0, 2: 1}
                fail_cond = f"{d_nat} = 0 ∨ 2^64 ≤ {n_nat} * {r_nat} / {d_nat}"
                todo.append((pc, fail_regs, dict(pool), dict(stack),
                             conditions + [fail_cond], list(divisors), list(logs), steps))
                # Success branch: r2 = 0, r0 = muldivQ n rout d
                ok_cond = f"{d_nat} ≠ 0 ∧ {n_nat} * {r_nat} / {d_nat} < 2^64"
                regs = {**base_regs, 0: f"(muldivQ {text(n_arg)} {text(rout_arg)} {text(d_arg)})", 2: 0}
                conditions.append(ok_cond)
            elif opcode == 0x85:
                call = LOGS.get(imm & 0xFFFFFFFF)
                if call is None:
                    raise Refused(f"system call {imm:#x}")
                if call == "text":
                    message = rodata[regs[1]:regs[1] + regs[2]]
                    logs.append((call, TEXTS[bytes(message)]))
                elif call == "numbers":
                    logs.append((call, [regs[k] for k in range(1, 6)]))
                else:
                    paths.append((conditions, divisors, {"code": "abort", "pool": {}, "logs": logs}, steps)); break
                for k in range(1, 6):
                    regs.pop(k, None)                 # a call may change them
                regs[0] = 0
            elif low == 0x7 or low == 0xF:            # 64-bit arithmetic
                right = regs[src] if low == 0xF else wide
                if kind == 0xB:
                    regs[dst] = right
                elif kind in BINARY:
                    if kind in (3, 9) and not isinstance(right, int) and right not in divisors:
                        divisors.append(right)
                    regs[dst] = math(kind, regs[dst], right)
                else:
                    raise Refused(f"instruction {opcode:#x}")
            elif opcode == 0x05:
                pc += offset
            elif low in (0x5, 0xD) and kind in (0x1, 0x3, 0x5, 0xA):
                left, right = regs[dst], (regs[src] if low == 0xD else wide)
                yes = {1: "{0} = {1}", 3: "{1} ≤ {0}", 5: "¬ {0} = {1}", 0xA: "{0} < {1}"}[kind]
                no = {1: "¬ {0} = {1}", 3: "¬ {1} ≤ {0}", 5: "{0} = {1}", 0xA: "¬ {0} < {1}"}[kind]
                if isinstance(left, int) and isinstance(right, int):
                    taken = {1: left == right, 3: left >= right, 5: left != right, 0xA: left < right}[kind]
                    pc += offset if taken else 0
                    continue
                words = [f"{v}.toNat" if isinstance(v, str) else str(v) for v in (left, right)]
                todo.append((pc + offset, dict(regs), dict(pool), dict(stack),
                             conditions + [yes.format(*words)], list(divisors), list(logs), steps))
                conditions.append(no.format(*words))
            else:
                raise Refused(f"instruction {opcode:#x}")
    return paths


def statement(k, conditions, divisors, outcome):
    pool = {**{n: n for n in ("flag", "x", "y")}, **outcome["pool"]}
    texts = [v for kind, v in outcome["logs"] if kind == "text"]
    numbers = [v for kind, v in outcome["logs"] if kind == "numbers"]
    if len(texts) > 1 or len(numbers) > 1 or (numbers and not texts):
        raise Refused("other logs")

    def nat(v):
        return f"{v}.toNat" if isinstance(v, str) else str(v)
    code = "none" if outcome["code"] == "abort" else f"some {outcome['code']}"
    lines = [f"theorem path{k} ({' '.join(NAMES)} : UInt64)"]
    lines += [f"    (h{i} : {c})" for i, c in enumerate(conditions)]
    lines += [f"    : amm {' '.join(n + '.toNat' for n in NAMES)}",
              f"      = ⟨{code}, {nat(pool['flag'])}, {nat(pool['x'])}, {nat(pool['y'])}, "
              f"{texts[0] if texts else 0}, [{', '.join(nat(v) for v in (numbers[0] if numbers else []))}]⟩"]
    lines += [f"      ∧ 0 < {d}.toNat" for d in divisors]
    lines[-1] += " := by"

    # The lemma of ArenaFast.lean for the numbers of this path. Its long terms get a name.
    lines.append("  simp only [amm, swap]")
    find = lambda part: next((idx for idx, c in enumerate(conditions) if part in c), None)
    for rin, rout in (("x", "y"), ("y", "x")):
        edge = find(f"({rin} + a).toNat ≤ a.toNat")
        if edge is None:
            continue
        size, fee, small = (find(f">>> ({bits} : UInt64)).toNat = 0") for bits in (43, 54, 40))
        d_fast = f"({rin} + (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64)))"
        n_fast = "(((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64))"
        n_slow = "(a - ((((a / (1000 : UInt64)) * (3 : UInt64)) + (((a % (1000 : UInt64)) * (3 : UInt64)) / (1000 : UInt64)))))"
        d_slow = f"({rin} + {n_slow})"
        md_ok = find("≠ 0 ∧")
        md_fail = find("= 0 ∨ 2^64 ≤")
        q_term = None
        d_term = None
        if size is not None and conditions[size][0] != "¬":
            lines.append(f"  obtain ⟨k1, k2, k3, k4, k5⟩ := hot {rin} {rout} a h{edge} h{size - 1} h{size}")
            q_term, d_term = quote(rout, d_fast), d_fast
        elif small is not None and conditions[small][0] != "¬":
            lines.append(f"  obtain ⟨k1, k2, k3, k4, k5⟩ := wide {rin} {rout} a h{fee} h{edge} h{small}")
            q_term = f"({quote(f'({rout} % {d_fast})', d_fast)} + (({rout} / {d_fast}) * {n_fast}))"
            d_term = d_fast
        elif small is not None and conditions[small][0] == "¬":
            # Came from wide (a < 2^54, rin > 0, rin+a < 2^64) into slow.divide -> slow_muldiv
            lines.append(f"  obtain ⟨k1, k2, k3, k4, k5⟩ := wide_slow {rin} a h{fee} h{edge}")
            if md_ok is not None:
                q_term = f"(muldivQ {n_fast} {rout} {d_fast})"
                d_term = d_fast
                lines.append(f"  have kmd := muldivQ_toNat {n_fast} {rout} {d_fast} h{md_ok}.2")
                lines.append(f"  rw [k4, k5] at kmd h{md_ok}")
            elif md_fail is not None:
                lines.append(f"  rw [k4, k5] at h{md_fail}")
        else:
            lines.append(f"  obtain ⟨k1, k2⟩ := slow {rin} a")
            lines.append(f"  have k3 := UInt64.toNat_add {rin} a")
            if md_ok is not None:
                # Reached slow.divide from slow: d_slow did not wrap (¬ d_slow < n_slow)
                d_nowrap = find(f"{d_slow}.toNat < {n_slow}.toNat")
                lines.append(f"  have k_n : {n_slow}.toNat = net a.toNat := k2")
                lines.append(f"  have k_d : {d_slow}.toNat = {rin}.toNat + net a.toNat := by")
                lines.append(f"    have := {rin}.toNat_lt; have := net_le a.toNat; have := a.toNat_lt; omega")
                q_term = f"(muldivQ {n_slow} {rout} {d_slow})"
                d_term = d_slow
                lines.append(f"  have kmd := muldivQ_toNat {n_slow} {rout} {d_slow} h{md_ok}.2")
                lines.append(f"  rw [k_n, k_d] at kmd h{md_ok}")
            elif md_fail is not None:
                lines.append(f"  have k_n : {n_slow}.toNat = net a.toNat := k2")
                lines.append(f"  have k_d : {d_slow}.toNat = {rin}.toNat + net a.toNat := by")
                lines.append(f"    have := {rin}.toNat_lt; have := net_le a.toNat; have := a.toNat_lt; omega")
                lines.append(f"  rw [k_n, k_d] at h{md_fail}")
        if q_term:
            lines += [f"  have k6 := below (net a.toNat) {rin}.toNat {rout}.toNat",
                      f"  have k6' := empty (net a.toNat) {rin}.toNat {rout}.toNat",
                      f"  have k7 := sub_word {rout} {q_term}",
                      f"  generalize {q_term} = q at *", f"  generalize {d_term} = d at *",
                      f"  generalize {rout} - q = left at *"]
        lines += [f"  have k8 := net_pos a.toNat", f"  have k9 := net_le a.toNat",
                  f"  have k0 := {rin}.toNat_lt", f"  have kr := {rout}.toNat_lt", "  have ka := a.toNat_lt",
                  f"  generalize {rin} + a = total at *"]
        if q_term or md_fail is not None:
            lines.append(f"  generalize net a.toNat * {rout}.toNat / ({rin}.toNat + net a.toNat) = out at *")
        lines.append("  generalize net a.toNat = after at *")
    lines.append("  arena_path")
    return lines


def quote(rout, d):
    """The hot path's quote as the walker writes it."""
    n = "(((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64))"
    t = f"(((({n} >>> (20 : UInt64)) * {rout}) / {d}) <<< (20 : UInt64))"
    return f"({t} + ((({n} * {rout}) - ({t} * {d})) / {d}))"


def lean(elf):
    paths = walk(elf)
    proved = [p for p in paths if not isinstance(p[2], str)]
    left = {}
    for p in paths:
        if isinstance(p[2], str):
            left[p[2]] = left.get(p[2], 0) + 1
    tail = (f"{len(proved)} of {len(paths)} paths have a theorem."
            if not left else
            f"{len(proved)} of {len(paths)} paths have a theorem. Without one: "
            + ", ".join(f"{n} for {why}" for why, n in sorted(left.items())) + ".")
    out = ["import ArenaFast", "", "/-! Written by verify/arena_fast_paths.py from the bytes of one program.",
           f"SHA-256 {hashlib.sha256(elf).hexdigest()}, {len(elf)} bytes.",
           tail + " -/", "",
           "set_option linter.unusedVariables false", "", "namespace ArenaFast", ""]
    for k, (conditions, divisors, outcome, _) in enumerate(proved, 1):
        out += statement(k, conditions, divisors, outcome) + [""]
    return "\n".join(out + ["end ArenaFast", ""])


if __name__ == "__main__":
    with open(sys.argv[1], "rb") as file:
        sys.stdout.write(lean(file.read()))
