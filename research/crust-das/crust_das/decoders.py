"""Strict, canonical SPL Token (legacy) and SPL Token-2022 TLV decoders.

Pinned layouts:
- solana-program/token @ a33cf713bb4372a7fdfd530deb43d72db6c5b939 (Apache-2.0)
- solana-program/token-2022 @ 23050008d15d60009e59f751df398b20ee801fa8 (Apache-2.0)

All integers are exact Python ints validated to u64/u16/u8 bounds (never float).
Unsupported Token-2022 extensions are explicitly marked and refused where semantics
would be ambiguous. Confidential transfer balances are NEVER fabricated.
"""
from __future__ import annotations

from dataclasses import dataclass, field
import struct
from typing import Any

from .schema import (
    SPL_TOKEN_2022_PROGRAM_ID,
    SPL_TOKEN_PROGRAM_ID,
    pubkey_to_base58,
)

MINT_BASE_LEN = 82
ACCOUNT_BASE_LEN = 165
MULTISIG_LEN = 355
ACCOUNT_TYPE_OFFSET = 165
TLV_START_OFFSET = 166

ACCOUNT_TYPE_UNINITIALIZED = 0
ACCOUNT_TYPE_MINT = 1
ACCOUNT_TYPE_ACCOUNT = 2

TOKEN_STATE_NAMES = {
    0: "uninitialized",
    1: "initialized",
    2: "frozen",
}

EXT_UNINITIALIZED = 0
EXT_TRANSFER_FEE_CONFIG = 1
EXT_TRANSFER_FEE_AMOUNT = 2
EXT_MINT_CLOSE_AUTHORITY = 3
EXT_CONFIDENTIAL_TRANSFER_MINT = 4
EXT_CONFIDENTIAL_TRANSFER_ACCOUNT = 5
EXT_DEFAULT_ACCOUNT_STATE = 6
EXT_IMMUTABLE_OWNER = 7
EXT_MEMO_TRANSFER = 8
EXT_NON_TRANSFERABLE = 9
EXT_INTEREST_BEARING_CONFIG = 10
EXT_CPI_GUARD = 11
EXT_PERMANENT_DELEGATE = 12
EXT_NON_TRANSFERABLE_ACCOUNT = 13
EXT_TRANSFER_HOOK = 14
EXT_TRANSFER_HOOK_ACCOUNT = 15
EXT_CONFIDENTIAL_TRANSFER_FEE_CONFIG = 16
EXT_CONFIDENTIAL_TRANSFER_FEE_AMOUNT = 17
EXT_METADATA_POINTER = 18
EXT_TOKEN_METADATA = 19
EXT_GROUP_POINTER = 20
EXT_TOKEN_GROUP = 21
EXT_GROUP_MEMBER_POINTER = 22
EXT_TOKEN_GROUP_MEMBER = 23
EXT_CONFIDENTIAL_MINT_BURN = 24
EXT_SCALED_UI_AMOUNT = 25
EXT_PAUSABLE = 26
EXT_PAUSABLE_ACCOUNT = 27

