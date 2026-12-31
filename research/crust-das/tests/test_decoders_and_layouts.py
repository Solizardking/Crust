"""Required offline tests: SPL Token legacy & Token-2022 exact layouts, malicious TLVs, and schema validation."""
from __future__ import annotations

import base64
import hashlib
from pathlib import Path
import struct
import sys
import unittest

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from crust_das.decoders import (
    DecodeError,
    DecodedMint,
    DecodedTokenAccount,
    decode_spl_account,
)
from crust_das.reference import cross_check_legacy_with_spl_types
from crust_das.schema import (
    AccountChangeEvent,
    SPL_TOKEN_2022_PROGRAM_ID,
    SPL_TOKEN_PROGRAM_ID,
    SYSTEM_PROGRAM_ID,
    SchemaError,
    U64_MAX,
    checked_add_u64,
    checked_sub_u64,
    pubkey_from_base58,
    pubkey_to_base58,
    sha256_hex,
    validate_pubkey,
)


def _pk(tag: str) -> str:
    return pubkey_to_base58(hashlib.sha256(tag.encode()).digest())


def _copt_pk(pk: str | None) -> bytes:
    return (struct.pack("<I", 0) + b"\x00" * 32) if pk is None else (struct.pack("<I", 1) + pubkey_from_base58(pk))


def _copt_u64(v: int | None) -> bytes:
    return struct.pack("<IQ", 0, 0) if v is None else struct.pack("<IQ", 1, v)


def _mint_bytes(ma: str | None, supply: int, decimals: int, is_init: int, fa: str | None) -> bytes:
    return _copt_pk(ma) + struct.pack("<QBB", supply, decimals, is_init) + _copt_pk(fa)


def _acct_bytes(
    mint: str, owner: str, amount: int, delegate: str | None = None,
    state: int = 1, is_native: int | None = None, delegated_amount: int = 0, close_auth: str | None = None
) -> bytes:
    return (
        pubkey_from_base58(mint)
        + pubkey_from_base58(owner)
        + struct.pack("<Q", amount)
        + _copt_pk(delegate)
        + struct.pack("<B", state)
        + _copt_u64(is_native)
        + struct.pack("<Q", delegated_amount)
        + _copt_pk(close_auth)
    )


def _tlv(t: int, payload: bytes) -> bytes:
    return struct.pack("<HH", t, len(payload)) + payload


def _bstr(s: str) -> bytes:
    b = s.encode("utf-8")
    return struct.pack("<I", len(b)) + b


