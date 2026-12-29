"""Crust Token: local, synthetic balance-cell transition preview.

No Solana account access, transaction building, token issuance, custody,
networking, signing, or persistent ledger. Immutable inputs; the caller
must apply both returned cells atomically against the same trusted snapshot.
"""
from dataclasses import dataclass, replace
from functools import lru_cache
from hashlib import sha256
from pathlib import Path
from struct import Struct
import json

from compiler import interp
import pq_shield

MAX = (1 << 64) - 1
CLASSICAL, HYBRID = 0, 1
CELL = Struct("<4sB3s32s32sQQQ")
REQUEST = Struct("<4sB3s32s32s32s32sQQQ")
MAGIC = b"CTC1"
REQUEST_MAGIC = b"CTR1"
CLASSICAL_DOMAIN = b"crust/token/fixture/ed25519/v1\x00"
TARGET = "solana.edgenet"


def _bytes32(value):
    return type(value) is bytes and len(value) == 32


def _u64(value):
    return type(value) is int and 0 <= value <= MAX


def _mode(value):
    return type(value) is int and value in (CLASSICAL, HYBRID)


@dataclass(frozen=True)
class Cell:
    """96-byte profile; authority is the pinned Ed25519 public key."""
    mint: bytes
    authority: bytes
    balance: int
    nonce: int
    epoch: int
    mode: int

    def __post_init__(self):
        if not (_bytes32(self.mint) and _bytes32(self.authority)
                and all(_u64(n) for n in (self.balance, self.nonce, self.epoch))
                and self.epoch > 0 and _mode(self.mode)):
            raise ValueError("invalid token cell")

    def encode(self):
        return CELL.pack(MAGIC, self.mode, b"\0"*3, self.mint,
                         self.authority, self.balance, self.nonce, self.epoch)

    @classmethod
    def decode(cls, raw):
        if type(raw) is not bytes or len(raw) != CELL.size:
            raise ValueError("wrong cell size")
        magic, mode, reserved, mint, authority, balance, nonce, epoch = CELL.unpack(raw)
        if magic != MAGIC or reserved != b"\0"*3:
            raise ValueError("unsupported cell header")
        return cls(mint, authority, balance, nonce, epoch, mode)


@dataclass(frozen=True)
class Transfer:
    """Canonical fixture intent. Realm is a trusted unique fixture-ledger ID."""
    realm: bytes
    source: bytes
    destination: bytes
    mint: bytes
    amount: int
    nonce: int
    epoch: int
    mode: int

    def __post_init__(self):
        if not (all(_bytes32(v) for v in (self.realm, self.source,
                                         self.destination, self.mint))
                and all(_u64(n) for n in (self.amount, self.nonce, self.epoch))
                and self.epoch > 0 and _mode(self.mode)):
            raise ValueError("invalid transfer")

    def encode(self):
        return REQUEST.pack(REQUEST_MAGIC, self.mode, b"\0"*3, self.realm,
                            self.source, self.destination, self.mint,
                            self.amount, self.nonce, self.epoch)

    @classmethod
    def decode(cls, raw):
        if type(raw) is not bytes or len(raw) != REQUEST.size:
            raise ValueError("wrong request size")
        magic, mode, reserved, realm, source, dest, mint, amount, nonce, epoch = REQUEST.unpack(raw)
        if magic != REQUEST_MAGIC or reserved != b"\0"*3:
            raise ValueError("unsupported request header")
        return cls(realm, source, dest, mint, amount, nonce, epoch, mode)


def classical_message(request):
    if type(request) is not Transfer or request.mode != CLASSICAL:
        raise ValueError("classical fixture request required")
    return CLASSICAL_DOMAIN + request.encode()


