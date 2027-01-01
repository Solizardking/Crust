#!/usr/bin/env python3
"""PO-ABI-01 cross-check: Percolator v16 wrapper account layout, asset
index, integer price scaling and timestamp units.

The checker reads the actual pinned source inputs: it fetches
percolator-prog/src/v16_program.rs and percolator-match/README.md at the
exact commits in SOURCE_PINS (raw.githubusercontent.com), verifies their
SHA-256 against SOURCE_SHA256, parses the repr(C) struct fields, length
constants, MAX_EXPO_ABS and the matcher byte ranges out of those files,
and fails closed on any mismatch, including negative controls. Set
PO_ABI_01_PROG_SRC / PO_ABI_01_MATCH_README to local file paths to run
fully offline against already-fetched copies; the hash check still runs.
No live account queries.
"""
import copy
import hashlib
import os
import re
import urllib.request
import json
import struct as st
import sys
from pathlib import Path

# (name, size, align) in declaration order, repr(C) layout.
WRAPPER_CONFIG = [
    ("marketauth", 32, 1), ("collateral_mint", 32, 1),
    ("secondary_collateral_mint", 32, 1),
    ("maintenance_fee_per_slot", 16, 16), ("permissionless_market_init_fee", 16, 16),
    ("trade_fee_base_bps", 8, 8), ("permissionless_resolve_stale_slots", 8, 8),
    ("force_close_delay_slots", 8, 8), ("last_good_oracle_slot", 8, 8),
    ("terminal_slab_scan_progress", 16, 16),
    ("_reserved_insurance_withdraw_max_bps", 2, 2),
    ("liquidation_cranker_fee_share_bps", 2, 2),
    ("maintenance_cranker_fee_share_bps", 2, 2),
    ("backing_trade_fee_bps_long", 2, 2), ("unit_scale", 4, 4),
    ("conf_filter_bps", 2, 2), ("backing_trade_fee_bps_short", 2, 2),
    ("_reserved_insurance_withdraw_deposits_only", 1, 1),
    ("oracle_mode", 1, 1), ("oracle_leg_count", 1, 1),
    ("oracle_leg_flags", 1, 1), ("invert", 1, 1), ("_padding0", 1, 1),
    ("free_market_slot_count", 2, 2),
    ("_reserved_insurance_withdraw_cooldown_slots", 8, 8),
    ("_reserved_last_insurance_withdraw_slot", 8, 8),
    ("max_staleness_secs", 8, 8), ("hybrid_soft_stale_slots", 8, 8),
    ("mark_ewma_e6", 8, 8), ("mark_ewma_last_slot", 8, 8),
    ("mark_ewma_halflife_slots", 8, 8), ("mark_min_fee", 8, 8),
    ("oracle_target_price_e6", 8, 8), ("oracle_target_publish_time", 8, 8),
    ("oracle_leg_feeds", 96, 1), ("oracle_leg_prices_e6", 24, 8),
    ("oracle_leg_publish_times", 24, 8),
    ("backing_trade_fee_policy_count", 2, 2),
    ("backing_trade_fee_insurance_share_bps_long", 2, 2),
    ("backing_trade_fee_insurance_share_bps_short", 2, 2),
    ("fee_redirect_to_market_0_bps", 2, 2),
    ("matcher_req_seq", 8, 8), ("next_portfolio_id", 8, 8),
]
ASSET_ORACLE_PROFILE = [
    ("oracle_mode", 1, 1), ("oracle_leg_count", 1, 1),
    ("oracle_leg_flags", 1, 1), ("invert", 1, 1), ("unit_scale", 4, 4),
    ("conf_filter_bps", 2, 2), ("backing_trade_fee_bps_long", 2, 2),
    ("backing_trade_fee_bps_short", 2, 2),
    ("backing_trade_fee_insurance_share_bps_long", 2, 2),
    ("backing_trade_fee_insurance_share_bps_short", 2, 2),
    ("price_move_remainder_bps_num", 2, 2),
    ("effective_price_provenance", 1, 1), ("_padding0", 3, 1),
    ("insurance_authority", 32, 1), ("insurance_operator", 32, 1),
    ("backing_bucket_authority", 32, 1), ("oracle_authority", 32, 1),
    ("max_staleness_secs", 8, 8), ("hybrid_soft_stale_slots", 8, 8),
    ("mark_ewma_e6", 8, 8), ("mark_ewma_last_slot", 8, 8),
    ("mark_ewma_halflife_slots", 8, 8), ("mark_min_fee", 8, 8),
    ("oracle_target_price_e6", 8, 8), ("oracle_target_publish_time", 8, 8),
    ("last_good_oracle_slot", 8, 8),
    ("oracle_leg_feeds", 96, 1), ("oracle_leg_prices_e6", 24, 8),
    ("oracle_leg_publish_times", 24, 8), ("asset_admin", 32, 1),
    ("funding_mark_e6", 8, 8), ("funding_mark_pending_e6", 8, 8),
    ("funding_mark_pending_slot", 8, 8),
]
HEADER_LEN, WRAPPER_CONFIG_LEN = 16, 448
ASSET_ORACLE_PROFILE_LEN, ASSET_ORACLE_WRAPPER_LEN = 424, 512
ORACLE_E12_PER_E6 = 1_000_000
MAX_ORACLE_PRICE = 1_000_000_000_000  # e6 units == $1,000,000
MAX_EXPO_ABS = 18
# Actual source inputs examined, pinned exactly (see README.md).
SOURCE_PINS = {
    "Solizardking/Crust": "8a46e63",
    "aeyakovenko/percolator-prog": "121d73ae4320e5539832b96e4b8eb1d0f6c7965d",
    "aeyakovenko/percolator-match": "2b47512e961ee6c4eefae0f5d6f26431e21ca1e8",
}
SOURCE_SHA256 = {
    "percolator-prog/src/v16_program.rs": "d3ba9220c0fd45f9a56209abb022a46706bfc4a5d35aaf1482c4c166b60c0877",
    "percolator-match/README.md": "568be65c6a33f858aaf9da99dcd69df424d58c66d93c497785709784985313cf",
}


