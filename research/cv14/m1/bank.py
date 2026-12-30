"""crust/local-bank/v1: a small local transaction engine with complete account state.

It computes its own answer and never asks a reference. It covers legacy transactions made of System
Program transfers and account creations. Anything else raises Unsupported, and a field that a capture
did not record raises NotObserved. It is not a validator, and its state digest is not a bank hash.
See README.md for the support matrix.
"""
from dataclasses import dataclass, replace
import hashlib
from pathlib import Path
import struct

from compiler.codegen_py import generate_python
from compiler.parser import parse_source
from compiler.typecheck import check_module
from crust_sdk.app import SYSTEM_PROGRAM, Instruction, address, address_bytes

SCHEMA = "crust/local-bank/v1"
RULES = Path(__file__).resolve().parent / "rules.crust"
FIELDS = ("lamports", "data", "owner", "executable")
MAX_DATA = 10 * 1024 * 1024
SYSTEM_UNITS = 150
PACKET = 1232           # bytes in a serialized transaction


class Unsupported(Exception):
    """Outside the interface. This is never reported as a successful or a failed transaction."""


class NotObserved(Exception):
    """The input leaves out a field that the calculation needs."""


@dataclass(frozen=True)
class Account:
    """``None`` means the source did not record this field."""
    lamports: int | None
    data: bytes | None = b""
    owner: str | None = SYSTEM_PROGRAM
    executable: bool | None = False

    def missing(self):
        return [f for f in FIELDS if getattr(self, f) is None]


ABSENT = Account(0)


@dataclass(frozen=True)
class Config:
    """Read from the reference or a capture, and recorded with every result."""
    lamports_per_signature: int
    rent_per_byte: int


@dataclass(frozen=True)
class Transaction:
    """Unsigned. ``signer`` in an account list means "taken as having signed"; nothing is verified."""
    payer: str
    instructions: tuple[Instruction, ...]


@dataclass(frozen=True)
class Outcome:
    status: str                 #: "processed", "failed" (the fee is kept) or "rejected" (nothing changes)
    error: str | None
    fee: int
    units: int


def _rules():
    module = parse_source(RULES.read_text(encoding="utf-8"))
    space = {}
    exec(generate_python(module, check_module(module)), space)     # our own generated code
    return space


_RULE = _rules()


class _Failed(Exception):
    pass


