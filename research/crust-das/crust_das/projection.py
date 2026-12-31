"""What a DAS answer says about an account, computed from committed rows and from nothing else.

The server builds its answers with these functions and the verifier builds them again from the rows
that a receipt proves, so an answer can hold no field that the rows do not give.
"""
from __future__ import annotations

from typing import Any

PRIMARY_FIELDS = (
    "pubkey", "owner", "slot", "session_id", "write_version", "lamports", "executable",
    "rent_epoch", "data_sha256", "is_tombstone", "asset_kind", "decoded",
)
INDEX_FIELDS = (
    "mint", "owner", "amount", "public_amount", "delegate", "delegated_amount", "frozen",
    "close_authority", "token_program", "confidential_balance_unavailable",
)


def is_token_account(row: dict[str, Any] | None) -> bool:
    return bool(row and not row["is_tombstone"] and row["asset_kind"] == "spl_token_account" and row["decoded"])


def index_entry(row: dict[str, Any]) -> dict[str, Any]:
    """The entry of a token account in the owner index and in the mint index."""
    return {"address": row["pubkey"], **{name: row["decoded"][name] for name in INDEX_FIELDS}, "slot": row["slot"]}


def asset_status(row: dict[str, Any] | None) -> str:
    """Why an asset is there or is null. An account that exists and cannot be decoded is not absent."""
    if row is None:
        return "absent"
    if row["is_tombstone"]:
        return "closed"
    if row["decoded"] is not None:
        return "asset"
    return "unsupported_layout" if row["asset_kind"] == "unsupported_layout" else "not_a_token_program_account"


def das_asset(row: dict[str, Any] | None, mint_row: dict[str, Any] | None = None) -> dict[str, Any] | None:
    """A committed primary row as a Metaplex DAS asset, or None (see asset_status for the reason)."""
    if row is None or row["is_tombstone"] or row["decoded"] is None:
        return None
    dec = row["decoded"]
    if row["asset_kind"] == "spl_mint":
        metadata = dec["extensions"].get("TokenMetadata")
        content = None
        if isinstance(metadata, dict):
            content = {
                "json_uri": metadata["uri"],
                "metadata": {"name": metadata["name"], "symbol": metadata["symbol"]},
            }
        return {
            "interface": "FungibleToken",
            "id": row["pubkey"],
            "burnt": False,
            "mutable": dec["mint_authority"] is not None,
            "content": content,
            "ownership": None,
            "token_info": {
                "supply": dec["supply"],
                "decimals": dec["decimals"],
                "token_program": dec["token_program"],
                "mint_authority": dec["mint_authority"],
                "freeze_authority": dec["freeze_authority"],
            },
            "mint_extensions": dec["extensions"] or None,
            "unknown_plugins": dec["unsupported_extensions"] or None,
        }
    if row["asset_kind"] == "spl_token_account":
        mint = None
        if mint_row and not mint_row["is_tombstone"] and mint_row["asset_kind"] == "spl_mint":
            mint = mint_row["decoded"]
        if mint:
            token_info = {
                "supply": mint["supply"],
                "decimals": mint["decimals"],
                "token_program": mint["token_program"],
                "mint_authority": mint["mint_authority"],
                "freeze_authority": mint["freeze_authority"],
            }
        else:  # an unknown supply is null, never 0
            token_info = {"supply": None, "decimals": None, "token_program": dec["token_program"]}
        return {
            "interface": "FungibleToken",
            "id": row["pubkey"],
            "burnt": False,
            "mutable": False,
            "ownership": {
                "frozen": dec["frozen"],
                "delegated": dec["delegate"] is not None,
                "delegate": dec["delegate"],
                "ownership_model": "token",
                "owner": dec["owner"],
            },
            "token_info": {**token_info, "balance": dec["amount"], "associated_token_address": row["pubkey"]},
            "mint_extensions": dec["extensions"] or None,
            "unknown_plugins": dec["unsupported_extensions"] or None,
        }
    return None


def token_account_view(row: dict[str, Any]) -> dict[str, Any]:
    """One entry of getTokenAccounts."""
    dec = row["decoded"]
    return {
        "address": row["pubkey"],
        **{name: dec[name] for name in ("mint", "owner", "amount", "delegated_amount", "frozen", "delegate", "close_authority")},
        "extensions": dec["extensions"] or None,
    }