# Pinned source inputs: (env override, raw URL at exact commit, sha256 key)
SOURCE_INPUTS = {
    "prog": ("PO_ABI_01_PROG_SRC",
             "https://raw.githubusercontent.com/aeyakovenko/percolator-prog/"
             + SOURCE_PINS["aeyakovenko/percolator-prog"] + "/src/v16_program.rs",
             "percolator-prog/src/v16_program.rs"),
    "match": ("PO_ABI_01_MATCH_README",
              "https://raw.githubusercontent.com/aeyakovenko/percolator-match/"
              + SOURCE_PINS["aeyakovenko/percolator-match"] + "/README.md",
              "percolator-match/README.md"),
}
TYPE_SIZES = {"u8": (1, 1), "u16": (2, 2), "u32": (4, 4), "u64": (8, 8),
              "i64": (8, 8), "u128": (16, 16)}


def read_pinned_source(key):
    """Return (bytes, sha256 hex) of a pinned source input, fetched at the
    exact pinned commit unless a local override path is given."""
    env, url, _ = SOURCE_INPUTS[key]
    local = os.environ.get(env)
    if local:
        data = Path(local).read_bytes()
    else:
        req = urllib.request.Request(url, headers={"User-Agent": "po-abi-01-checker"})
        with urllib.request.urlopen(req, timeout=30) as resp:
            data = resp.read()
    return data, hashlib.sha256(data).hexdigest()


def parse_const(text, name):
    m = re.search(rf"\b{name}\b[^=]*=\s*([0-9_]+)\s*;", text)
    return int(m.group(1).replace("_", "")) if m else None


def parse_struct_fields(text, struct_name, leg_cap):
    """Parse `pub name: type,` lines of a repr(C) struct into
    [(name, size, align)] in declaration order."""
    m = re.search(rf"pub struct {struct_name} \{{(.*?)\n    \}}", text, re.S)
    if not m:
        return None
    fields = []
    for name, typ in re.findall(r"pub (\w+): ([^,]+),", m.group(1)):
        typ = typ.strip()
        if typ in TYPE_SIZES:
            size, align = TYPE_SIZES[typ]
        elif typ == "[u8; 32]":
            size, align = 32, 1
        elif typ == "[u8; 3]":
            size, align = 3, 1
        elif typ == "[[u8; 32]; ORACLE_LEG_CAP]":
            size, align = 32 * leg_cap, 1
        elif typ in ("[u64; ORACLE_LEG_CAP]", "[i64; ORACLE_LEG_CAP]"):
            size, align = 8 * leg_cap, 8
        else:
            return None
        fields.append((name, size, align))
    return fields


