"""Program addresses, and calls from one program to another. The rules come from Agave 4.5.2, and this file copies no code from it.

A call first gives the callee what the caller has changed so far, then runs it, then gives the caller what the callee
changed. Only accounts that the call names take part. If the callee fails, the whole transaction fails: a program
cannot catch an error.
"""
import functools
import hashlib
import struct

from compiler.pda import on_curve
from crust_sdk.app import AccountMeta, Instruction, address, address_bytes
from research.cv14.m1.bank import Unsupported
from research.cv16 import syscalls

INPUT, SPARE = 4 << 32, 10_240                              # as in sbpf.py
INVOKE, DERIVE, PER_UNIT = 946, 1500, 250                   # units: a call, one try to derive an address, and its bytes for one unit
SEEDS, SEED, SIGNERS = 16, 32, 16                           # the most seeds of an address, bytes of a seed, and derived signers of a call
ACCOUNTS, DATA = 255, 10_240                                # the most accounts and bytes of data of a call
LEVELS, INSTRUCTIONS = 9, 64                                # the most programs open inside each other, and instructions of a transaction
UPGRADEABLE = "BPFLoaderUpgradeab1e11111111111111111111111"
# Agave never lets a program call these: the native loader, two loaders and the three signature checks.
REFUSED = {"NativeLoader1111111111111111111111111111111", "BPFLoader1111111111111111111111111111111111", "BPFLoader2111111111111111111111111111111111",
           "Ed25519SigVerify111111111111111111111111111", "KeccakSecp256k11111111111111111111111111111", "Secp256r1SigVerify1111111111111111111111111"}


class Frame:
    """One running program: its accounts, what it may do with them, and its input in memory."""

    def __init__(self, bank, work, ins, signers, writable, regions, above=None):
        self.bank, self.work, self.program, self.signers, self.writable, self.above = bank, work, ins.program_id, signers, writable, above
        self.height = above.height + 1 if above else 1
        #: each account once: the input before its data, its data, and its length when the program started
        self.accounts = {key: (head, data, len(data[1])) for key, head, data in
                         zip(dict.fromkeys(a.address for a in ins.accounts), regions[::2], regions[1::2])}

    def fields(self, key):
        """Owner, lamports and length as the program left them in its input."""
        head = self.accounts[key][0][1]
        return address(head[-48:-16]), *struct.unpack("<QQ", head[-16:])


# -- program addresses

@functools.cache
def derive(seeds, program):
    """The address of these seeds, or None if someone could have its key, or there are too many or too long seeds."""
    if len(seeds) > SEEDS or any(len(s) > SEED for s in seeds):
        return None
    found = hashlib.sha256(b"".join(seeds) + program + b"ProgramDerivedAddress").digest()
    return None if on_curve(found) else found


def seeds_and_program(m):
    parts = m.ranges(m.get(1), m.get(2))
    if len(parts) > SEEDS:
        raise m.failed("too many seeds")
    seeds = []
    for at, size in parts:
        if size > SEED:
            raise m.failed("a seed that is too long")
        seeds.append(m.read(at, size))
    return tuple(seeds), m.read(m.get(3), 32)


def create_address(m):
    m.pay(DERIVE)
    found = derive(*seeds_and_program(m))
    if found is None:
        return 1
    m.write(m.get(4), found)
    return 0


def find_address(m):
    m.pay(DERIVE)
    seeds, program = seeds_and_program(m)
    for bump in range(255, 0, -1):                          # Agave never tries 0
        found = derive((*seeds, bytes([bump])), program)
        if found is not None:
            to, last = m.get(4), m.get(5)
            m.place(last, 1, store=True)
            m.place(to, 32, store=True)
            if to <= last < to + 32:
                raise m.failed("an address and a bump seed that overlap")
            m.write(last, bytes([bump]))
            m.write(to, found)
            return 0
        m.pay(DERIVE)
    return 1


# -- reading a call from the memory of the caller