class TestDecodersAndLayouts(unittest.TestCase):
    def test_checked_u64_boundaries(self) -> None:
        self.assertEqual(checked_add_u64(0, 0), 0)
        self.assertEqual(checked_add_u64(U64_MAX, 0), U64_MAX)
        self.assertEqual(checked_sub_u64(U64_MAX, U64_MAX), 0)
        with self.assertRaises(SchemaError):
            checked_add_u64(U64_MAX, 1)
        with self.assertRaises(SchemaError):
            checked_sub_u64(0, 1)
        with self.assertRaises(SchemaError):
            checked_add_u64(True, 1)  # type: ignore[arg-type]
        with self.assertRaises(SchemaError):
            checked_add_u64(1.5, 1)  # type: ignore[arg-type]

    def test_legacy_mint_and_account_exact_cross_check(self) -> None:
        mint_pk = _pk("m1")
        auth_pk = _pk("a1")
        owner_pk = _pk("o1")
        acct_pk = _pk("ac1")
        mraw = _mint_bytes(auth_pk, U64_MAX, 9, 1, None)
        dec_m = decode_spl_account(mint_pk, SPL_TOKEN_PROGRAM_ID, mraw)
        self.assertIsInstance(dec_m, DecodedMint)
        assert isinstance(dec_m, DecodedMint)
        self.assertEqual(dec_m.supply, U64_MAX)
        self.assertEqual(dec_m.decimals, 9)
        cross_check_legacy_with_spl_types(mint_pk, mraw, dec_m)

        araw = _acct_bytes(mint_pk, owner_pk, 0, delegate=auth_pk, state=2, is_native=2_039_280, delegated_amount=50, close_auth=owner_pk)
        dec_a = decode_spl_account(acct_pk, SPL_TOKEN_PROGRAM_ID, araw)
        self.assertIsInstance(dec_a, DecodedTokenAccount)
        assert isinstance(dec_a, DecodedTokenAccount)
        self.assertEqual(dec_a.amount, 0)
        self.assertTrue(dec_a.frozen)
        self.assertEqual(dec_a.delegated_amount, 50)
        cross_check_legacy_with_spl_types(acct_pk, araw, dec_a)

    def test_reject_truncated_oversized_wrong_owner_and_bad_flags(self) -> None:
        mint_pk = _pk("m2")
        owner_pk = _pk("o2")
        valid_m = _mint_bytes(None, 10, 6, 1, None)
        # Truncated & oversized legacy
        with self.assertRaises(DecodeError):
            decode_spl_account(mint_pk, SPL_TOKEN_PROGRAM_ID, valid_m[:-1])
        with self.assertRaises(DecodeError):
            decode_spl_account(mint_pk, SPL_TOKEN_PROGRAM_ID, valid_m + b"\x00")
        # Wrong program owner
        with self.assertRaises(DecodeError):
            decode_spl_account(mint_pk, SYSTEM_PROGRAM_ID, valid_m)
        # Uninitialized / invalid is_initialized flag
        with self.assertRaises(DecodeError):
            decode_spl_account(mint_pk, SPL_TOKEN_PROGRAM_ID, _mint_bytes(None, 0, 6, 0, None))
        with self.assertRaises(DecodeError):
            decode_spl_account(mint_pk, SPL_TOKEN_PROGRAM_ID, _mint_bytes(None, 0, 6, 2, None))
        # Non-canonical COption<Pubkey> (tag=0 with non-zero bytes)
        bad_copt = struct.pack("<I", 0) + b"\x01" * 32 + valid_m[36:]
        with self.assertRaises(DecodeError):
            decode_spl_account(mint_pk, SPL_TOKEN_PROGRAM_ID, bad_copt)
        # Invalid COption tag=2
        bad_tag = struct.pack("<I", 2) + b"\x00" * 32 + valid_m[36:]
        with self.assertRaises(DecodeError):
            decode_spl_account(mint_pk, SPL_TOKEN_PROGRAM_ID, bad_tag)
        # Invalid account state (0 and 3)
        with self.assertRaises(DecodeError):
            decode_spl_account(mint_pk, SPL_TOKEN_PROGRAM_ID, _acct_bytes(mint_pk, owner_pk, 1, state=0))
        with self.assertRaises(DecodeError):
            decode_spl_account(mint_pk, SPL_TOKEN_PROGRAM_ID, _acct_bytes(mint_pk, owner_pk, 1, state=3))
        # Non-canonical delegated_amount != 0 with no delegate
        with self.assertRaises(DecodeError):
            decode_spl_account(mint_pk, SPL_TOKEN_PROGRAM_ID, _acct_bytes(mint_pk, owner_pk, 10, delegate=None, delegated_amount=5))

    def test_token_2022_malicious_tlvs_spoof_and_confidential(self) -> None:
        mint_pk = _pk("t22-m")
        other_pk = _pk("t22-other")
        owner_pk = _pk("t22-o")
        base_m = _mint_bytes(owner_pk, 100, 6, 1, None)

        # Non-zero padding bytes [82:165] in extended mint
        bad_pad = base_m + b"\x01" + b"\x00" * (165 - 83) + bytes([1])
        with self.assertRaises(DecodeError):
            decode_spl_account(mint_pk, SPL_TOKEN_2022_PROGRAM_ID, bad_pad)

        # Invalid AccountType byte at offset 165
        bad_type = base_m + b"\x00" * (165 - 82) + bytes([3])
        with self.assertRaises(DecodeError):
            decode_spl_account(mint_pk, SPL_TOKEN_2022_PROGRAM_ID, bad_type)

        # Truncated TLV header (2 non-zero trailing bytes)
        ext_m = base_m + b"\x00" * (165 - 82) + bytes([1])
        with self.assertRaises(DecodeError):
            decode_spl_account(mint_pk, SPL_TOKEN_2022_PROGRAM_ID, ext_m + b"\x01\x02")

        # Truncated TLV payload
        with self.assertRaises(DecodeError):
            decode_spl_account(mint_pk, SPL_TOKEN_2022_PROGRAM_ID, ext_m + struct.pack("<HH", 3, 32) + b"\x00" * 10)

        # Duplicate extension discriminant
        dup_tlv = ext_m + _tlv(9, b"") + _tlv(9, b"")
        with self.assertRaises(DecodeError):
            decode_spl_account(mint_pk, SPL_TOKEN_2022_PROGRAM_ID, dup_tlv)

        # Non-zero trailing garbage after Uninitialized(0) terminator
        garbage = ext_m + _tlv(9, b"") + b"\x00\x00\x00\x00\xff"
        with self.assertRaises(DecodeError):
            decode_spl_account(mint_pk, SPL_TOKEN_2022_PROGRAM_ID, garbage)

        # TokenMetadata spoofed mint identity (payload mint != account pubkey)
        spoof_meta = (
            pubkey_from_base58(owner_pk)
            + pubkey_from_base58(other_pk)
            + _bstr("Spoof") + _bstr("SPF") + _bstr("https://example.invalid") + struct.pack("<I", 0)
        )
        with self.assertRaises(DecodeError):
            decode_spl_account(mint_pk, SPL_TOKEN_2022_PROGRAM_ID, ext_m + _tlv(19, spoof_meta))

        # TransferFeeConfig bps > 10000
        bad_fee = b"\x00" * 64 + struct.pack("<Q", 0) + struct.pack("<QQH", 0, 100, 10001) + struct.pack("<QQH", 1, 100, 100)
        with self.assertRaises(DecodeError):
            decode_spl_account(mint_pk, SPL_TOKEN_2022_PROGRAM_ID, ext_m + _tlv(1, bad_fee))

        # ConfidentialTransferAccount (5) NEVER fabricates plaintext balance
        conf_acct = _acct_bytes(mint_pk, owner_pk, 777) + bytes([2]) + _tlv(5, b"\xab" * 64)
        dec_c = decode_spl_account(other_pk, SPL_TOKEN_2022_PROGRAM_ID, conf_acct, strict_extensions=False)
        assert isinstance(dec_c, DecodedTokenAccount)
        self.assertIsNone(dec_c.amount)
        self.assertEqual(dec_c.public_amount, 777)
        self.assertTrue(dec_c.confidential_balance_unavailable)
        with self.assertRaises(DecodeError):
            decode_spl_account(other_pk, SPL_TOKEN_2022_PROGRAM_ID, conf_acct, strict_extensions=True)

        # Unsupported extension (e.g. PermanentDelegate=12) marked cleanly, refused in strict mode
        unsup = ext_m + _tlv(12, b"\x00" * 32)
        dec_u = decode_spl_account(mint_pk, SPL_TOKEN_2022_PROGRAM_ID, unsup, strict_extensions=False)
        assert isinstance(dec_u, DecodedMint)
        self.assertEqual(len(dec_u.unsupported_extensions), 1)
        self.assertEqual(dec_u.unsupported_extensions[0]["type_id"], 12)
        with self.assertRaises(DecodeError):
            decode_spl_account(mint_pk, SPL_TOKEN_2022_PROGRAM_ID, unsup, strict_extensions=True)

    def test_schema_rejects_invalid_pubkeys_unknown_version_and_bad_digest(self) -> None:
        with self.assertRaises(SchemaError):
            validate_pubkey("0OIl_not_base58")
        with self.assertRaises(SchemaError):
            validate_pubkey("11111")  # too short
        valid_pk = _pk("ok")
        base_ev = {
            "schema_version": "crust/das-event/v999",
            "genesis_hash": valid_pk,
            "slot": 1,
            "blockhash": valid_pk,
            "parent_blockhash": valid_pk,
            "session_id": "s1",
            "write_version": 1,
            "pubkey": valid_pk,
            "owner": SYSTEM_PROGRAM_ID,
            "lamports": 100,
            "executable": False,
            "rent_epoch": 0,
            "data_b64": "",
            "data_sha256": sha256_hex(b""),
        }
        with self.assertRaises(SchemaError):
            AccountChangeEvent.from_dict(base_ev)
        # Mismatched data_sha256
        bad_dig = dict(base_ev, schema_version="crust/das-event/v1", data_sha256="f" * 64)
        with self.assertRaises(SchemaError):
            AccountChangeEvent.from_dict(bad_dig)
        # Unknown extra field
        extra = dict(base_ev, schema_version="crust/das-event/v1", spoofed_field=123)
        with self.assertRaises(SchemaError):
            AccountChangeEvent.from_dict(extra)


if __name__ == "__main__":
    unittest.main()
