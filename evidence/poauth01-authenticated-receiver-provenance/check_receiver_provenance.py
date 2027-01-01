#!/usr/bin/env python3
"""Offline PriceUpdateV2 provenance checker (stdlib only, no network).

Validates a synthetic Anchor/Borsh PriceUpdateV2 account fixture against the
pinned layout documented in README.md / provenance.json. This does NOT verify
any signature: signature verification is the receiver program's job on-chain
(or the Pro program's for signed payloads). A byte fixture that passes here
proves only layout/policy conformance, never authenticity. Authenticity in a
real consumer additionally requires the account owner to be the chosen Pyth
receiver program. Two entry points, kept explicitly separate:
  * parse_layout_only(data) -- LAYOUT ONLY. Decodes bytes; checks no owner,
    no feed, no freshness, no authenticity. Never sufficient on its own.
  * validate(data, ..., owner=...) -- strict synthetic consumer policy.
    Owner metadata is REQUIRED: missing/None/empty owner is rejected, and a
    supplied owner must be in allowed_owners (caller-supplied string match;
    this still verifies no real signature).

Layout (little-endian, Borsh):
  0..8    discriminator = sha256("account:PriceUpdateV2")[:8]
  8..40   write_authority: Pubkey (32 bytes)
  40      verification_level variant: 0 = Partial, 1 = Full
  41      num_signatures: u8            (Partial only)
  41/42   price_message (84 bytes):
            feed_id [u8;32], price i64, conf u64, exponent i32,
            publish_time i64, prev_publish_time i64,
            ema_price i64, ema_conf u64
  +84     posted_slot: u64
Total: 133 bytes (Full) or 134 bytes (Partial). Trailing padding bytes are
tolerated only if all zero (accounts may be allocated at max size).
"""
from __future__ import annotations

import argparse
import hashlib
import json
import struct
import sys
from dataclasses import dataclass

SOL_USD_CORE_FEED_ID_HEX = (
    "ef0d8b6fda2ceba41da15d4095d1da392a0d2f8ed0c6c7bc0f4cfac8c280b56d"
)
SOL_USD_PRO_NUMERIC_FEED_ID = 5
LEGACY_RECEIVER_PROGRAM_ID = "rec5EKMGg6MxZYaMdyBfgwp4d5rB9T1VQH5pJv5LtFJ"
PRO_COMPATIBLE_RECEIVER_PROGRAM_ID = "rec2HHDDnjLfj4kE7VyEtFA1HPGQLK33259532cRyHp"
PRO_PROGRAM_ID = "pytd2yyk641x7ak7mkaasSJVXh6YYZnC7wTmtgAyxPt"

DISCRIMINATOR = hashlib.sha256(b"account:PriceUpdateV2").digest()[:8]
MESSAGE_SIZE = 84


class CheckError(ValueError):
    """Raised when a fixture fails closed."""


@dataclass(frozen=True)
class PriceUpdate:
    write_authority_hex: str
    verification_level: str  # "Full" or "Partial"
    num_signatures: int | None
    feed_id_hex: str
    price: int
    conf: int
    exponent: int
    publish_time: int
    prev_publish_time: int
    ema_price: int
    ema_conf: int
    posted_slot: int
    message_offset: int
    total_size: int

    def scaled_price(self) -> float:
        return self.price * (10 ** self.exponent)


def build_fixture(
    *,
    feed_id_hex: str = SOL_USD_CORE_FEED_ID_HEX,
    price: int = 20_000_000_000,  # synthetic: 200.00 at exponent -8
    conf: int = 10_000_000,  # synthetic: 0.10 at exponent -8
    exponent: int = -8,
    publish_time: int = 1_767_225_600,  # synthetic fixed instant
    prev_publish_time: int = 1_767_225_599,
    ema_price: int = 19_900_000_000,
    ema_conf: int = 12_000_000,
    posted_slot: int = 400_000_000,
    verification: str = "Full",
    num_signatures: int = 13,
    write_authority: bytes = bytes(range(32)),  # synthetic, not a real key
    discriminator: bytes = DISCRIMINATOR,
) -> bytes:
    """Construct synthetic account bytes. Never a real signed update."""
    if len(write_authority) != 32:
        raise ValueError("write_authority must be 32 bytes")
    feed_id = bytes.fromhex(feed_id_hex)
    if len(feed_id) != 32:
        raise ValueError("feed_id must be 32 bytes")
    if verification == "Full":
        level = b"\x01"
    elif verification == "Partial":
        level = b"\x00" + struct.pack("<B", num_signatures)
    else:
        raise ValueError(f"unknown verification {verification!r}")
    message = (
        feed_id
        + struct.pack(
            "<qQiqqqQ",
            price,
            conf,
            exponent,
            publish_time,
            prev_publish_time,
            ema_price,
            ema_conf,
        )
    )
    assert len(message) == MESSAGE_SIZE
    return (
        discriminator
        + write_authority
        + level
        + message
        + struct.pack("<Q", posted_slot)
    )