def limits(m, accounts, data):
    if accounts > ACCOUNTS or data > DATA:
        raise m.failed("a call with too many accounts or too much data")
    m.pay(data // PER_UNIT + 34 * accounts // PER_UNIT)


def flags(*values):
    if max(values) > 1:
        raise syscalls.Fault("InvalidArgument", "an account flag that is not 0 or 1")
    return map(bool, values)


def instruction_c(m):
    program, metas, count, data, size = struct.unpack("<5Q", m.read(m.get(1), 40, 8))
    program = m.read(program, 32)
    rows, data = m.read(metas, 16 * count, 8), m.read(data, size)
    limits(m, count, size)
    accounts = []
    for key, writable, signer in struct.iter_unpack("<QBB6x", rows):
        signer, writable = flags(signer, writable)
        accounts.append(AccountMeta(address(m.read(key, 32)), signer, writable))
    return Instruction(address(program), tuple(accounts), data)


def instruction_rust(m):
    metas, _, count, data, _, size, program = struct.unpack("<6Q32s", m.read(m.get(1), 80, 8))
    rows, data = m.read(metas, 34 * count), m.read(data, size)
    limits(m, count, size)
    return Instruction(address(program), tuple(AccountMeta(address(key), *flags(*bits)) for key, *bits in struct.iter_unpack("<32sBB", rows)), data)


def signers_of(m, program):
    """The addresses that the caller signs for, by its own seeds."""
    lists = m.ranges(m.get(4), m.get(5))
    if len(lists) > SIGNERS:
        raise m.failed("too many signers")
    found = set()
    for at, count in lists:
        parts = m.ranges(at, count)
        if len(parts) > SEEDS:
            raise syscalls.Fault("MaxSeedLengthExceeded", "too many seeds")
        key = derive(tuple(m.read(*part) for part in parts), address_bytes(program))
        if key is None:
            raise m.failed("seeds without an address")
        found.add(address(key))
    return found


def infos(m, size, layout, key):
    """The rows of the caller's account list, and the address that each of them names."""
    at, count = m.get(2), m.get(3)
    if at + count * size >= INPUT:
        raise m.failed("an account list in the input")
    rows = list(struct.iter_unpack(layout, m.read(at, count * size, 8)))
    if count > ACCOUNTS:
        raise m.failed("too many accounts in the list")
    m.pay(count * 80 // PER_UNIT)
    return rows, [m.read(row[key], 32) for row in rows]


def expect(m, given, wanted):
    if given != wanted:
        raise m.failed("an account list that points to another place")


def length_c(m, n, row, start):
    """Where the caller keeps the length of an account. Every pointer of the row must be the one from the input."""
    key, lamports, _, data, owner, _ = row
    expect(m, (key, owner, lamports, data), (start - 80, start - 48, start - 16, start))
    return m.get(2) + 56 * n + 16


def length_rust(m, n, row, start):
    key, lamports, data, owner = row
    expect(m, (key, owner), (start - 80, start - 48))
    for cell, size, wanted in ((lamports, 8, start - 16), (data, 16, start)):       # each pointer comes after two counters and a lock
        at = cell + 24 & syscalls.U64
        found = m.read(at, size, 8) if at < INPUT or cell == lamports else b""
        if at >= INPUT:
            raise m.failed("a pointer in the input")
        expect(m, int.from_bytes(found[:8], "little"), wanted)
    if at + 8 >= INPUT:
        raise m.failed("a length in the input")
    return at + 8


KINDS = {"c": (instruction_c, 56, "<6Q8x", length_c), "rust": (instruction_rust, 48, "<4Q16x", length_rust)}


# -- the call

def invoke(m, kind):
    caller, (instruction, size, layout, length) = m.frame, KINDS[kind]
    if caller is None:
        raise Unsupported("a call between programs without a bank")
    bank, work = caller.bank, caller.work
    m.pay(INVOKE)
    ins = instruction(m)
    seeds = signers_of(m, caller.program)
    if ins.program_id in REFUSED:
        raise m.failed("a program that no program can call")
    if ins.program_id == UPGRADEABLE:
        raise Unsupported("a call to the upgradeable loader")

    # The callee may not get more than the caller has, apart from its derived signers.
    if not {ins.program_id, *(a.address for a in ins.accounts)} <= bank.named:
        raise syscalls.Fault("MissingAccount", "an account that the transaction does not name")
    bank.count += 1
    signers, writable = ({a.address for a in ins.accounts if getattr(a, what)} for what in ("signer", "writable"))
    keys = list(dict.fromkeys(a.address for a in ins.accounts))
    for key in keys:
        if key not in caller.accounts:
            raise syscalls.Fault("MissingAccount", "an account that the caller does not have")
        if key in writable - caller.writable or key in signers - caller.signers - seeds:
            raise syscalls.Fault("PrivilegeEscalation", "a right that the caller does not have")
    if ins.program_id not in caller.accounts:
        raise syscalls.Fault("MissingAccount", "a program that the caller does not have")

    # Where the caller keeps each length. A Rust program has it in its own memory, apart from the input.
    rows, listed = infos(m, size, layout, 0)
    lengths = {}
    for key in keys:
        held = bank.held(work, key)
        if held.executable:
            m.pay(len(held.data) // PER_UNIT)
            continue
        if address_bytes(key) not in listed:
            raise syscalls.Fault("MissingAccount", "an account that is not in the list")
        n = listed.index(address_bytes(key))
        start, first = caller.accounts[key][1][0], caller.accounts[key][2]
        lengths[key] = at = length(m, n, rows[n], start)
        m.place(at, 8, store=True)
        now = int.from_bytes(m.read(at, 8), "little")
        if now > first + SPARE:
            raise syscalls.Fault("InvalidRealloc", "an account that is too long")
        m.pay(now // PER_UNIT)

    # The callee sees what the caller did.
    moved, stale = 0, set()
    for key, at in lengths.items():
        owner, lamports, _ = caller.fields(key)
        now, before = int.from_bytes(m.read(at, 8), "little"), bank.held(work, key)
        data = caller.accounts[key][1][1]
        if key in writable or now != len(data) or owner != before.owner:
            stale.add(key)
        error = bank.change(caller, key, owner, lamports, now)
        if error:
            raise syscalls.Fault(error, "a change that the caller may not make")
        moved += lamports - before.lamports

    above = caller
    while above and above.program != ins.program_id:
        above = above.above
    if above not in (None, caller):
        raise syscalls.Fault("ReentrancyNotAllowed", "a program that is open further up")
    if moved:
        raise syscalls.Fault("UnbalancedInstruction", "lamports that the caller has only moved in part")
    if bank.count > INSTRUCTIONS:
        raise syscalls.Fault("MaxInstructionTraceLengthExceeded", "too many instructions")
    if caller.height == LEVELS:
        raise syscalls.Fault("CallDepth", "programs nested too deep")
    if ins.program_id not in bank.programs:
        raise syscalls.Fault("UnsupportedProgramId", "an account that is not a program")
    try:
        units, error = bank.one(work, ins, signers, writable, m.left, caller)
    except syscalls.Fault as fault:
        m.left -= m.left if fault.units is None else fault.units
        raise syscalls.Fault(fault.error, "a called program that failed") from fault
    m.left -= units
    if error:
        raise syscalls.Fault(error, "a called program that returned an error")

    # The caller sees what the callee did.
    for key, at in lengths.items():
        head, data, first = caller.accounts[key]
        after = bank.held(work, key)
        if key in writable:
            head[1][-48:-8] = address_bytes(after.owner) + struct.pack("<Q", after.lamports)
            if len(after.data) > first + SPARE:
                raise syscalls.Fault("InvalidRealloc", "an account that became too long")
            if int.from_bytes(m.read(at, 8), "little") != len(after.data):
                m.write(at, struct.pack("<Q", len(after.data)))
                head[1][-8:] = struct.pack("<Q", len(after.data))
        if key in stale:
            data[1][:] = after.data
            data[1].error = bank.refusal(caller, key)
            data[2] = None if data[1].error else key
    return 0


syscalls.RUN.update({syscalls.identifier(name): run for name, run in {
    "sol_create_program_address": create_address, "sol_try_find_program_address": find_address,
    "sol_invoke_signed_c": lambda m: invoke(m, "c"), "sol_invoke_signed_rust": lambda m: invoke(m, "rust")}.items()})
