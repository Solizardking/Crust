"""crust/local-bank/v4: the M3 bank with consecutive blocks.

It adds what a block needs: recent blockhashes, repeated transactions, and the fee for the leader.
Signatures are not checked. A transaction's signers are taken as given, as in M1.
"""
import functools
import hashlib
import struct

from crust_sdk.app import address_bytes as decode
from research.cv14.m1.bank import ABSENT, SYSTEM_PROGRAM, Account, Config, Outcome, Transaction, Unsupported
from research.cv14.m3 import bank as m3

SCHEMA = "crust/local-bank/v4"
MAX_AGE = 150           # a transaction may use the newest blockhash or one of the 150 before it
address_bytes = functools.cache(decode)


def message(bank, tx: Transaction, blockhash: bytes) -> bytes:
    """The legacy message that signers would sign. Its hash identifies the transaction."""
    signers, writable, keys = bank._roles(tx)
    keys = [*keys, *{i.program_id for i in tx.instructions}]
    keys[1:] = sorted(keys[1:], key=lambda k: (k not in signers, k not in writable, address_bytes(k)))
    at = {k: n for n, k in enumerate(keys)}
    if len(keys) > 127 or any(len(i.accounts) > 127 for i in tx.instructions) or len(tx.instructions) > 127:
        raise Unsupported("a list of more than 127 items")

    def length(n):
        return bytes([n]) if n < 128 else bytes([n & 127 | 128, n >> 7])       # up to 16,383
    out = bytes([len(signers), len(signers - writable), len(set(keys) - signers - writable), len(keys)])
    out += b"".join(map(address_bytes, keys)) + blockhash + bytes([len(tx.instructions)])
    for i in tx.instructions:
        out += bytes([at[i.program_id], len(i.accounts), *(at[a.address] for a in i.accounts)]) + length(len(i.data)) + i.data
    return out


class Chain:
    """One line of blocks. ``leader`` gets half of each block's fees, and the other half is burned."""

    def __init__(self, accounts, config: Config, programs, leader: str, first_blockhash: bytes):
        self.bank = m3.Bank(accounts, config, programs)
        self.fixed = m3.Bank({}, config, programs).digest()
        self.leader, self.height, self.fees = leader, 0, 0
        self.hashes = [first_blockhash]
        self.seen: dict[bytes, bytes] = {}      # message hash: its blockhash

    def execute(self, tx: Transaction, blockhash: bytes) -> Outcome:
        name = hashlib.sha256(message(self.bank, tx, blockhash)).digest()
        if blockhash not in self.hashes:
            return Outcome("rejected", "BlockhashNotFound", 0, 0)
        if name in self.seen:
            return Outcome("rejected", "AlreadyProcessed", 0, 0)
        outcome = self.bank.execute(tx)
        if outcome.status == "rejected":
            # The payer cannot pay. A leader leaves such a transaction out, but a block that has it is valid (SIMD-0290):
            # it changes nothing, costs nothing, and counts with all the units that it could have used.
            units = sum(3_000 if i.program_id == SYSTEM_PROGRAM else 200_000 for i in tx.instructions)
            outcome = Outcome("failed", outcome.error, 0, min(units, 1_400_000))
        self.seen[name] = blockhash
        self.fees += outcome.fee
        return outcome

    def end_block(self, blockhash: bytes) -> str:
        """Pay the leader, add the block's hash, and return the digest of the state."""
        if len(blockhash) != 32 or blockhash in self.hashes:
            raise ValueError("a block needs a new 32-byte hash")
        reward = self.fees - self.fees // 2
        if reward:
            leader = self.bank.get(self.leader)
            after = Account(leader.lamports + reward, leader.data, leader.owner, leader.executable)
            if leader == ABSENT or leader.data or leader.owner != ABSENT.owner or not self.bank._rent_ok(leader, after):
                raise Unsupported("a leader that is not a wallet with enough lamports")
            self.bank.accounts[self.leader] = after
        self.height, self.fees = self.height + 1, 0
        self.hashes = [*self.hashes, blockhash][-(MAX_AGE + 1):]
        self.seen = {k: h for k, h in self.seen.items() if h in self.hashes}
        return self.digest()

    def digest(self) -> str:
        """Binds accounts, programs and block history. Not a Solana bank hash."""
        out = hashlib.sha256(SCHEMA.encode() + bytes.fromhex(self.fixed) + address_bytes(self.leader))
        for key, a in sorted(self.bank.accounts.items(), key=lambda item: address_bytes(item[0])):
            out.update(address_bytes(key) + struct.pack("<Q?", a.lamports, a.executable) + address_bytes(a.owner) + struct.pack("<Q", len(a.data)) + a.data)
        out.update(struct.pack("<IQQII", len(self.bank.accounts), self.height, self.fees, len(self.hashes), len(self.seen)))
        for part in (*self.hashes, *(k + h for k, h in sorted(self.seen.items()))):
            out.update(part)
        return out.hexdigest()

    def snapshot(self) -> dict:
        if self.fees:
            raise ValueError("a snapshot is only possible between blocks")
        return {"schema": SCHEMA, "bank": self.bank.snapshot(), "leader": self.leader, "height": self.height,
                "hashes": [h.hex() for h in self.hashes], "seen": {k.hex(): h.hex() for k, h in sorted(self.seen.items())},
                "state_sha256": self.digest()}

    @classmethod
    def restore(cls, saved: dict) -> "Chain":
        if saved.get("schema") != SCHEMA:
            raise ValueError(f"not a {SCHEMA} snapshot")
        chain = cls.__new__(cls)
        chain.bank, chain.leader, chain.height, chain.fees = m3.Bank.restore(saved["bank"]), saved["leader"], saved["height"], 0
        chain.fixed = m3.Bank({}, chain.bank.config, chain.bank.files).digest()
        chain.hashes = [bytes.fromhex(h) for h in saved["hashes"]]
        chain.seen = {bytes.fromhex(k): bytes.fromhex(h) for k, h in saved["seen"].items()}
        if chain.digest() != saved["state_sha256"]:
            raise ValueError("the snapshot does not match its digest")
        return chain
