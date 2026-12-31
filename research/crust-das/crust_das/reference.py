"""Independent pure-Python in-memory reference implementation for differential testing.

Deliberately avoids SQLite and shares NO state-machine code with index_store.py.
For legacy SPL Token mints/accounts, cross-checks against research/lib-02-solana-spl-types/solana_spl_types.py.
"""
from __future__ import annotations

import json
from pathlib import Path
import sys
from typing import Any

_SPL_TYPES_DIR = Path(__file__).resolve().parents[2] / "lib-02-solana-spl-types"
if _SPL_TYPES_DIR.is_dir() and str(_SPL_TYPES_DIR) not in sys.path:
    sys.path.insert(0, str(_SPL_TYPES_DIR))

from solana_spl_types import (  # type: ignore  # noqa: E402
    MINT_LEN,
    TOKEN_ACCOUNT_LEN,
    SplMint,
    SplTokenAccount,
    pubkey_to_base58,
)

from .decoders import DecodeError, DecodedMint, DecodedTokenAccount, decode_spl_account
from .merkle import SortedMerkleTree, compute_checkpoint_root
from .schema import (
    AccountChangeEvent,
    GapMarker,
    SCHEMA_VERSION,
    SPL_TOKEN_2022_PROGRAM_ID,
    SPL_TOKEN_PROGRAM_ID,
    canonical_json_bytes,
)


def cross_check_legacy_with_spl_types(pubkey: str, data: bytes, decoded: DecodedMint | DecodedTokenAccount) -> None:
    """Independently cross-check legacy SPL decoding against research/lib-02-solana-spl-types."""
    if len(data) == MINT_LEN and isinstance(decoded, DecodedMint):
        ref = SplMint.unpack(data)
        ref_ma = pubkey_to_base58(ref.mint_authority) if ref.mint_authority is not None else None
        ref_fa = pubkey_to_base58(ref.freeze_authority) if ref.freeze_authority is not None else None
        assert decoded.mint_authority == ref_ma, f"mint_authority mismatch on {pubkey}"
        assert decoded.supply == ref.supply, f"supply mismatch on {pubkey}"
        assert decoded.decimals == ref.decimals, f"decimals mismatch on {pubkey}"
        assert decoded.is_initialized == ref.is_initialized, f"is_initialized mismatch on {pubkey}"
        assert decoded.freeze_authority == ref_fa, f"freeze_authority mismatch on {pubkey}"
    elif len(data) == TOKEN_ACCOUNT_LEN and isinstance(decoded, DecodedTokenAccount):
        ref = SplTokenAccount.unpack(data)
        assert decoded.mint == pubkey_to_base58(ref.mint), f"mint mismatch on {pubkey}"
        assert decoded.owner == pubkey_to_base58(ref.owner), f"owner mismatch on {pubkey}"
        assert decoded.public_amount == ref.amount, f"amount mismatch on {pubkey}"
        ref_del = pubkey_to_base58(ref.delegate) if ref.delegate is not None else None
        assert decoded.delegate == ref_del, f"delegate mismatch on {pubkey}"
        assert decoded.delegated_amount == ref.delegated_amount, f"delegated_amount mismatch on {pubkey}"
        ref_ca = pubkey_to_base58(ref.close_authority) if ref.close_authority is not None else None
        assert decoded.close_authority == ref_ca, f"close_authority mismatch on {pubkey}"


