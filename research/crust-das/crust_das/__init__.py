"""crustDAS (DAS-0 + DAS-1 vertical slice): proof-backed Solana Digital Asset Standard.

Offline-first, stdlib-only reference implementation for SPL Token legacy and
SPL Token-2022 mints and token accounts with deterministic Merkle commitments,
proof-carrying query receipts (crust/das-query/v1), and a Lean 4.36.0 model.
"""

__all__ = [
    "schema",
    "decoders",
    "merkle",
    "event_log",
    "index_store",
    "verifier",
    "reference",
    "rpc_server",
    "sdk_client",
]
