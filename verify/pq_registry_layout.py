"""Read-only decoder for fictional PQ registry v1 account data.
Pinned to upstream c9fedb9979a0d928b78c2cc9db03fadb90734958.
Decoding is not confirmation of account provenance or authorization.
"""
import struct

REFERENCE_COMMIT = "c9fedb9979a0d928b78c2cc9db03fadb90734958"

def decode_registry_v1(data: bytes) -> dict:
    """Inspect the documented v1 layout without RPC or private keys."""
    if not isinstance(data, bytes) or len(data) != 74:
        raise ValueError("expected 74 bytes")
    version, bump, wallet, root, slot = struct.unpack("<BB32s32sQ", data)
    if version != 1:
        raise ValueError("expected registry version 1")
    return {
        "schema": "crust/pq-registry-account-layout/v1",
        "reference_commit": REFERENCE_COMMIT,
        "version": version, "bump": bump,
        "wallet_hex": wallet.hex(), "commitment_root_hex": root.hex(),
        "updated_slot": slot,
        "observation_status": "caller_supplied_unverified",
        "account_provenance_verified": False,
        "vote_authorization": False,
    }
