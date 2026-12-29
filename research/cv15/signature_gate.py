"""Opt-in signature gate for the isolated CV-14 research bank.
Uses the pinned Solders Ed25519 implementation, not homegrown cryptography.
Not integrated with an ingress service, public validator or consensus.
"""
from solders.message import Message
from solders.transaction import Transaction as SignedTransaction
from research.cv14.m4.bank import message

class SignatureGateError(ValueError):
    """The local transaction cannot be authenticated."""

def execute_authenticated(chain, transaction, blockhash, signed):
    """Execute only after authenticating the exact supported legacy message."""
    if not isinstance(signed, SignedTransaction):
        raise SignatureGateError("expected a signed legacy transaction")
    expected = message(chain.bank, transaction, blockhash)
    if bytes(signed.message) != expected:
        raise SignatureGateError("signed message differs from research transaction")
    try:
        signed.sanitize()
        checks = signed.verify_with_results()
    except ValueError as exc:
        raise SignatureGateError("invalid signed transaction") from exc
    required = Message.from_bytes(expected).header.num_required_signatures
    if required < 1 or len(checks) != required or not all(checks):
        raise SignatureGateError("signature verification required")
    return chain.execute(transaction, blockhash)