def parse_matcher_ranges(text):
    """Byte ranges documented in the matcher README tables, in file order,
    as {(field, type): [(start, end), ...]}."""
    out = {}
    for start, end, name, typ in re.findall(
            r"\|\s*(\d+)-(\d+)\s*\|\s*(\w+)\s*\|\s*(u\d+)\s*\|", text):
        out.setdefault((name, typ), []).append((int(start), int(end)))
    return out


def layout(fields):
    off, out = 0, {}
    for name, size, align in fields:
        off = -(-off // align) * align
        out[name] = (off, size)
        off += size
    total_align = max(a for _, _, a in fields)
    return out, -(-off // total_align) * total_align


def scale_to_e6(mantissa, exponent):
    """Mirror scale_decimal_exponent_to_e6: floor(mantissa * 10^(exponent+6))."""
    if mantissa <= 0:
        raise ValueError("non-positive mantissa")
    shift = exponent + 6
    return mantissa * 10**shift if shift >= 0 else mantissa // 10**(-shift)


def scale_to_e12(mantissa, exponent):
    if exponent >= -6:
        return scale_to_e6(mantissa, exponent) * ORACLE_E12_PER_E6
    shift = exponent + 12
    return mantissa * 10**shift if shift >= 0 else mantissa // 10**(-shift)


def admissible_price_e6(mantissa, exponent):
    """Mirror scale_decimal_exponent_to_e6 admission: exponent in
    [-MAX_EXPO_ABS, MAX_EXPO_ABS], mantissa > 0, floored e6 in
    1..=MAX_ORACLE_PRICE. Returns the e6 value or None if refused."""
    if mantissa <= 0 or not (-MAX_EXPO_ABS <= exponent <= MAX_EXPO_ABS):
        return None
    out = scale_to_e6(mantissa, exponent)
    return out if 1 <= out <= MAX_ORACLE_PRICE else None


def layout_mismatches(stored, wc, prof):
    """Every stored field must equal the recomputed (offset, size)."""
    bad = []
    for key, lay in (("wrapper_config_fields", wc),
                     ("asset_oracle_profile_fields", prof)):
        fields = stored.get(key, {})
        if set(fields) != set(lay):
            bad.append(f"{key}:field-set")
        for name, (off, size) in lay.items():
            got = fields.get(name, {})
            if got.get("offset") != off or got.get("size") != size:
                bad.append(f"{key}.{name}")
    return bad


def is_fresh(publish_time, now_unix_ts, max_staleness_secs):
    age = now_unix_ts - publish_time  # both i64 unix seconds
    return 0 <= age <= max_staleness_secs


def main():
    checks = []

    def check(name, cond):
        checks.append((name, bool(cond)))
        if not cond:
            print(f"FAIL {name}")


    # Pinned source inputs: actually read + hash + parse them.
    try:
        prog_bytes, prog_sha = read_pinned_source("prog")
        match_bytes, match_sha = read_pinned_source("match")
        prog_text = prog_bytes.decode("utf-8")
        match_text = match_bytes.decode("utf-8")
    except Exception as exc:  # fail closed: unreadable input is not a pass
        print(f"FAIL pinned_source_read: {exc}")
        return 1
    check("pinned_prog_sha256",
          prog_sha == SOURCE_SHA256["percolator-prog/src/v16_program.rs"])
    check("pinned_match_sha256",
          match_sha == SOURCE_SHA256["percolator-match/README.md"])
    check("source_header_len", parse_const(prog_text, "HEADER_LEN") == HEADER_LEN)
    check("source_wrapper_config_len",
          parse_const(prog_text, "WRAPPER_CONFIG_LEN") == WRAPPER_CONFIG_LEN)
    check("source_profile_len",
          parse_const(prog_text, "ASSET_ORACLE_PROFILE_LEN") == ASSET_ORACLE_PROFILE_LEN)
    leg_cap = parse_const(prog_text, "ORACLE_LEG_CAP")
    check("source_oracle_leg_cap_3", leg_cap == 3)
    check("source_max_expo_abs",
          parse_const(prog_text, "MAX_EXPO_ABS") == MAX_EXPO_ABS)
    check("source_wrapper_fields_exact",
          parse_struct_fields(prog_text, "WrapperConfigV16", leg_cap) == WRAPPER_CONFIG)
    check("source_profile_fields_exact",
          parse_struct_fields(prog_text, "AssetOracleProfileV16", leg_cap) == ASSET_ORACLE_PROFILE)
    ranges = parse_matcher_ranges(match_text)
    check("source_matcher_req_ranges",
          (9, 11) in ranges.get(("asset_index", "u16"), [])
          and (19, 27) in ranges.get(("oracle_price_e6", "u64"), []))
    check("source_matcher_resp_ranges",
          (48, 56) in ranges.get(("oracle_price_e6", "u64"), [])
          and (56, 64) in ranges.get(("asset_index", "u64"), []))
    check("source_matcher_leg_ranges",
          (0, 2) in ranges.get(("asset_index", "u16"), [])
          and (2, 10) in ranges.get(("oracle_price_e6", "u64"), []))
    # Negative control: a tampered source copy must change the hash.
    check("neg_tampered_source_hash_caught",
          hashlib.sha256(prog_bytes + b" ").hexdigest() != prog_sha)

    wc, wc_len = layout(WRAPPER_CONFIG)
    prof, prof_len = layout(ASSET_ORACLE_PROFILE)
    check("wrapper_config_len_448", wc_len == WRAPPER_CONFIG_LEN)
    check("asset_oracle_profile_len_424", prof_len == ASSET_ORACLE_PROFILE_LEN)
    check("control_sequences_len_88",
          ASSET_ORACLE_WRAPPER_LEN - ASSET_ORACLE_PROFILE_LEN == 88 == 11 * 8)
    check("market_group_off_464", HEADER_LEN + WRAPPER_CONFIG_LEN == 464)
    # Price/time fields are u64 e6 / i64 unix-seconds lanes in both structs.
    for struct, lay in (("wrapper", wc), ("profile", prof)):
        for f in ("oracle_target_price_e6", "oracle_target_publish_time",
                  "max_staleness_secs", "mark_ewma_e6"):
            check(f"{struct}.{f}_u64_lane", lay[f][1] == 8)
        check(f"{struct}.leg_prices_3xu64", lay["oracle_leg_prices_e6"][1] == 24)
        check(f"{struct}.leg_times_3xi64", lay["oracle_leg_publish_times"][1] == 24)

    # Published receipt cross-check (Crust #1195 M14): SOL/USD target
    # 59.615628 -> 59.493092, six-decimal values, so e6 integers are exact.
    for text, e6 in (("59.615628", 59_615_628), ("59.493092", 59_493_092)):
        whole, frac = text.split(".")
        check(f"receipt_{text}_e6", int(whole) * 10**6 + int(frac) == e6)
        check(f"receipt_{text}_within_max", 1 <= e6 <= MAX_ORACLE_PRICE)
        check(f"receipt_{text}_e12", scale_to_e12(e6, -6) == e6 * ORACLE_E12_PER_E6)
    # Feed-style (mantissa, exponent) recomputation, incl. sub-e6 flooring.
    check("feed_e6_exact", scale_to_e6(59_615_628, -6) == 59_615_628)
    check("feed_e6_floor", scale_to_e6(410_990_000, -12) == 410)
    check("feed_e12_keeps_digits", scale_to_e12(410_990_000, -12) == 410_990_000)
    check("e12_div_e6_invariant",
          all(scale_to_e12(m, e) // ORACLE_E12_PER_E6 == scale_to_e6(m, e)
              for m, e in [(59_615_628, -6), (410_990_000, -12), (1, -6),
                           (10**12, -6), (123_456_789, -9)]))

    # Timestamp units: i64 unix seconds; future or stale publish times refuse.
    check("fresh_at_boundary", is_fresh(1_000, 1_060, 60))
    check("stale_refused", not is_fresh(999, 1_060, 60))
    check("future_refused", not is_fresh(1_061, 1_060, 60))

    # Stored layout.json: read it and compare every field, plus pins.
    stored = json.loads((Path(__file__).parent / "layout.json").read_text())
    check("stored_pins_exact", stored.get("pins") == SOURCE_PINS)
    check("stored_layout_every_field", layout_mismatches(stored, wc, prof) == [])
    check("stored_header_len", stored.get("header_len") == HEADER_LEN)
    check("stored_wrapper_config_len", stored.get("wrapper_config_len") == wc_len)
    check("stored_market_group_off", stored.get("market_group_off") == 464)
    check("stored_profile_len", stored.get("asset_oracle_profile_len") == prof_len)
    check("stored_wrapper_len", stored.get("asset_oracle_wrapper_len") == 512)
    check("stored_control_len", stored.get("asset_control_sequences_len") == 88)
    check("stored_max_oracle_price", stored.get("max_oracle_price_e6") == MAX_ORACLE_PRICE)
    # Mutation control: changing any stored offset/size must be detected.
    mutated = copy.deepcopy(stored)
    mutated["wrapper_config_fields"]["oracle_target_price_e6"]["offset"] += 8
    check("neg_stored_layout_mutation_caught",
          layout_mismatches(mutated, wc, prof) != [])
    mutated2 = copy.deepcopy(stored)
    del mutated2["asset_oracle_profile_fields"]["asset_admin"]
    check("neg_stored_layout_deletion_caught",
          layout_mismatches(mutated2, wc, prof) != [])

    # Price admission boundaries (source: MAX_EXPO_ABS=18, 1..=MAX).
    check("price_zero_after_flooring_refused", admissible_price_e6(1, -12) is None)
    check("price_one_e6_admitted", admissible_price_e6(1, -6) == 1)
    check("price_at_max_admitted", admissible_price_e6(MAX_ORACLE_PRICE, -6) == MAX_ORACLE_PRICE)
    check("price_above_max_refused", admissible_price_e6(MAX_ORACLE_PRICE + 1, -6) is None)
    check("price_exponent_too_low_refused", admissible_price_e6(10**18, -19) is None)
    check("price_exponent_too_high_refused", admissible_price_e6(1, 19) is None)
    check("price_exponent_bounds_admitted",
          admissible_price_e6(10**18, -18) == 10**6
          and admissible_price_e6(1, 6) == MAX_ORACLE_PRICE)
    check("price_nonpositive_mantissa_refused",
          admissible_price_e6(0, -6) is None and admissible_price_e6(-5, -6) is None)

    # Matcher ABI packed-byte round trip (percolator-match README at pin):
    # Tag 0 request bytes 9-11 asset_index u16, 19-27 oracle_price_e6 u64;
    # 64-byte response bytes 48-56 oracle_price_e6 u64, 56-64 asset_index u64;
    # Tag 3 leg bytes 0-2 asset_index u16, 2-10 oracle_price_e6 u64.
    asset_index, price_e6 = 0xBEEF, 59_493_092
    req = bytearray(27)
    st.pack_into("<H", req, 9, asset_index)
    st.pack_into("<Q", req, 19, price_e6)
    check("matcher_req_roundtrip",
          st.unpack_from("<H", req, 9)[0] == asset_index
          and st.unpack_from("<Q", req, 19)[0] == price_e6)
    resp = bytearray(64)
    st.pack_into("<Q", resp, 48, price_e6)
    st.pack_into("<Q", resp, 56, asset_index)
    check("matcher_resp_roundtrip",
          st.unpack_from("<Q", resp, 48)[0] == price_e6
          and st.unpack_from("<Q", resp, 56)[0] == asset_index)
    leg = bytearray(10)
    st.pack_into("<H", leg, 0, asset_index)
    st.pack_into("<Q", leg, 2, price_e6)
    check("matcher_leg_roundtrip",
          st.unpack_from("<H", leg, 0)[0] == asset_index
          and st.unpack_from("<Q", leg, 2)[0] == price_e6)
    check("matcher_asset_index_widths",
          st.calcsize("<H") == 2 and st.calcsize("<Q") == 8)

    # Negative controls: a one-exponent shift and a one-field offset shift
    # must both be caught (i.e. must NOT reproduce the verified values).
    check("neg_exponent_shift_caught",
          scale_to_e6(59_615_628, -5) != 59_615_628)
    shifted = [(n, s + (8 if n == "marketauth" else 0), a)
               for n, s, a in WRAPPER_CONFIG]
    check("neg_offset_shift_caught", layout(shifted)[1] != WRAPPER_CONFIG_LEN)

    failed = [n for n, ok in checks if not ok]
    print(json.dumps({"checks": len(checks), "failed": failed,
                      "wrapper_config_len": wc_len,
                      "asset_oracle_profile_len": prof_len,
                      "market_group_off": HEADER_LEN + WRAPPER_CONFIG_LEN},
                     indent=2))
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