EXTENSION_NAMES: dict[int, str] = {
    EXT_UNINITIALIZED: "Uninitialized",
    EXT_TRANSFER_FEE_CONFIG: "TransferFeeConfig",
    EXT_TRANSFER_FEE_AMOUNT: "TransferFeeAmount",
    EXT_MINT_CLOSE_AUTHORITY: "MintCloseAuthority",
    EXT_CONFIDENTIAL_TRANSFER_MINT: "ConfidentialTransferMint",
    EXT_CONFIDENTIAL_TRANSFER_ACCOUNT: "ConfidentialTransferAccount",
    EXT_DEFAULT_ACCOUNT_STATE: "DefaultAccountState",
    EXT_IMMUTABLE_OWNER: "ImmutableOwner",
    EXT_MEMO_TRANSFER: "MemoTransfer",
    EXT_NON_TRANSFERABLE: "NonTransferable",
    EXT_INTEREST_BEARING_CONFIG: "InterestBearingConfig",
    EXT_CPI_GUARD: "CpiGuard",
    EXT_PERMANENT_DELEGATE: "PermanentDelegate",
    EXT_NON_TRANSFERABLE_ACCOUNT: "NonTransferableAccount",
    EXT_TRANSFER_HOOK: "TransferHook",
    EXT_TRANSFER_HOOK_ACCOUNT: "TransferHookAccount",
    EXT_CONFIDENTIAL_TRANSFER_FEE_CONFIG: "ConfidentialTransferFeeConfig",
    EXT_CONFIDENTIAL_TRANSFER_FEE_AMOUNT: "ConfidentialTransferFeeAmount",
    EXT_METADATA_POINTER: "MetadataPointer",
    EXT_TOKEN_METADATA: "TokenMetadata",
    EXT_GROUP_POINTER: "GroupPointer",
    EXT_TOKEN_GROUP: "TokenGroup",
    EXT_GROUP_MEMBER_POINTER: "GroupMemberPointer",
    EXT_TOKEN_GROUP_MEMBER: "TokenGroupMember",
    EXT_CONFIDENTIAL_MINT_BURN: "ConfidentialMintBurn",
    EXT_SCALED_UI_AMOUNT: "ScaledUiAmount",
    EXT_PAUSABLE: "Pausable",
    EXT_PAUSABLE_ACCOUNT: "PausableAccount",
}

CONFIDENTIAL_EXTENSIONS = frozenset({
    EXT_CONFIDENTIAL_TRANSFER_MINT,
    EXT_CONFIDENTIAL_TRANSFER_ACCOUNT,
    EXT_CONFIDENTIAL_TRANSFER_FEE_CONFIG,
    EXT_CONFIDENTIAL_TRANSFER_FEE_AMOUNT,
    EXT_CONFIDENTIAL_MINT_BURN,
})

SUPPORTED_MINT_EXTENSIONS = frozenset({
    EXT_TRANSFER_FEE_CONFIG,
    EXT_MINT_CLOSE_AUTHORITY,
    EXT_NON_TRANSFERABLE,
    EXT_INTEREST_BEARING_CONFIG,
    EXT_METADATA_POINTER,
    EXT_TOKEN_METADATA,
    EXT_GROUP_POINTER,
    EXT_GROUP_MEMBER_POINTER,
    EXT_SCALED_UI_AMOUNT,
})

SUPPORTED_ACCOUNT_EXTENSIONS = frozenset({
    EXT_TRANSFER_FEE_AMOUNT,
    EXT_IMMUTABLE_OWNER,
    EXT_MEMO_TRANSFER,
    EXT_NON_TRANSFERABLE_ACCOUNT,
})


# Every other known extension belongs to a mint (`ExtensionType::get_account_type`).
ACCOUNT_SIDE_EXTENSIONS = frozenset({
    EXT_TRANSFER_FEE_AMOUNT,
    EXT_CONFIDENTIAL_TRANSFER_ACCOUNT,
    EXT_IMMUTABLE_OWNER,
    EXT_MEMO_TRANSFER,
    EXT_CPI_GUARD,
    EXT_NON_TRANSFERABLE_ACCOUNT,
    EXT_TRANSFER_HOOK_ACCOUNT,
    EXT_CONFIDENTIAL_TRANSFER_FEE_AMOUNT,
    EXT_PAUSABLE_ACCOUNT,
})


class DecodeError(ValueError):
    """Raised when an account byte layout is truncated, oversized, noncanonical, or invalid."""


def _unpack_coption_pubkey(buf: bytes, offset: int, field_name: str) -> str | None:
    # With tag 0 the 32 bytes after it have no meaning: SPL Token writes only the tag when an authority or
    # a delegate is removed, so the old key stays there (`pack_coption_key` in spl-token-interface).
    tag = struct.unpack_from("<I", buf, offset)[0]
    raw = buf[offset + 4 : offset + 36]
    if tag == 0:
        return None
    if tag == 1:
        return pubkey_to_base58(raw)
    raise DecodeError(f"invalid COption<Pubkey> tag for {field_name}: {tag}")


def _unpack_coption_u64(buf: bytes, offset: int, field_name: str) -> int | None:
    tag = struct.unpack_from("<I", buf, offset)[0]
    val = struct.unpack_from("<Q", buf, offset + 4)[0]
    if tag == 0:
        return None
    if tag == 1:
        return val
    raise DecodeError(f"invalid COption<u64> tag for {field_name}: {tag}")