def hybrid_intent(request, source):
    if (type(request) is not Transfer or type(source) is not Cell
            or request.mode != HYBRID or source.mode != HYBRID
            or request.epoch != source.epoch):
        raise ValueError("hybrid fixture request required")
    payload = request.encode()
    return pq_shield.Intent.from_payload(
        target=TARGET, role="spending", subject="ct:" + source.authority.hex(),
        epoch=source.epoch, suite=pq_shield.HYBRID,
        request_id="ct:" + sha256(payload).hexdigest(), payload=payload)


def _verify(request, source, classical_signature, pq_signature, enrollment):
    # No caller-supplied "verified" boolean or downgrade path.
    if type(classical_signature) is not bytes or len(classical_signature) != 64:
        return False
    try:
        if source.mode == CLASSICAL:
            if pq_signature is not None or enrollment is not None:
                return False
            from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PublicKey
            Ed25519PublicKey.from_public_bytes(source.authority).verify(
                classical_signature, classical_message(request))
            return True
        if (type(enrollment) is not pq_shield.Enrollment
                or enrollment.classical_public_key != source.authority
                or enrollment.suite != pq_shield.HYBRID):
            return False
        return pq_shield.verify_fixture(enrollment, hybrid_intent(request, source),
                                        pq_signature, classical_signature) is True
    except Exception:
        return False


@lru_cache(maxsize=1)
def _module():
    return interp.load_module((Path(__file__).resolve().parent /
                               "stdlib" / "token.crust").read_text(encoding="utf-8"))


@dataclass(frozen=True)
class Update:
    """Fixture result, not a receipt of a committed or finalized transfer."""
    source_id: bytes
    destination_id: bytes
    source_before: Cell
    destination_before: Cell
    source_after: Cell
    destination_after: Cell


def evaluate(cells, request, *, trusted_realm, classical_signature=None,
             pq_signature=None, trusted_enrollment=None):
    """Return a two-cell update, or None on refusal. Never mutates cells.

    cells and trusted_enrollment must come from trusted fixture configuration,
    not from a transaction, remote caller, or claimed verification receipt.
    No live authorization or durable replay store is implemented.
    """
    if (type(cells) is not dict or type(request) is not Transfer
            or not _bytes32(trusted_realm) or request.realm != trusted_realm
            or request.source == request.destination):
        return None
    source = cells.get(request.source)
    dest = cells.get(request.destination)
    if (type(source) is not Cell or type(dest) is not Cell
            or source.mint != request.mint or dest.mint != request.mint
            or source.mode != request.mode or source.epoch != request.epoch
            or source.nonce != request.nonce):
        return None
    try:
        module = _module()
        if interp.call(module, "transfer_allowed", source.balance, dest.balance,
                       request.amount, source.nonce) is not True:
            return None
        if not _verify(request, source, classical_signature, pq_signature, trusted_enrollment):
            return None
        debit = interp.call(module, "debit", source.balance, request.amount)
        credit = interp.call(module, "credit", dest.balance, request.amount)
        nonce = interp.call(module, "next_nonce", source.nonce)
        return Update(request.source, request.destination, source, dest,
                      replace(source, balance=debit, nonce=nonce),
                      replace(dest, balance=credit))
    except Exception:
        return None


def layout_report():
    return {
        "schema": "crust/token/layout-fixture/v1",
        "cell_bytes": CELL.size,
        "transfer_intent_bytes": REQUEST.size,
        "legacy_spl_token_account_bytes": 165,
        "cell_bytes_saved": 165 - CELL.size,
        "cell_reduction_percent": round(100 * (165 - CELL.size) / 165, 2),
        "classical_signature_bytes": 64,
        "hybrid_signature_bytes": 64 + 2420,
        "external_hybrid_public_key_bytes": 1312,
        "excludes": ["mint state", "trusted enrollment metadata", "registry account",
                     "runtime account overhead", "transaction framing"],
        "scope": "fixed-width fixture layout, not feature-equivalent SPL account",
        "native_elf": False, "compute_units": None, "rent_measured": False,
        "native_pq": False, "broadcast": False,
    }


if __name__ == "__main__":
    print(json.dumps(layout_report(), indent=2, sort_keys=True))
