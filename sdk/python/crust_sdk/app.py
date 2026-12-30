"""Talk to a compiled program through its IDL: make instructions, read accounts, explain errors.

Standard library only. Addresses are base58 strings, u64 values are ints.
"""
from __future__ import annotations

from dataclasses import dataclass
import hashlib
import struct

_ALPHABET = "123456789ABCDEFGHJKLMNPQRSTUVWXYZabcdefghijkmnopqrstuvwxyz"
_B58_VAL = {c: i for i, c in enumerate(_ALPHABET)}
_B58_BASE5 = 58 ** 5
SYSTEM_PROGRAM = "1" * 32
TOKEN_PROGRAM = "TokenkegQfeZyiNwAJbNbGKPFXCWuBvf9Ss623VQ5DA"
_SIZE = {"u64": 8, "pubkey": 32}
_RUNTIME = {1: "an account is wrong: owner, type, signature, not writable, or a different token",
            2: "arithmetic failed, or trap or assert stopped it",
            3: "no instruction matches the accounts and data sent, or one account was given twice", 4: "not enough SOL or tokens to send"}

_ED25519_P = 2**255 - 19
_ED25519_D = -121665 * pow(121666, -1, _ED25519_P) % _ED25519_P
_ED25519_EXP = (_ED25519_P - 1) // 2
_PDA_MARKER = b"ProgramDerivedAddress"
_PDA_CACHE_MAX = 4096
_PACK_U64_INTO = struct.Struct("<Q").pack_into
_UNPACK_U64_FROM = struct.Struct("<Q").unpack_from
_PACK_CREATE = struct.Struct("<IQQ").pack


def address(raw: bytes) -> str:
    """32 bytes as base58."""
    if len(raw) != 32:
        raise ValueError(f"an address has 32 bytes, not {len(raw)}")
    number = int.from_bytes(raw, "big")
    if not number:
        return SYSTEM_PROGRAM
    digits: list[str] = []
    alpha = _ALPHABET
    base5 = _B58_BASE5
    while number >= base5:
        number, rem = divmod(number, base5)
        for _ in range(5):
            rem, d = divmod(rem, 58)
            digits.append(alpha[d])
    while number:
        number, d = divmod(number, 58)
        digits.append(alpha[d])
    zeros = 32 - ((int.from_bytes(raw, "big").bit_length() + 7) >> 3)
    if zeros:
        return "1" * zeros + "".join(reversed(digits))
    return "".join(reversed(digits))


def address_bytes(text: str) -> bytes:
    """A base58 address as 32 bytes. Refuses anything that is not one."""
    if not isinstance(text, str) or not 32 <= len(text) <= 44:
        raise ValueError(f"not a Solana address: {text!r}")
    b58 = _B58_VAL
    number = 0
    leading_ones = 0
    in_leading = True
    try:
        for c in text:
            d = b58[c]
            if in_leading:
                if d == 0:
                    leading_ones += 1
                else:
                    in_leading = False
            number = number * 58 + d
    except KeyError:
        raise ValueError(f"not a Solana address: {text!r}") from None
    if number >> 256:
        raise ValueError(f"not a Solana address: {text!r}")
    raw = number.to_bytes(32, "big")
    # Canonical 32-byte base58 check: leading '1's must match leading 0x00 bytes exactly.
    zero_bytes = 32 if number == 0 else 32 - ((number.bit_length() + 7) >> 3)
    if leading_ones != zero_bytes:
        raise ValueError(f"not a Solana address: {text!r}")
    return raw


@dataclass(frozen=True)
class AccountMeta:
    address: str
    signer: bool
    writable: bool


@dataclass(frozen=True)
class Instruction:
    """Unsigned. Hand it to your wallet or client library."""
    program_id: str
    accounts: tuple[AccountMeta, ...]
    data: bytes


