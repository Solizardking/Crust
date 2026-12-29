"""Compact account codec and composed Crust transition, for local fixtures only."""
from dataclasses import dataclass, replace
from pathlib import Path
from struct import Struct

from compiler import ast_nodes as A
from compiler.interp import call
from compiler.spec import check_spec, parse_spec_source
from pq_shield import HYBRID, Intent, verify_fixture

V1 = Struct("<4sB3x32s32sQQ")
HEADER = b"CTK1"
LIMIT = (1 << 64) - 1
ROOT = Path(__file__).resolve().parents[2]
SPEC = check_spec(parse_spec_source(
    (ROOT/"chains/starter/compact_token.crust").read_text(encoding="utf-8")))
RULES = A.Module(items=SPEC.helpers)


def key(raw):
    if type(raw) is not bytes or len(raw) != 32 or not any(raw):
        raise ValueError("expected nonzero 32-byte fixture identity")
    return raw


@dataclass(frozen=True)
class Account:
    mint: bytes
    owner: bytes
    balance: int
    nonce: int

    def __post_init__(self):
        key(self.mint)
        key(self.owner)
        if any(type(n) is not int or not 0 <= n <= LIMIT for n in (self.balance,self.nonce)):
            raise ValueError("expected u64 balance and nonce")

    def encode(self):
        return V1.pack(HEADER,1,self.mint,self.owner,self.balance,self.nonce)

    @classmethod
    def decode(cls, raw):
        if type(raw) is not bytes or len(raw)!=V1.size or raw[:8]!=b"CTK1\1\0\0\0":
            raise ValueError("not a canonical Compact Token v1 record")
        return cls(*V1.unpack(raw)[2:])


def transfer_intent(src_id, dst_id, source, destination, amount, epoch):
    key(src_id)
    key(dst_id)
    if type(amount) is not int or not 0 <= amount <= LIMIT:
        raise ValueError("expected u64 amount")
    # Fixed-length fields bind both accounts, mint and current sender nonce.
    # No instruction targets or Solana authorization are inferred.
    payload = (b"crust/compact-token/transfer-fixture/v1\0" + src_id + dst_id +
               source.mint + source.owner + destination.mint + destination.owner +
               amount.to_bytes(8,"little") + source.nonce.to_bytes(8,"little"))
    return Intent.from_payload(target="solana.edgenet", role="spending",
        subject=source.owner.hex(), epoch=epoch, suite=HYBRID,
        request_id=f"compact-v1:{source.nonce}", payload=payload)


def transfer_fixture(src_id, dst_id, source, destination, amount, enrollment, pq, classical):
    """Pure update only. Caller owns trusted enrollment and applies both writes atomically."""
    intent = transfer_intent(src_id,dst_id,source,destination,amount,enrollment.epoch)
    authorized = source.nonce < LIMIT and verify_fixture(enrollment,intent,pq,classical)
    permitted = call(RULES,"permits",authorized,source.mint==destination.mint,
                     src_id!=dst_id,source.balance,destination.balance,amount)
    if permitted is not True:
        return None
    debit = call(RULES,"sourceAfter",True,source.balance,amount)
    credit = call(RULES,"destAfter",True,destination.balance,amount)
    return replace(source,balance=debit,nonce=source.nonce+1), replace(destination,balance=credit)