def _unpack_optional_nonzero_pubkey(raw: bytes) -> str | None:
    if len(raw) != 32:
        raise DecodeError(f"OptionalNonZeroPubkey requires 32 bytes, got {len(raw)}")
    if raw == b"\x00" * 32:
        return None
    return pubkey_to_base58(raw)


def _unpack_borsh_string(buf: bytes, pos: int, field_name: str) -> tuple[str, int]:
    if pos + 4 > len(buf):
        raise DecodeError(f"truncated borsh string length for {field_name}")
    slen = struct.unpack_from("<I", buf, pos)[0]
    pos += 4
    if pos + slen > len(buf):
        raise DecodeError(f"truncated borsh string payload for {field_name}: need {slen}, have {len(buf) - pos}")
    try:
        text = buf[pos : pos + slen].decode("utf-8")
    except UnicodeDecodeError as exc:
        raise DecodeError(f"invalid UTF-8 in {field_name}: {exc}") from exc
    return text, pos + slen


@dataclass(frozen=True)
class DecodedMint:
    pubkey: str
    token_program: str
    mint_authority: str | None
    supply: int
    decimals: int
    is_initialized: bool
    freeze_authority: str | None
    extensions: dict[str, Any] = field(default_factory=dict)
    unsupported_extensions: list[dict[str, Any]] = field(default_factory=list)
    confidential_extensions_present: bool = False

    def to_dict(self) -> dict[str, Any]:
        return {
            "kind": "mint",
            "pubkey": self.pubkey,
            "token_program": self.token_program,
            "mint_authority": self.mint_authority,
            "supply": self.supply,
            "decimals": self.decimals,
            "is_initialized": self.is_initialized,
            "freeze_authority": self.freeze_authority,
            "extensions": self.extensions,
            "unsupported_extensions": list(self.unsupported_extensions),
            "confidential_extensions_present": self.confidential_extensions_present,
        }


@dataclass(frozen=True)
class DecodedTokenAccount:
    pubkey: str
    token_program: str
    mint: str
    owner: str
    amount: int | None
    public_amount: int
    delegate: str | None
    state: str
    is_native: int | None
    delegated_amount: int
    close_authority: str | None
    extensions: dict[str, Any] = field(default_factory=dict)
    unsupported_extensions: list[dict[str, Any]] = field(default_factory=list)
    confidential_balance_unavailable: bool = False

    @property
    def frozen(self) -> bool:
        return self.state == "frozen"

    def to_dict(self) -> dict[str, Any]:
        return {
            "kind": "token_account",
            "pubkey": self.pubkey,
            "token_program": self.token_program,
            "mint": self.mint,
            "owner": self.owner,
            "amount": self.amount,
            "public_amount": self.public_amount,
            "delegate": self.delegate,
            "state": self.state,
            "frozen": self.frozen,
            "is_native": self.is_native,
            "delegated_amount": self.delegated_amount,
            "close_authority": self.close_authority,
            "extensions": self.extensions,
            "unsupported_extensions": list(self.unsupported_extensions),
            "confidential_balance_unavailable": self.confidential_balance_unavailable,
        }


def _decode_mint_base(pubkey: str, program: str, data: bytes) -> dict[str, Any]:
    if len(data) < MINT_BASE_LEN:
        raise DecodeError(f"mint data truncated: {len(data)} < {MINT_BASE_LEN}")
    mint_authority = _unpack_coption_pubkey(data, 0, "mint_authority")
    supply = struct.unpack_from("<Q", data, 36)[0]
    decimals = data[44]
    is_init_byte = data[45]
    if is_init_byte not in (0, 1):
        raise DecodeError(f"invalid mint is_initialized flag: {is_init_byte}")
    if is_init_byte == 0:
        raise DecodeError("uninitialized mint account rejected")
    freeze_authority = _unpack_coption_pubkey(data, 46, "freeze_authority")
    return {
        "pubkey": pubkey,
        "token_program": program,
        "mint_authority": mint_authority,
        "supply": supply,
        "decimals": decimals,
        "is_initialized": True,
        "freeze_authority": freeze_authority,
    }