class App:
    """One program at one address."""

    def __init__(self, idl: dict, program_id: str):
        self._program_bytes = address_bytes(program_id)
        self.idl, self.program_id = idl, program_id
        self._instructions = {i["name"]: i for i in idl["instructions"]}
        self._tags = {a["name"]: bytes(a["discriminator"]) for a in idl["accounts"]}
        self._fields = {t["name"]: tuple((f["name"], f["type"]) for f in t["type"]["fields"]) for t in idl["types"]}
        self._errors = {e["code"]: e["msg"] for e in idl["errors"]}
        self._pda_cache: dict[str, str] = {}
        self._spaces = {
            name: len(self._tags[name]) + sum(_SIZE[t] for _, t in fields)
            for name, fields in self._fields.items()
            if name in self._tags
        }
        self._reserves = {name: (128 + sp) * 6960 for name, sp in self._spaces.items()}
        self._ins_plans = {}
        for ins in idl["instructions"]:
            disc = bytes(ins["discriminator"])
            acct_plan = tuple(
                (
                    a["name"],
                    a.get("address"),
                    a["pda"]["seeds"][0]["path"] if "pda" in a else None,
                    bool(a.get("signer", False)),
                    bool(a.get("writable", False)),
                )
                for a in ins["accounts"]
            )
            arg_plan = tuple((a["name"], a["type"]) for a in ins["args"])
            arg_names = frozenset(a["name"] for a in ins["args"])
            data_len = len(disc) + sum(_SIZE.get(t, 0) for _, t in arg_plan)
            all_known_types = all(t in _SIZE for _, t in arg_plan)
            self._ins_plans[ins["name"]] = (disc, acct_plan, arg_plan, arg_names, data_len, all_known_types)

    def instruction(self, name: str, accounts: dict[str, str], args: dict | None = None) -> Instruction:
        """Fixed programs and the vault authority are filled in. Everything else must be given, and nothing extra."""
        plan = self._ins_plans.get(name)
        if plan is None:
            _find(self._instructions, name, "instruction")
        disc, acct_plan, arg_plan, arg_names, data_len, all_known_types = plan
        args = args or {}
        given = dict(accounts)
        metas = []
        for a_name, fixed_addr, pda_holder, signer, writable in acct_plan:
            if fixed_addr is not None:
                key = given.pop(a_name, fixed_addr)
                if key != fixed_addr:
                    raise ValueError(f"{name}: {a_name} is always {fixed_addr}")
            elif pda_holder is not None:
                if pda_holder not in accounts:
                    raise ValueError(f"{name}: missing account {pda_holder}")
                key = self.authority(accounts[pda_holder])
                if given.pop(a_name, key) != key:
                    raise ValueError(f"{name}: {a_name} must be {key}")
            elif a_name in given:
                key = given.pop(a_name)
                address_bytes(key)
            else:
                raise ValueError(f"{name}: missing account {a_name}")
            metas.append(AccountMeta(key, signer, writable))
        if given:
            raise ValueError(f"{name}: unknown account {', '.join(given)}")
        if len(args) != len(arg_names) or not arg_names.issuperset(args):
            extra = set(args) - arg_names
            if extra:
                raise ValueError(f"{name}: unknown value {', '.join(sorted(extra))}")
        if all_known_types:
            buf = bytearray(data_len)
            disc_len = len(disc)
            buf[:disc_len] = disc
            at = disc_len
            for a_name, a_type in arg_plan:
                if a_name not in args:
                    raise ValueError(f"{name}: missing value {a_name}")
                val = args[a_name]
                if a_type == "u64":
                    if type(val) is not int or not 0 <= val < 1 << 64:
                        raise ValueError(f"{a_name} must be a whole number from 0 to 2^64 - 1")
                    _PACK_U64_INTO(buf, at, val)
                    at += 8
                else:
                    buf[at:at + 32] = address_bytes(val)
                    at += 32
            data = bytes(buf)
        else:
            chunks = [disc]
            for a_name, a_type in arg_plan:
                if a_name not in args:
                    raise ValueError(f"{name}: missing value {a_name}")
                chunks.append(_encode(a_name, a_type, args[a_name]))
            data = b"".join(chunks)
        return Instruction(self.program_id, tuple(metas), data)

    def space(self, account: str) -> int:
        """Bytes to allocate for a new account of this type."""
        sp = self._spaces.get(account)
        if sp is not None:
            return sp
        return len(self._tags[account]) + sum(_SIZE[t] for _, t in _find(self._fields, account, "account type"))

    def reserve(self, account: str) -> int:
        """Lamports a program account always keeps, so Solana does not delete it."""
        res = self._reserves.get(account)
        if res is not None:
            return res
        return (128 + self.space(account)) * 6960

    def create(self, account: str, new: str, payer: str) -> Instruction:
        """Solana's create-account instruction. Send it in the same transaction as the ``new`` instruction."""
        data = _PACK_CREATE(0, self.reserve(account), self.space(account)) + self._program_bytes
        return Instruction(SYSTEM_PROGRAM, (AccountMeta(payer, True, True), AccountMeta(new, True, True)), data)

    def authority(self, holder: str) -> str:
        """The address that owns the token vaults of ``holder``. Only the program can approve its transfers."""
        cached = self._pda_cache.get(holder)
        if cached is not None:
            return cached
        holder_bytes = address_bytes(holder)
        prog_bytes = self._program_bytes
        p = _ED25519_P
        d = _ED25519_D
        exp = _ED25519_EXP
        mask = (1 << 255) - 1
        suffix = prog_bytes + _PDA_MARKER
        sha = hashlib.sha256
        for bump in range(255, -1, -1):
            raw = sha(holder_bytes + bytes((bump,)) + suffix).digest()
            y = int.from_bytes(raw, "little") & mask
            yy = (y * y) % p
            square = ((yy - 1) * pow(d * yy + 1, -1, p)) % p
            if square and pow(square, exp, p) != 1:     # not a point on the curve, so nobody has its key
                out = address(raw)
                if len(self._pda_cache) >= _PDA_CACHE_MAX:
                    self._pda_cache.clear()
                self._pda_cache[holder] = out
                return out
        raise ValueError("no derived address")

    def decode(self, account: str, data: bytes) -> dict:
        """Read an account's fields. Check that the account belongs to ``program_id`` before you trust them."""
        fields = self._fields.get(account)
        if fields is None:
            _find(self._fields, account, "account type")
        tag = self._tags[account]
        tag_len = len(tag)
        if len(data) != self._spaces[account] or data[:tag_len] != tag:
            if len(data) != self._spaces[account] or bytes(data[:tag_len]) != tag:
                raise ValueError(f"these bytes are not a {account} account")
        out = {}
        at = tag_len
        mv = memoryview(data)
        for name, typ in fields:
            if typ == "u64":
                out[name] = _UNPACK_U64_FROM(mv, at)[0]
                at += 8
            else:
                out[name] = address(bytes(mv[at:at + 32]))
                at += 32
        return out

    def explain(self, code: int) -> str:
        """What an error code from this program means."""
        msg = self._errors.get(code)
        if msg is not None:
            return msg
        return _RUNTIME.get(code, f"unknown error {code}")


def _find(table, name, what):
    if name not in table:
        raise ValueError(f"unknown {what} {name!r}. There is: {', '.join(table)}")
    return table[name]


def _encode(name, typ, value) -> bytes:
    if typ == "u64":
        if type(value) is not int or not 0 <= value < 1 << 64:
            raise ValueError(f"{name} must be a whole number from 0 to 2^64 - 1")
        return value.to_bytes(8, "little")
    if typ == "pubkey":
        return address_bytes(value)
    raise ValueError(f"{name}: unsupported type {typ}")