def parse_layout_only(data: bytes) -> PriceUpdate:
    """LAYOUT-ONLY parser: decode PriceUpdateV2 bytes, nothing more.

    Explicitly separate from the strict consumer policy in validate(): this
    checks no account owner, feed, verification level, freshness or
    signature, and its success must never be read as authenticity."""
    if len(data) < 41:
        raise CheckError(f"truncated: {len(data)} bytes, need at least 41")
    if data[:8] != DISCRIMINATOR:
        raise CheckError(
            f"wrong discriminator: {data[:8].hex()} != {DISCRIMINATOR.hex()}"
        )
    variant = data[40]
    if variant == 1:
        level, num_signatures, offset = "Full", None, 41
    elif variant == 0:
        if len(data) < 42:
            raise CheckError("truncated: Partial without num_signatures")
        level, num_signatures, offset = "Partial", data[41], 42
    else:
        raise CheckError(f"unknown verification_level variant {variant}")
    end = offset + MESSAGE_SIZE + 8
    if len(data) < end:
        raise CheckError(f"truncated: {len(data)} bytes, need {end} for {level}")
    if any(data[end:]):
        raise CheckError("non-zero trailing bytes after posted_slot")
    msg = data[offset : offset + MESSAGE_SIZE]
    price, conf, exponent, publish, prev, ema_price, ema_conf = struct.unpack(
        "<qQiqqqQ", msg[32:]
    )
    (posted_slot,) = struct.unpack("<Q", data[offset + MESSAGE_SIZE : end])
    return PriceUpdate(
        write_authority_hex=data[8:40].hex(),
        verification_level=level,
        num_signatures=num_signatures,
        feed_id_hex=msg[:32].hex(),
        price=price,
        conf=conf,
        exponent=exponent,
        publish_time=publish,
        prev_publish_time=prev,
        ema_price=ema_price,
        ema_conf=ema_conf,
        posted_slot=posted_slot,
        message_offset=offset,
        total_size=end,
    )


# Backwards-compatible alias; layout-only, exactly like parse_layout_only.
parse = parse_layout_only