def _decode_account_base(pubkey: str, program: str, data: bytes) -> dict[str, Any]:
    if len(data) < ACCOUNT_BASE_LEN:
        raise DecodeError(f"token account data truncated: {len(data)} < {ACCOUNT_BASE_LEN}")
    mint = pubkey_to_base58(data[0:32])
    owner = pubkey_to_base58(data[32:64])
    amount = struct.unpack_from("<Q", data, 64)[0]
    delegate = _unpack_coption_pubkey(data, 72, "delegate")
    state_byte = data[108]
    if state_byte not in TOKEN_STATE_NAMES:
        raise DecodeError(f"invalid token account state byte: {state_byte}")
    if state_byte == 0:
        raise DecodeError("uninitialized token account rejected")
    is_native = _unpack_coption_u64(data, 109, "is_native")
    delegated_amount = struct.unpack_from("<Q", data, 121)[0]
    close_authority = _unpack_coption_pubkey(data, 129, "close_authority")
    return {
        "pubkey": pubkey,
        "token_program": program,
        "mint": mint,
        "owner": owner,
        "public_amount": amount,
        "delegate": delegate,
        "state": TOKEN_STATE_NAMES[state_byte],
        "is_native": is_native,
        "delegated_amount": delegated_amount,
        "close_authority": close_authority,
    }


def _parse_tlv_entries(tlv_bytes: bytes) -> list[tuple[int, bytes]]:
    """Parse Token-2022 TLV stream strictly: no truncation, no duplicates, no trailing garbage."""
    entries: list[tuple[int, bytes]] = []
    seen_types: set[int] = set()
    pos = 0
    n = len(tlv_bytes)
    while pos < n:
        remaining = n - pos
        if remaining < 4:
            if tlv_bytes[pos:] == b"\x00" * remaining:
                break
            raise DecodeError(f"truncated TLV header at offset {pos}: {remaining} trailing non-zero bytes")
        ext_type, ext_len = struct.unpack_from("<HH", tlv_bytes, pos)
        if ext_type == EXT_UNINITIALIZED:
            if tlv_bytes[pos:] != b"\x00" * remaining:
                raise DecodeError(f"non-zero trailing bytes after Uninitialized TLV terminator at offset {pos}")
            break
        pos += 4
        if pos + ext_len > n:
            raise DecodeError(
                f"truncated TLV payload for extension {ext_type}: declared {ext_len}, remaining {n - pos}"
            )
        if ext_type in seen_types:
            raise DecodeError(f"duplicate Token-2022 extension discriminant: {ext_type}")
        seen_types.add(ext_type)
        payload = tlv_bytes[pos : pos + ext_len]
        entries.append((ext_type, payload))
        pos += ext_len
    return entries


