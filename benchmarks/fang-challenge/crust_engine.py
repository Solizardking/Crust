"""Runs the transactions of a block in the Crust bank of CV-17: the System program in Python, sBPF v3 and v0 programs in
the two Crust interpreters. No other engine runs here, and what the bank does not know stops the replay.

The bank and both interpreters are used as they are. This file only gives them real program accounts, and keeps the
results of functions without side effects: reading a program file, checking its code, and writing addresses as text.
"""
import functools
import inspect
import struct

import crust_sdk.app as app
from research.cv14.m1 import bank as base
from research.cv14.m1.bank import Account, Config, Transaction, Unsupported
from research.cv16 import bank as cv16, instructions, invoke, sbpf
from research.cv17 import message, sbpf_v0
from research.cv17.block_replay import FullReplayBank

UPGRADEABLE = invoke.UPGRADEABLE
RUN_V3 = RUN_V0 = None               #: set by ``keep_results``
RENT = "SysvarRent111111111111111111111111111111111"


def _once(function, size=None):
    return function if hasattr(function, "cache_info") else functools.lru_cache(maxsize=size)(function)


def _with_data_address(module, name, line, changed):
    """The interpreter ``name`` of ``module`` with one line changed: register 2 starts with the address of the instruction data.

    Mainnet has had this since SIMD-0321. Earlier evidence names the two files by their hash, so they stay as they are.
    """
    function = getattr(module, name)
    source = inspect.getsource(function)
    if source.count(line) != 1:
        raise AssertionError(f"{module.__name__}.{name} starts in another way now")
    space = dict(vars(module))
    exec(compile(source.replace(line, changed).replace("frame=None", "frame=None, data_at=0", 1), module.__file__, "exec"), space)
    return space[name]


def data_address(regions, accounts, size):
    """Where the instruction data starts in ``sbpf.program_input``. Behind it stand the program's address, zeros and the place of each account."""
    start, last, _ = regions[-1]
    return start + len(last) - 8 * accounts - -size % 8 - 32 - size


def keep_results():
    """The same functions, but each input is worked out once."""
    as_text, address_bytes = _once(app.address), _once(app.address_bytes)
    def address(raw):
        return as_text(bytes(raw))
    address.cache_info = as_text.cache_info
    for place in (app, base, cv16, invoke, sbpf, message):
        for name, new in (("address", address), ("address_bytes", address_bytes)):
            if hasattr(place, name):
                setattr(place, name, new)
    sbpf.load, instructions.refusal = _once(sbpf.load), _once(instructions.refusal)
    if not hasattr(sbpf_v0.load_v0, "cache_info"):
        sbpf_v0.load_v0 = _load_v0(sbpf_v0.load_v0)


    global RUN_V3, RUN_V0
    RUN_V3 = _with_data_address(sbpf, "run", "reg[1], reg[10], units, frames = INPUT, STACK + FRAME, 0, []",
                                "reg[1], reg[2], reg[10], units, frames = INPUT, data_at, STACK + FRAME, 0, []")
    RUN_V0 = _with_data_address(sbpf_v0, "run_v0", "reg[1], reg[10] = INPUT, STACK + FRAME",
                                "reg[1], reg[2], reg[10] = INPUT, data_at, STACK + FRAME")


def _load_v0(load):
    kept = {}

    def once(elf, syscall_table=None):
        if elf not in kept:
            machine = struct.unpack_from("<H", elf, 18)[0]
            if machine not in (247, 263):                   # both names of the machine that the loader of Agave takes
                raise Unsupported("a file for another machine")
            image, *rest = load(elf[:18] + b"\xf7\0" + elf[20:], syscall_table=syscall_table)
            kept[elf] = (image[:18] + elf[18:20] + image[20:], *rest)
        return kept[elf]
    once.cache_info = lambda: len(kept)
    return once


def program_file(state, key):
    """The code of a deployed program: its account names another one, which holds the file behind 45 bytes."""
    program = state[key]
    if program.owner != UPGRADEABLE or not program.executable or len(program.data) != 36 or program.data[:4] != b"\2\0\0\0":
        raise Unsupported("a program of another loader")
    held = state[app.address(program.data[4:])]
    if held.owner != UPGRADEABLE or held.data[:4] != b"\3\0\0\0":
        raise Unsupported("a program without its data")
    return held.data[45:]


class ReplayBank(FullReplayBank):
    schema = "crust/fang-replay-bank/v1"

    def __init__(self, state, programs):
        files = {key: program_file(state, key) for key in programs}
        old = {k: f for k, f in files.items() if struct.unpack_from("<I", f, 48)[0] == 0}
        per_byte = struct.unpack_from("<Q", state[RENT].data)[0] * int(struct.unpack_from("<d", state[RENT].data, 8)[0])
        super().__init__({}, Config(5000, per_byte), {k: f for k, f in files.items() if k not in old}, v0_programs=old)
        self.real = {key: state[key] for key in programs}

    def held(self, work, key):
        return self.real[key] if key in self.real else super().held(work, key)

    def one(self, work, ins, signers, writable, left, above=None):
        """As in the banks below it, but register 2 holds the address of the instruction data, as on mainnet since SIMD-0321."""
        old = ins.program_id in self.v0_files
        if not old and ins.program_id not in self.files:
            return super().one(work, ins, signers, writable, left, above)
        regions = sbpf.program_input([(a.address, self.held(work, a.address), a.address in signers, a.address in writable)
                                      for a in ins.accounts], ins.data, ins.program_id)
        frame = invoke.Frame(self, work, ins, signers, writable, regions, above)
        at = data_address(regions, len(ins.accounts), len(ins.data))
        if old:
            result, units = RUN_V0(self.v0_files[ins.program_id], regions, left, self, frame, data_at=at, syscall_table=self._cv17_syscall_table)
        else:
            result, units = RUN_V3(self.files[ins.program_id], regions, left, self, frame, data_at=at)
        if result >> 32:
            raise Unsupported("a return value of more than 32 bits")
        return units, f"Custom({result})" if result else self._keep(frame)


def convert(tx):
    """A parsed message as the bank takes it."""
    return Transaction(tx.keys[0], tuple(app.Instruction(tx.keys[i.program], tuple(
        app.AccountMeta(tx.keys[a], a < tx.signers, tx.writable(a)) for a in i.accounts), i.data) for i in tx.instructions))


def run(bank, state, tx):
    """One transaction on ``state``, which it changes. Returns the outcome."""
    named = [k for k in tx.keys if k not in bank.programs]
    bank.accounts = {k: state[k] for k in named if k in state}
    outcome = bank.execute(convert(tx))
    after = bank.accounts
    for n, key in enumerate(tx.keys):
        if key in bank.programs:
            continue
        new = after.get(key)
        if new is not state.get(key):
            if not tx.writable(n):
                raise Unsupported("a change of a read-only account")
            if new is None:
                del state[key]
            else:
                state[key] = new
    return outcome
