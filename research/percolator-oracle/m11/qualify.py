"""M11: deterministic, offline Pyth Pro candidate checks (NO signature verification).

This is a review aid, not a Percolator oracle adapter or price authorization.
"""
import hashlib
import json

U64 = (1 << 64) - 1
SESSIONS = {"regular", "preMarket", "postMarket", "overNight", "closed"}


def _integer(value, low=0, high=U64):
    if isinstance(value, bool) or not isinstance(value, (str, int)):
        raise ValueError("invalid_integer")
    s = str(value)
    if not s.isascii() or not s.isdecimal() or (len(s) > 1 and s[0] == "0"):
        raise ValueError("invalid_integer")
    n = int(s)
    if not low <= n <= high:
        raise ValueError("out_of_bounds")
    return n


def _canonical_hash(value):
    return hashlib.sha256(json.dumps(value, sort_keys=True, separators=(",", ":"), ensure_ascii=True).encode()).hexdigest()


def evaluate(payload, binding, entitlement, now_us):
    """Return a deterministic, fail-closed report for one locally supplied payload.

    Pyth parsed JSON is NOT a cryptographic verification result, even when the
    same response also includes a `solana` binary field.
    """
    errors = []
    preview = None
    def fail(reason):
        if reason not in errors:
            errors.append(reason)
    try:
        now = _integer(now_us, 1)
        symbol = binding["symbol"]
        feed_id = _integer(binding["feed_id"], 1, (1 << 32) - 1)
        max_age = _integer(binding["max_age_us"], 1, 600_000_000)
        max_conf_bps = _integer(binding["max_confidence_bps"], 0, 10_000)
        min_publishers = _integer(binding["min_publishers"], 1, 255)
        if binding.get("channel") != "real_time" or entitlement.get("channel") != "real_time":
            fail("channel_not_qualified")
        if symbol not in entitlement.get("symbols", []):
            fail("not_in_reported_entitlement")
        if not binding.get("feed_id_independently_reviewed", False):
            fail("feed_mapping_not_reviewed")
        if binding.get("instrument_type") not in ("crypto", "equity", "fx", "metal"):
            fail("instrument_type_unqualified")
        parsed = payload["parsed"]
        envelope = _integer(parsed["timestampUs"], 1)
        feeds = parsed["priceFeeds"]
        if not isinstance(feeds, list):
            raise ValueError("invalid_price_feeds")
        selected = [x for x in feeds if isinstance(x, dict) and x.get("priceFeedId") == feed_id]
        if len(selected) != 1:
            fail("missing_or_duplicate_feed")
        if payload.get("ignoredInvalidFeedIds"):
            fail("ignored_invalid_feed")
        if envelope > now + 500_000:
            fail("envelope_from_future")
        if selected:
            row = selected[0]
            fresh = _integer(row["feedUpdateTimestamp"], 1)
            price = _integer(row["price"], 1, (1 << 63) - 1)
            confidence = _integer(row["confidence"], 0, (1 << 63) - 1)
            publishers = _integer(row["publisherCount"], 0, 65535)
            exponent = row["exponent"]
            if type(exponent) is not int or not -18 <= exponent <= 18:
                fail("unsupported_exponent")
            if fresh > envelope or fresh > now + 500_000:
                fail("feed_timestamp_from_future")
            if now >= fresh and now - fresh > max_age:
                fail("stale_actual_feed_update")
            if publishers < min_publishers:
                fail("insufficient_publishers")
            if confidence * 10_000 > price * max_conf_bps:
                fail("confidence_too_wide")
            session = row.get("marketSession")
            update_session = row.get("updateMarketSession")
            if session not in SESSIONS or update_session not in SESSIONS:
                fail("missing_market_session")
            if binding["instrument_type"] == "equity" and (session != "regular" or update_session != "regular"):
                fail("equity_outside_regular_session")
            if isinstance(exponent, int) and -18 <= exponent <= 18:
                scale = exponent + 6
                if scale >= 0:
                    price_e6 = price * 10 ** scale
                else:
                    denom = 10 ** (-scale)
                    price_e6 = (price + denom // 2) // denom
                if price_e6 <= 0 or price_e6 > U64:
                    fail("price_e6_overflow_or_zero")
                else:
                    preview = {"price_e6": price_e6, "price_feed_id": feed_id, "source_timestamp_us": fresh,
                               "rounding": "nearest_integer_half_up", "unit": "USD_per_underlying_unit_e6"}
    except (KeyError, ValueError, TypeError, OverflowError, AttributeError):
        fail("invalid_or_missing_payload_fields")
    # Local checks never grant price authenticity, even with a parsed signed payload.
    return {
        "schema": "crust/percolator-oracle-candidate/v1",
        "input_sha256": _canonical_hash({"payload": payload, "binding": binding, "entitlement": entitlement, "now_us": now_us}),
        "locally_consistent": not errors,
        "rejection_reasons": errors,
        "preview": preview if not errors else None,
        "signature_verified": False,
        "percolator_abi_verified": False,
        "eligible_for_financial_execution": False,
        "suitable_for_onchain_publication": False,
    }
