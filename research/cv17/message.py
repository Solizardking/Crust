"""Reads a signed Solana transaction from its bytes, and works out its fee. Legacy, version 0 and version 1 messages."""
from dataclasses import dataclass
import struct

from crust_sdk.app import SYSTEM_PROGRAM, address

BUDGET = "ComputeBudget111111111111111111111111111111"
SIGNATURE_CHECKS = {"Ed25519SigVerify111111111111111111111111111", "KeccakSecp256k11111111111111111111111111111", "Secp256r1SigVerify1111111111111111111111111"}
LOADERS = {"BPFLoader1111111111111111111111111111111111", "BPFLoader2111111111111111111111111111111111", "BPFLoaderUpgradeab1e11111111111111111111111"}
VOTE = "Vote111111111111111111111111111111111111111"
BUILT_IN = {SYSTEM_PROGRAM, BUDGET, VOTE, *LOADERS}         # these add 3,000 units to the usual limit, every other program 200,000
PER_SIGNATURE, MOST_UNITS = 5000, 1_400_000


class Unreadable(Exception):
    """Not a transaction that this module knows. It is counted, never skipped."""


@dataclass(frozen=True)
class Instruction:
    program: int
    accounts: tuple[int, ...]
    data: bytes


@dataclass(frozen=True)
class Transaction:
    version: str
    signers: int
    readonly_signers: int
    readonly_others: int
    keys: tuple[str, ...]               #: the accounts that the message names itself
    instructions: tuple[Instruction, ...]
    tables: int                         #: accounts that lookup tables add
    config: dict                        #: version 1 only: the limits and the priority fee stand in the message

    def writable(self, n):
        return n < self.signers - self.readonly_signers if n < self.signers else n < len(self.keys) - self.readonly_others

    def programs(self):
        return [self.keys[i.program] for i in self.instructions]


class _Reader:
    def __init__(self, raw):
        self.raw, self.at = raw, 0

    def take(self, n):
        if self.at + n > len(self.raw):
            raise Unreadable("ends too early")
        self.at += n
        return self.raw[self.at - n:self.at]

    def byte(self):
        return self.take(1)[0]

    def length(self):
        value = 0
        for shift in (0, 7, 14):
            b = self.byte()
            value |= (b & 127) << shift
            if not b & 128:
                if value > 65535 or shift and not b:
                    break
                return value
        raise Unreadable("a wrong length")


def parse(raw):
    if not raw:
        raise Unreadable("no bytes")
    tx = _newer(raw) if raw[0] == 129 else _older(raw)
    count = len(tx.keys) + tx.tables
    if not 0 < tx.signers <= len(tx.keys) or tx.readonly_signers >= tx.signers or tx.signers + tx.readonly_others > len(tx.keys):
        raise Unreadable("numbers of accounts that do not fit")
    if any(not 0 < i.program < len(tx.keys) or any(a >= count for a in i.accounts) for i in tx.instructions):
        raise Unreadable("an account that is not there")
    return tx


def _older(raw):
    r = _Reader(raw)
    signatures = r.length()
    r.take(64 * signatures)
    version, signers = "legacy", r.byte()
    if signers & 128:
        if signers != 128:
            raise Unreadable("another version")
        version, signers = "0", r.byte()
    readonly = r.byte(), r.byte()
    keys = tuple(address(r.take(32)) for _ in range(r.length()))
    r.take(32)
    instructions = tuple(Instruction(r.byte(), tuple(r.take(r.length())), r.take(r.length())) for _ in range(r.length()))
    tables = 0
    if version == "0":
        for _ in range(r.length()):
            r.take(32)
            for _ in range(2):
                n = r.length()
                r.take(n)
                tables += n
    if r.at != len(raw) or signatures != signers:
        raise Unreadable("bytes or signatures that do not fit")
    return Transaction(version, signers, *readonly, keys, instructions, tables, {})


def _newer(raw):
    r = _Reader(raw)
    r.byte()
    signers, *readonly = r.take(3)
    mask = struct.unpack("<I", r.take(4))[0]
    r.take(32)
    count, addresses = r.take(2)
    keys = tuple(address(r.take(32)) for _ in range(addresses))
    if mask >> 5 or mask & 3 in (1, 2):
        raise Unreadable("a setting that is not known")
    config = {name: struct.unpack(form, r.take(struct.calcsize(form)))[0]
              for bits, name, form in ((3, "priority_fee", "<Q"), (4, "units", "<I"), (8, "loaded_bytes", "<I"), (16, "heap", "<I")) if mask & bits}
    heads = [struct.unpack("<BBH", r.take(4)) for _ in range(count)]
    instructions = tuple(Instruction(program, tuple(r.take(accounts)), r.take(size)) for program, accounts, size in heads)
    r.take(64 * signers)
    if r.at != len(raw):
        raise Unreadable("bytes after the end")
    return Transaction("1", signers, *readonly, keys, instructions, 0, config)


def fee(tx):
    """The fee in lamports, from the message alone: 5,000 for each signature, and the priority fee.

    Signatures that a program of the runtime checks count too. A message with a wrong budget request never gets into a block.
    """
    signatures, limit, price = tx.signers, None, 0
    for ins in tx.instructions:
        program = tx.keys[ins.program]
        if program in SIGNATURE_CHECKS and ins.data:
            signatures += ins.data[0]
        if program == BUDGET and tx.version != "1":
            if ins.data[:1] == b"\2" and len(ins.data) >= 5:
                limit = struct.unpack_from("<I", ins.data, 1)[0]
            elif ins.data[:1] == b"\3" and len(ins.data) >= 9:
                price = struct.unpack_from("<Q", ins.data, 1)[0]
    if tx.version == "1":
        return PER_SIGNATURE * signatures + tx.config.get("priority_fee", 0)
    if limit is None:
        limit = sum(3_000 if p in BUILT_IN else 200_000 for p in tx.programs() if p not in SIGNATURE_CHECKS)
    return PER_SIGNATURE * signatures + -(-price * min(limit, MOST_UNITS) // 1_000_000)