def _decode_mint_extension(ext_type: int, payload: bytes, expected_mint_pubkey: str) -> tuple[str, dict[str, Any]]:
    name = EXTENSION_NAMES[ext_type]
    if ext_type == EXT_TRANSFER_FEE_CONFIG:
        if len(payload) != 108:
            raise DecodeError(f"TransferFeeConfig must be 108 bytes, got {len(payload)}")
        cfg_auth = _unpack_optional_nonzero_pubkey(payload[0:32])
        wd_auth = _unpack_optional_nonzero_pubkey(payload[32:64])
        withheld = struct.unpack_from("<Q", payload, 64)[0]
        older_epoch, older_max_fee, older_bps = struct.unpack_from("<QQH", payload, 72)
        newer_epoch, newer_max_fee, newer_bps = struct.unpack_from("<QQH", payload, 90)
        if older_bps > 10_000 or newer_bps > 10_000:
            raise DecodeError(f"TransferFeeConfig basis points > 10000: older={older_bps}, newer={newer_bps}")
        return name, {
            "transfer_fee_config_authority": cfg_auth,
            "withdraw_withheld_authority": wd_auth,
            "withheld_amount": withheld,
            "older_transfer_fee": {
                "epoch": older_epoch,
                "maximum_fee": older_max_fee,
                "transfer_fee_basis_points": older_bps,
            },
            "newer_transfer_fee": {
                "epoch": newer_epoch,
                "maximum_fee": newer_max_fee,
                "transfer_fee_basis_points": newer_bps,
            },
        }
    if ext_type == EXT_MINT_CLOSE_AUTHORITY:
        if len(payload) != 32:
            raise DecodeError(f"MintCloseAuthority must be 32 bytes, got {len(payload)}")
        return name, {"close_authority": _unpack_optional_nonzero_pubkey(payload)}
    if ext_type == EXT_NON_TRANSFERABLE:
        if len(payload) != 0:
            raise DecodeError(f"NonTransferable must be 0 bytes, got {len(payload)}")
        return name, {"enabled": True}
    if ext_type == EXT_INTEREST_BEARING_CONFIG:
        if len(payload) != 52:
            raise DecodeError(f"InterestBearingConfig must be 52 bytes, got {len(payload)}")
        rate_auth = _unpack_optional_nonzero_pubkey(payload[0:32])
        init_ts, pre_rate, last_ts, cur_rate = struct.unpack_from("<qhqh", payload, 32)
        return name, {
            "rate_authority": rate_auth,
            "initialization_timestamp": init_ts,
            "pre_update_average_rate": pre_rate,
            "last_update_timestamp": last_ts,
            "current_rate": cur_rate,
        }
    if ext_type in (EXT_METADATA_POINTER, EXT_GROUP_POINTER, EXT_GROUP_MEMBER_POINTER):
        if len(payload) != 64:
            raise DecodeError(f"{name} must be 64 bytes, got {len(payload)}")
        auth = _unpack_optional_nonzero_pubkey(payload[0:32])
        target = _unpack_optional_nonzero_pubkey(payload[32:64])
        return name, {"authority": auth, "target_address": target}
    if ext_type == EXT_TOKEN_METADATA:
        if len(payload) < 64:
            raise DecodeError(f"TokenMetadata truncated: {len(payload)} < 64")
        update_auth = _unpack_optional_nonzero_pubkey(payload[0:32])
        meta_mint = pubkey_to_base58(payload[32:64])
        if meta_mint != expected_mint_pubkey:
            raise DecodeError(
                f"TokenMetadata spoofed mint identity: payload mint {meta_mint} != account {expected_mint_pubkey}"
            )
        pos = 64
        m_name, pos = _unpack_borsh_string(payload, pos, "TokenMetadata.name")
        m_symbol, pos = _unpack_borsh_string(payload, pos, "TokenMetadata.symbol")
        m_uri, pos = _unpack_borsh_string(payload, pos, "TokenMetadata.uri")
        if pos + 4 > len(payload):
            raise DecodeError("truncated TokenMetadata additional_metadata count")
        vec_len = struct.unpack_from("<I", payload, pos)[0]
        pos += 4
        if vec_len > 256:
            raise DecodeError(f"TokenMetadata additional_metadata count exceeds bound: {vec_len}")
        extra: list[list[str]] = []
        for idx in range(vec_len):
            k, pos = _unpack_borsh_string(payload, pos, f"TokenMetadata.additional[{idx}].key")
            v, pos = _unpack_borsh_string(payload, pos, f"TokenMetadata.additional[{idx}].val")
            extra.append([k, v])
        if pos != len(payload):
            raise DecodeError(f"TokenMetadata trailing bytes: consumed {pos} of {len(payload)}")
        return name, {
            "update_authority": update_auth,
            "mint": meta_mint,
            "name": m_name,
            "symbol": m_symbol,
            "uri": m_uri,
            "additional_metadata": extra,
        }
    if ext_type == EXT_SCALED_UI_AMOUNT:
        if len(payload) != 56:
            raise DecodeError(f"ScaledUiAmount must be 56 bytes, got {len(payload)}")
        auth = _unpack_optional_nonzero_pubkey(payload[0:32])
        cur_mult_bits, eff_ts, new_mult_bits = struct.unpack_from("<QqQ", payload, 32)
        return name, {
            "authority": auth,
            "multiplier_f64_bits_hex": f"{cur_mult_bits:016x}",
            "new_multiplier_effective_timestamp": eff_ts,
            "new_multiplier_f64_bits_hex": f"{new_mult_bits:016x}",
        }
    raise DecodeError(f"internal error: unhandled mint extension {ext_type}")


