"""Offline, single-feed reader for the pinned Pyth Lazer Solana wire format."""

from dataclasses import dataclass
import struct

from cryptography.exceptions import InvalidSignature
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PublicKey

SOL_USD = 6
REAL_TIME = 1
EXPONENT = -8
MIN_PUBLISHERS = 3
MAX_CONFIDENCE_BPS = 50  # Candidate policy. Review against recorded availability.
MAX_AGE_US = 30_000_000
SOLANA_MAGIC = 2182742457
PAYLOAD_MAGIC = 2479346549
ENVELOPE = struct.Struct("<I64s32sH")
HEADER = struct.Struct("<IQBB")
FEED = struct.Struct("<IB")
# pyth-lazer-protocol 0.48.0, payload/standard.rs and PriceFeedProperty.
PROPERTY_FORMATS = ("q", "q", "q", "H", "h", "q", "?q", "?Q", "?Q", "h", "q", "q", "?Q")


class Rejected(ValueError):
    pass


@dataclass(frozen=True)
class SignerWindow:
    public_key: bytes
    active_from_us: int
    expires_at_us: int


@dataclass(frozen=True)
class Observation:
    feed_id: int
    channel: int
    aggregate_us: int
    publish_us: int
    price: int
    confidence: int
    exponent: int
    publishers: int


def verify_envelope(wire: bytes, signers: tuple[SignerWindow, ...], now_us: int) -> bytes:
    if now_us <= 0 or len(wire) < ENVELOPE.size:
        raise Rejected("envelope")
    magic, signature, key, size = ENVELOPE.unpack_from(wire)
    if magic != SOLANA_MAGIC or size != len(wire) - ENVELOPE.size:
        raise Rejected("envelope")
    if not any(
        k.public_key == key and 0 < k.active_from_us <= now_us < k.expires_at_us
        for k in signers
    ):
        raise Rejected("untrusted or inactive signer")
    payload = wire[ENVELOPE.size:]
    try:
        Ed25519PublicKey.from_public_bytes(key).verify(signature, payload)
    except InvalidSignature as exc:
        raise Rejected("signature") from exc
    try:
        _, aggregate_us, _, _ = HEADER.unpack_from(payload)
    except struct.error as exc:
        raise Rejected("truncated payload header") from exc
    if not any(
        k.public_key == key
        and 0 < k.active_from_us <= aggregate_us <= now_us < k.expires_at_us
        for k in signers
    ):
        raise Rejected("signature predates signer activation or clock")
    return payload


def decode_observation(payload: bytes) -> Observation:
    try:
        magic, aggregate, channel, feeds = HEADER.unpack_from(payload)
        if magic != PAYLOAD_MAGIC or feeds != 1:
            raise Rejected("payload or number of feeds")
        feed_id, count = FEED.unpack_from(payload, HEADER.size)
        offset = HEADER.size + FEED.size
        fields = {}
        for _ in range(count):
            prop = payload[offset]
            if prop >= len(PROPERTY_FORMATS) or prop in fields:
                raise Rejected("unknown or duplicate property")
            offset += 1
            fmt = PROPERTY_FORMATS[prop]
            if fmt.startswith("?"):
                present = payload[offset]
                offset += 1
                if present == 0:
                    fields[prop] = 0
                    continue
                if present != 1:
                    raise Rejected("invalid option tag")
                fmt = fmt[1:]
            scalar = struct.Struct("<" + fmt)
            fields[prop] = scalar.unpack_from(payload, offset)[0]
            offset += scalar.size
        if offset != len(payload):
            raise Rejected("trailing payload bytes")
        return Observation(feed_id, channel, aggregate, fields[12], fields[0],
                           fields[5], fields[4], fields[3])
    except (IndexError, KeyError, struct.error) as exc:
        raise Rejected("truncated payload or missing property") from exc


def qualify_observation(obs: Observation, now_us: int, last_publish_us: int) -> int:
    if (obs.feed_id, obs.channel, obs.exponent) != (SOL_USD, REAL_TIME, EXPONENT):
        raise Rejected("SOL/USD feed, channel or exponent")
    if not 0 < obs.publish_us <= obs.aggregate_us <= now_us:
        raise Rejected("timestamps")
    if now_us - obs.publish_us > MAX_AGE_US:
        raise Rejected("stale observation")
    if not 0 <= last_publish_us < obs.publish_us:
        raise Rejected("non-increasing publication time")
    # Zero encodes None in the Lazer wire format for price and confidence.
    if obs.price <= 0 or obs.confidence <= 0 or obs.publishers < MIN_PUBLISHERS:
        raise Rejected("price, confidence or publishers")
    if obs.confidence * 10_000 > obs.price * MAX_CONFIDENCE_BPS:
        raise Rejected("confidence too wide")
    price_e6 = obs.price // 100
    if not 1 <= price_e6 <= 1_000_000_000_000:
        raise Rejected("price outside Percolator E6 range")
    return price_e6


def qualify_signed_sol(wire: bytes, signers: tuple[SignerWindow, ...],
                       now_us: int, last_publish_us: int) -> int:
    """The signers, replay cursor and clock must come from trusted caller state."""
    payload = verify_envelope(wire, signers, now_us)
    return qualify_observation(decode_observation(payload), now_us, last_publish_us)