class Bank:
    # Later milestones change these three, _run, _before and _rent_ok.
    schema = SCHEMA
    no_payer = "AccountNotFound"
    programs = frozenset({SYSTEM_PROGRAM})

    def __init__(self, accounts: dict[str, Account], config: Config):
        for key, account in accounts.items():
            address_bytes(key)
            if account.missing():
                raise NotObserved(f"{key}: {', '.join(account.missing())}")
            address_bytes(account.owner)
            if type(account.lamports) is not int or not 0 <= account.lamports < 1 << 64:
                raise ValueError(f"{key}: lamports must be a u64")
        self.config = config
        self.accounts = {k: a for k, a in accounts.items() if a != ABSENT}

    def get(self, key: str) -> Account:
        return self.accounts.get(key, ABSENT)

    def digest(self) -> str:
        """Binds the whole state of this bank. Not a Solana bank hash."""
        out = hashlib.sha256(self.schema.encode() + struct.pack("<QQ", self.config.lamports_per_signature, self.config.rent_per_byte))
        for key, a in sorted((address_bytes(k), a) for k, a in self.accounts.items()):
            out.update(key + struct.pack("<QQ?", a.lamports, len(a.data), a.executable) + address_bytes(a.owner) + a.data)
        return out.hexdigest()

    def snapshot(self) -> dict:
        """The complete state as JSON. ``restore`` refuses it if the digest no longer matches."""
        return {"schema": self.schema, "config": vars(self.config).copy(), "state_sha256": self.digest(), "accounts": {
            k: {"lamports": str(a.lamports), "data": a.data.hex(), "owner": a.owner, "executable": a.executable}
            for k, a in sorted(self.accounts.items())}}

    @classmethod
    def restore(cls, saved: dict) -> "Bank":
        if saved.get("schema") != cls.schema:
            raise ValueError(f"not a {cls.schema} snapshot")
        bank = cls({k: Account(int(a["lamports"]), bytes.fromhex(a["data"]), a["owner"], a["executable"])
                    for k, a in saved["accounts"].items()}, Config(**saved["config"]))
        if bank.digest() != saved["state_sha256"]:
            raise ValueError("the snapshot does not match its digest")
        return bank

    # -- one transaction

    def execute(self, tx: Transaction) -> Outcome:
        signers, writable, keys = self._roles(tx)
        fee = _RULE["transaction_fee"](len(signers), self.config.lamports_per_signature)
        payer = self.get(tx.payer)
        # Admission. A refusal here changes nothing, not even the fee.
        if payer == ABSENT:
            return Outcome("rejected", self.no_payer, 0, 0)
        if payer.owner != SYSTEM_PROGRAM or payer.data:
            raise Unsupported("a fee payer that is not a plain wallet")
        if not _RULE["covers"](payer.lamports, fee):
            return Outcome("rejected", "InsufficientFundsForFee", 0, 0)
        charged = replace(payer, lamports=_RULE["debit"](payer.lamports, fee))
        if not self._rent_ok(payer, charged):
            return Outcome("rejected", "InsufficientFundsForRent(0)", 0, 0)

        base = {**self.accounts, tx.payer: charged}
        work, units, error = dict(base), 0, None
        for index, ins in enumerate(tx.instructions):
            used, failed = self._run(work, ins, signers, writable)
            units += used
            if failed:
                error = f"InstructionError({index}, {failed})"
                break
        if error is None:
            for index, key in enumerate(keys):
                if key in writable and not self._rent_ok(self._before(key, base), work.get(key, ABSENT)):
                    error = f"InsufficientFundsForRent({index})"
                    break
        final = base if error else work
        # An account without lamports does not exist after the transaction.
        self.accounts = {k: a for k, a in final.items() if a.lamports}
        return Outcome("failed" if error else "processed", error, fee, units)

    def _roles(self, tx):
        """Signers, writable accounts, and the order in which a legacy message lists the accounts."""
        address_bytes(tx.payer)
        if not tx.instructions:
            raise Unsupported("a transaction without instructions")
        flags = {tx.payer: [True, True]}
        for ins in tx.instructions:
            if ins.program_id not in self.programs:
                raise Unsupported(f"program {ins.program_id}")
            for a in ins.accounts:
                address_bytes(a.address)
                seen = flags.setdefault(a.address, [False, False])
                seen[0] |= a.signer
                seen[1] |= a.writable
        if self.programs & flags.keys():
            raise Unsupported("a program as an instruction account")
        size = 1 + 64 * sum(f[0] for f in flags.values()) + 3 + 1 + 32 * (len(flags) + len({i.program_id for i in tx.instructions})) + 32 + 1 + sum(
            3 + len(i.accounts) + len(i.data) for i in tx.instructions)
        if size > PACKET:
            raise Unsupported(f"a transaction of more than {PACKET} bytes")
        for key in flags:
            if self.get(key).executable:
                raise Unsupported(f"executable account {key}")
        order = sorted((k for k in flags if k != tx.payer), key=lambda k: (not flags[k][0], not flags[k][1], address_bytes(k)))
        return ({k for k, f in flags.items() if f[0]}, {k for k, f in flags.items() if f[1]}, [tx.payer, *order])

    def _run(self, work, ins, signers, writable) -> tuple[int, str | None]:
        """One instruction, changing ``work``. Its units, and its error if it fails."""
        try:
            self._system(work, ins, signers, writable)
        except _Failed as failed:
            return SYSTEM_UNITS, str(failed)
        return SYSTEM_UNITS, None

    def _before(self, key, charged):
        """What the rent rule compares with. The payer counts with its balance from before the fee."""
        return self.get(key)

    def _rent_ok(self, before: Account, after: Account) -> bool:
        """An account may not end between zero and its rent-exempt minimum, unless it only shrank there."""
        def paying(a):
            return bool(a.lamports) and not _RULE["covers"](a.lamports, _RULE["exempt_minimum"](len(a.data), self.config.rent_per_byte))
        return not paying(after) or (paying(before) and len(before.data) == len(after.data) and after.lamports <= before.lamports)

    # -- the System Program

    def _system(self, work, ins, signers, writable):
        kind = struct.unpack_from("<I", ins.data)[0] if len(ins.data) >= 4 else None
        size = {0: 52, 2: 12}.get(kind)
        if size is None or len(ins.data) != size or len(ins.accounts) != 2:
            raise Unsupported("this System Program instruction")
        source, target = (a.address for a in ins.accounts)
        if source not in writable or target not in writable:
            raise Unsupported("a read-only account in a transfer")
        lamports = struct.unpack_from("<Q", ins.data, 4)[0]
        if kind == 0:
            space, owner = struct.unpack_from("<Q", ins.data, 12)[0], ins.data[20:]
            if source == target:
                raise Unsupported("creating an account from itself")
            self._create(work, target, space, owner, signers)
        if source not in signers:
            raise _Failed("MissingRequiredSignature")
        payer = work.get(source, ABSENT)
        if payer.data or payer.owner != SYSTEM_PROGRAM:
            raise Unsupported("sending from an account that is not a plain wallet")
        if not _RULE["covers"](payer.lamports, lamports):
            raise _Failed("Custom(1)")
        work[source] = replace(payer, lamports=_RULE["debit"](payer.lamports, lamports))
        receiver = work.get(target, ABSENT)
        work[target] = replace(receiver, lamports=_RULE["credit"](receiver.lamports, lamports))

    def _create(self, work, target, space, owner, signers):
        account = work.get(target, ABSENT)
        if account.lamports:
            raise _Failed("Custom(0)")
        if target not in signers:
            raise _Failed("MissingRequiredSignature")
        if account.data or account.owner != SYSTEM_PROGRAM:
            raise _Failed("Custom(0)")
        if space > MAX_DATA:
            raise _Failed("Custom(3)")
        work[target] = replace(account, data=bytes(space), owner=address(owner))


def describe(outcome: Outcome) -> dict:
    return {"status": outcome.status, "error": outcome.error, "fee": outcome.fee, "units": outcome.units}