def _decode_account_extension(ext_type: int, payload: bytes) -> tuple[str, dict[str, Any]]:
    name = EXTENSION_NAMES[ext_type]
    if ext_type == EXT_TRANSFER_FEE_AMOUNT:
        if len(payload) != 8:
            raise DecodeError(f"TransferFeeAmount must be 8 bytes, got {len(payload)}")
        return name, {"withheld_amount": struct.unpack_from("<Q", payload, 0)[0]}
    if ext_type == EXT_IMMUTABLE_OWNER:
        if len(payload) != 0:
            raise DecodeError(f"ImmutableOwner must be 0 bytes, got {len(payload)}")
        return name, {"enabled": True}
    if ext_type == EXT_MEMO_TRANSFER:
        if len(payload) != 1 or payload[0] not in (0, 1):
            raise DecodeError(f"MemoTransfer must be 1 boolean byte, got {payload!r}")
        return name, {"require_incoming_transfer_memos": bool(payload[0])}
    if ext_type == EXT_NON_TRANSFERABLE_ACCOUNT:
        if len(payload) != 0:
            raise DecodeError(f"NonTransferableAccount must be 0 bytes, got {len(payload)}")
        return name, {"enabled": True}
    raise DecodeError(f"internal error: unhandled account extension {ext_type}")