def validate(
    data: bytes,
    *,
    now: int,
    maximum_age: int = 30,
    expected_feed_id_hex: str = SOL_USD_CORE_FEED_ID_HEX,
    require_full: bool = True,
    max_conf_bps: int = 100,
    expected_exponent: int | None = -8,
    current_slot: int | None = None,
    owner: str | None = None,
    allowed_owners: tuple[str, ...] = (LEGACY_RECEIVER_PROGRAM_ID,),
) -> PriceUpdate:
    """Strict synthetic consumer policy (fail-closed).

    Owner metadata is REQUIRED (maintainer revision, PR #1212 review):
    owner=None/absent/empty is rejected before any byte is trusted, because
    anyone can fabricate discriminator-correct bytes under another owner.
    A supplied owner must be in allowed_owners. This is a caller-supplied
    string match only; it verifies no real signature.

    Age rule mirrors the pinned SDK source exactly:
    publish_time.saturating_add(maximum_age) >= clock.unix_timestamp
    (inclusive boundary: age == maximum_age is fresh). The future-dated and
    confidence/exponent/slot rules here are stricter consumer policy,
    labelled as such in README.md, not claimed as SDK behaviour."""
    if owner is None or not str(owner).strip():
        raise CheckError(
            "owner metadata is required: missing/empty owner rejected "
            "(strict consumer policy; use parse_layout_only for layout only)"
        )
    if not allowed_owners:
        raise CheckError("allowed_owners must not be empty")
    if owner not in allowed_owners:
        raise CheckError(f"owner {owner} is not an allowed receiver program")
    u = parse_layout_only(data)
    if require_full and u.verification_level != "Full":
        raise CheckError(
            f"verification_level is Partial({u.num_signatures}), Full required"
        )
    if u.feed_id_hex != expected_feed_id_hex.lower():
        raise CheckError(f"wrong feed_id: {u.feed_id_hex}")
    if u.publish_time > now:
        raise CheckError(f"future publish_time {u.publish_time} > now {now}")
    age = now - u.publish_time
    if age > maximum_age:
        raise CheckError(f"stale: age {age}s > maximum_age {maximum_age}s")
    if not u.prev_publish_time < u.publish_time:
        raise CheckError("prev_publish_time must be < publish_time")
    if u.price <= 0:
        raise CheckError("price must be positive for SOL/USD policy")
    if u.conf * 10_000 > u.price * max_conf_bps:
        raise CheckError(f"conf too wide: > {max_conf_bps} bps of price")
    if expected_exponent is not None and u.exponent != expected_exponent:
        raise CheckError(f"exponent {u.exponent} != expected {expected_exponent}")
    if not -18 <= u.exponent <= 0:
        raise CheckError(f"exponent {u.exponent} outside sanity range")
    if u.ema_price <= 0 or u.ema_conf * 10_000 > u.ema_price * max_conf_bps * 10:
        raise CheckError("ema_price/ema_conf sanity failed")
    if u.posted_slot == 0:
        raise CheckError("posted_slot must be non-zero")
    if current_slot is not None and u.posted_slot > current_slot:
        raise CheckError("posted_slot is in the future")
    return u


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--now", type=int, default=1_767_225_610,
                    help="synthetic clock (unix seconds); default = fixture +10s")
    ap.add_argument("--maximum-age", type=int, default=30)
    args = ap.parse_args(argv)

    fixture = build_fixture()
    u = validate(fixture, now=args.now, maximum_age=args.maximum_age,
                 owner=LEGACY_RECEIVER_PROGRAM_ID)
    print(f"discriminator sha256(account:PriceUpdateV2)[:8] = {DISCRIMINATOR.hex()}")
    print(f"fixture: {len(fixture)} bytes (Full), message_offset={u.message_offset}")
    print(f"feed_id={u.feed_id_hex} (SOL/USD Core hex; Pro numeric id "
          f"{SOL_USD_PRO_NUMERIC_FEED_ID} is a different namespace)")
    print(f"price={u.price} conf={u.conf} exponent={u.exponent} "
          f"scaled={u.scaled_price():.2f} (synthetic)")
    print(f"publish_time={u.publish_time} prev={u.prev_publish_time} "
          f"age={args.now - u.publish_time}s posted_slot={u.posted_slot}")
    print(f"verification_level={u.verification_level} "
          f"write_authority={u.write_authority_hex} (synthetic)")

    negatives = {
        "wrong_discriminator": build_fixture(discriminator=b"\x00" * 8),
        "wrong_feed": build_fixture(feed_id_hex="00" * 32),
        "partial_when_full_required": build_fixture(verification="Partial"),
        "stale": build_fixture(publish_time=args.now - 31,
                               prev_publish_time=args.now - 32),
        "future": build_fixture(publish_time=args.now + 1,
                                prev_publish_time=args.now),
        "truncated": fixture[:100],
        "prev_not_before_publish": build_fixture(
            prev_publish_time=1_767_225_600),
        "conf_too_wide": build_fixture(conf=1_000_000_000),
    }
    negatives["missing_owner"] = fixture  # valid bytes, no owner metadata
    for name, blob in negatives.items():
        try:
            if name == "missing_owner":
                validate(blob, now=args.now, maximum_age=args.maximum_age)
            else:
                validate(blob, now=args.now, maximum_age=args.maximum_age,
                         owner=LEGACY_RECEIVER_PROGRAM_ID)
        except CheckError as exc:
            print(f"negative control {name}: correctly rejected ({exc})")
        else:
            print(f"FAIL: negative control {name} was accepted", file=sys.stderr)
            return 1
    print("OK: synthetic fixture valid; all negative controls fail closed")
    print("LIMIT: no signature, Hermes/Pro call, or on-chain read was performed")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