def reference_fold(
    records: list[tuple[int, str, AccountChangeEvent | GapMarker]],
    *,
    genesis_hash: str,
    prev_checkpoint_root: str = "0" * 64,
    checkpoint_slot: int | None = None,
) -> dict[str, Any]:
    """Pure in-memory fold of raw event log records to compare against DasIndexStore."""
    seen: dict[tuple[str, int, str, int], str] = {}
    accounts: dict[str, dict[str, Any]] = {}
    gaps: list[dict[str, Any]] = []

    for _seq, kind, obj in records:
        if kind == "gap":
            assert isinstance(obj, GapMarker)
            gaps.append(obj.to_dict())
            continue
        assert isinstance(obj, AccountChangeEvent)
        if not obj.rooted:
            continue
        if obj.genesis_hash != genesis_hash:
            raise RuntimeError("cross-cluster event in reference_fold")
        key = (obj.pubkey, obj.slot, obj.session_id, obj.write_version)
        pdig = obj.payload_digest()
        if key in seen:
            if seen[key] == pdig:
                continue
            raise RuntimeError(f"conflicting event in reference_fold at {key}")
        seen[key] = pdig

        if obj.effective_tombstone:
            asset_kind = "tombstone"
            decoded_dict = None
        elif obj.owner in (SPL_TOKEN_PROGRAM_ID, SPL_TOKEN_2022_PROGRAM_ID):
            try:
                dec = decode_spl_account(obj.pubkey, obj.owner, obj.raw_data, strict_extensions=False)
            except DecodeError:
                asset_kind, decoded_dict = "unsupported_layout", None
            else:
                if obj.owner == SPL_TOKEN_PROGRAM_ID:
                    cross_check_legacy_with_spl_types(obj.pubkey, obj.raw_data, dec)
                asset_kind = "spl_mint" if isinstance(dec, DecodedMint) else "spl_token_account"
                decoded_dict = dec.to_dict()
        else:
            asset_kind = "other_program"
            decoded_dict = None

        prev = accounts.get(obj.pubkey)
        if prev is not None and obj.order_key() < (prev["slot"], prev["session_id"], prev["write_version"]):
            continue
        accounts[obj.pubkey] = {
            "pubkey": obj.pubkey,
            "owner": obj.owner,
            "slot": obj.slot,
            "session_id": obj.session_id,
            "write_version": obj.write_version,
            "lamports": obj.lamports,
            "executable": obj.executable,
            "rent_epoch": obj.rent_epoch,
            "data_sha256": obj.data_sha256,
            "is_tombstone": obj.effective_tombstone,
            "asset_kind": asset_kind,
            "decoded": decoded_dict,
        }

    # Independently derive secondary indices
    owner_idx: list[tuple[str, str, dict[str, Any]]] = []
    mint_idx: list[tuple[str, str, dict[str, Any]]] = []
    for pk in sorted(accounts.keys()):
        row = accounts[pk]
        if row["is_tombstone"] or row["asset_kind"] != "spl_token_account" or row["decoded"] is None:
            continue
        dec = row["decoded"]
        entry = {
            "address": pk,
            "mint": dec["mint"],
            "owner": dec["owner"],
            "amount": dec["amount"],
            "public_amount": dec["public_amount"],
            "delegate": dec["delegate"],
            "delegated_amount": dec["delegated_amount"],
            "frozen": dec["frozen"],
            "close_authority": dec["close_authority"],
            "token_program": dec["token_program"],
            "confidential_balance_unavailable": dec["confidential_balance_unavailable"],
            "slot": row["slot"],
        }
        owner_idx.append((dec["owner"], pk, entry))
        mint_idx.append((dec["mint"], pk, entry))

    owner_idx.sort(key=lambda t: (t[0], t[1]))
    mint_idx.sort(key=lambda t: (t[0], t[1]))

    primary_tree = SortedMerkleTree(
        [(pk.encode("utf-8"), canonical_json_bytes(accounts[pk])) for pk in sorted(accounts.keys())]
    )
    owner_tree = SortedMerkleTree(
        [
            ((o + "\x00" + a).encode("utf-8"), canonical_json_bytes(e))
            for o, a, e in owner_idx
        ]
    )
    mint_tree = SortedMerkleTree(
        [
            ((m + "\x00" + a).encode("utf-8"), canonical_json_bytes(e))
            for m, a, e in mint_idx
        ]
    )

    slot = checkpoint_slot if checkpoint_slot is not None else (
        max((r["slot"] for r in accounts.values()), default=0)
    )
    index_root = compute_checkpoint_root(
        genesis_hash=genesis_hash,
        schema_version=SCHEMA_VERSION,
        slot=slot,
        primary_root=primary_tree.root_hex,
        owner_index_root=owner_tree.root_hex,
        mint_index_root=mint_tree.root_hex,
        prev_checkpoint_root=prev_checkpoint_root,
    )

    return {
        "accounts": {
            pk: {k: v for k, v in row.items() if k != "pubkey"}
            for pk, row in sorted(accounts.items())
        },
        "owner_index": owner_idx,
        "mint_index": mint_idx,
        "gaps": gaps,
        "slot": slot,
        "primary_root": primary_tree.root_hex,
        "owner_index_root": owner_tree.root_hex,
        "mint_index_root": mint_tree.root_hex,
        "index_root": index_root,
    }