def decode_spl_account(
    pubkey: str,
    program_owner: str,
    data: bytes,
    *,
    strict_extensions: bool = False,
) -> DecodedMint | DecodedTokenAccount:
    """Decode an SPL Token (legacy) or SPL Token-2022 mint or token account."""
    if program_owner == SPL_TOKEN_PROGRAM_ID:
        if len(data) == MINT_BASE_LEN:
            base = _decode_mint_base(pubkey, program_owner, data)
            return DecodedMint(**base)
        if len(data) == ACCOUNT_BASE_LEN:
            base = _decode_account_base(pubkey, program_owner, data)
            return DecodedTokenAccount(amount=base["public_amount"], **base)
        raise DecodeError(
            f"invalid legacy SPL Token account length {len(data)} (expected {MINT_BASE_LEN} or {ACCOUNT_BASE_LEN})"
        )

    if program_owner == SPL_TOKEN_2022_PROGRAM_ID:
        if len(data) == MINT_BASE_LEN:
            base = _decode_mint_base(pubkey, program_owner, data)
            return DecodedMint(**base)
        if len(data) == ACCOUNT_BASE_LEN:
            base = _decode_account_base(pubkey, program_owner, data)
            return DecodedTokenAccount(amount=base["public_amount"], **base)
        if len(data) == MULTISIG_LEN:
            raise DecodeError(f"length {MULTISIG_LEN} is a multisig, never a mint or a token account")
        if len(data) < TLV_START_OFFSET:
            raise DecodeError(
                f"invalid Token-2022 account length {len(data)} (cannot be between {MINT_BASE_LEN} and {ACCOUNT_BASE_LEN})"
            )

        acct_type = data[ACCOUNT_TYPE_OFFSET]
        if acct_type not in (ACCOUNT_TYPE_MINT, ACCOUNT_TYPE_ACCOUNT):
            raise DecodeError(f"invalid Token-2022 AccountType byte at offset 165: {acct_type}")

        tlv_entries = _parse_tlv_entries(data[TLV_START_OFFSET:])
        for ext_type, _payload in tlv_entries:
            on_account = ext_type in ACCOUNT_SIDE_EXTENSIONS
            if ext_type in EXTENSION_NAMES and on_account is not (acct_type == ACCOUNT_TYPE_ACCOUNT):
                raise DecodeError(f"extension {EXTENSION_NAMES[ext_type]} is on the wrong kind of account")
        extensions: dict[str, Any] = {}
        unsupported: list[dict[str, Any]] = []
        confidential = False

        if acct_type == ACCOUNT_TYPE_MINT:
            if data[MINT_BASE_LEN:ACCOUNT_TYPE_OFFSET] != b"\x00" * (ACCOUNT_TYPE_OFFSET - MINT_BASE_LEN):
                raise DecodeError("non-zero padding in Token-2022 extended mint bytes [82:165]")
            base = _decode_mint_base(pubkey, program_owner, data[:MINT_BASE_LEN])
            for ext_type, payload in tlv_entries:
                if ext_type in CONFIDENTIAL_EXTENSIONS:
                    confidential = True
                    unsupported.append({
                        "type_id": ext_type,
                        "name": EXTENSION_NAMES.get(ext_type, f"Unknown({ext_type})"),
                        "length": len(payload),
                        "status": "refused_confidential",
                        "reason": "Confidential transfer semantics are never fabricated or exposed as plaintext",
                    })
                    if strict_extensions:
                        raise DecodeError(f"refused confidential mint extension {ext_type}")
                elif ext_type in SUPPORTED_MINT_EXTENSIONS:
                    ename, eval_dict = _decode_mint_extension(ext_type, payload, pubkey)
                    extensions[ename] = eval_dict
                else:
                    unsupported.append({
                        "type_id": ext_type,
                        "name": EXTENSION_NAMES.get(ext_type, f"Unknown({ext_type})"),
                        "length": len(payload),
                        "status": "unsupported_extension",
                        "reason": "Extension discriminant not in DAS-1 supported mint extension table",
                    })
                    if strict_extensions:
                        raise DecodeError(f"unsupported Token-2022 mint extension {ext_type}")
            return DecodedMint(
                **base,
                extensions=extensions,
                unsupported_extensions=unsupported,
                confidential_extensions_present=confidential,
            )

        base = _decode_account_base(pubkey, program_owner, data[:ACCOUNT_BASE_LEN])
        for ext_type, payload in tlv_entries:
            if ext_type in CONFIDENTIAL_EXTENSIONS:
                confidential = True
                unsupported.append({
                    "type_id": ext_type,
                    "name": EXTENSION_NAMES.get(ext_type, f"Unknown({ext_type})"),
                    "length": len(payload),
                    "status": "refused_confidential",
                    "reason": "Confidential balance encrypted; effective plaintext balance unavailable",
                })
                if strict_extensions:
                    raise DecodeError(f"refused confidential account extension {ext_type}")
            elif ext_type in SUPPORTED_ACCOUNT_EXTENSIONS:
                ename, eval_dict = _decode_account_extension(ext_type, payload)
                extensions[ename] = eval_dict
            else:
                unsupported.append({
                    "type_id": ext_type,
                    "name": EXTENSION_NAMES.get(ext_type, f"Unknown({ext_type})"),
                    "length": len(payload),
                    "status": "unsupported_extension",
                    "reason": "Extension discriminant not in DAS-1 supported account extension table",
                })
                if strict_extensions:
                    raise DecodeError(f"unsupported Token-2022 account extension {ext_type}")
        return DecodedTokenAccount(
            amount=None if confidential else base["public_amount"],
            **base,
            extensions=extensions,
            unsupported_extensions=unsupported,
            confidential_balance_unavailable=confidential,
        )

    raise DecodeError(f"unsupported program owner for SPL/Token-2022 decoder: {program_owner}")


def classify_account(pubkey: str, owner: str, data: bytes, is_tombstone: bool) -> tuple[str, dict[str, Any] | None, str | None]:
    """What an account is: (asset_kind, decoded fields, reason why there are none).

    A token program also owns accounts that are neither mint nor token account, such as multisigs and
    accounts that are not initialized yet. They are kept as `unsupported_layout` with no fields.
    """
    if is_tombstone:
        return "tombstone", None, None
    if owner not in (SPL_TOKEN_PROGRAM_ID, SPL_TOKEN_2022_PROGRAM_ID):
        return "other_program", None, None
    try:
        decoded = decode_spl_account(pubkey, owner, data, strict_extensions=False)
    except DecodeError as exc:
        return "unsupported_layout", None, str(exc)
    return ("spl_mint" if isinstance(decoded, DecodedMint) else "spl_token_account"), decoded.to_dict(), None
