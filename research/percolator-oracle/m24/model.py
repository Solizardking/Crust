"""What one price crank should do to our local market, written from the wrapper's source and checked against its ELF.

``crank`` takes the market and portfolio accounts, one price account, and the slot and time of the runtime's clock. It returns either the
expected error or every byte of both accounts afterwards. The caller's own slot is not an input, because it must not matter.
It covers our fixture only: one asset, one SOL/USD feed, no open interest and an empty portfolio. All prices are made up.
"""
import importlib.util
import json
from pathlib import Path
import struct
import sys

HERE = Path(__file__).resolve().parent
_spec = importlib.util.spec_from_file_location("m22_reference", HERE.parent / "m22" / "reference.py")       # by path: M12 has the same file names
gate = sys.modules["m22_reference"] = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(gate)

LAYOUT = json.loads((HERE / "layout.json").read_text())
FIELDS = {name: (at, size) for at, size, name in LAYOUT["fields"]}
CERTIFICATE = {name: (at, size) for at, size, name in LAYOUT["portfolio_fields"]}
EPOCHS = ("oracle_epoch", "funding_epoch", "risk_epoch", "asset_set_epoch")
WRAPPER_COMMIT = "121d73ae4320e5539832b96e4b8eb1d0f6c7965d"
ELF_BYTES = 1_456_680
ELFS = {"f6316ec6b4d5c1d57c7ac109aaf49be33fd56539bf02d6ed5be21be528345a8c": "the pinned commit, built as its Cargo.lock says",
        "6afacadef4b755f04fa209030b0874c3e9dd9cdf77a611c7f07ef641e613df9d": "the build that M12 to M17 used, with two dependencies from local folders"}
MAX_PRICE, MAX_AGE, CONF_BPS, MAX_STEPS = 10**12, 30, 50, 4                    # the last three are settings of our market
SHORT, OWNER = "InvalidAccountData", "IllegalOwner"
OVERFLOW, NO_PROGRESS, INVALID, STALE, WIDE, FEED = 15, 22, 26, 27, 28, 29                                       # places in the wrapper's error list
MIRRORED = ("mark_ewma_e6", "mark_ewma_last_slot", "oracle_target_price_e6", "oracle_target_publish_time")


class Refused(Exception):
    pass


def get(market, name, lane=0):
    return int.from_bytes(market[FIELDS[name][0] + 8 * lane:][:min(8, FIELDS[name][1])], "little")


def put(market, name, value):
    at, size = FIELDS[name]
    if name in ("asset.k_long", "asset.k_short"):
        market[at:at + size] = value.to_bytes(size, "little", signed=True)
        return
    market[at:at + min(8, size)] = value.to_bytes(min(8, size), "little")


def read_price(data, owner, now):
    """(price with six decimals, publish time) of one receiver account, by the wrapper's rules and in its order."""
    if owner != gate.RECEIVER:
        raise Refused(OWNER)
    if len(data) < gate.ALLOCATED:
        raise Refused(SHORT)
    if data[:8] != gate.encode()[:8] or data[40] != gate.FULL:
        raise Refused(INVALID)
    price, conf, exponent, published = struct.unpack_from("<qQiq", data, 73)
    if data[41:73].hex() != gate.FEED:
        raise Refused(FEED)
    if price <= 0 or abs(exponent) > 18:
        raise Refused(INVALID)
    if not 0 <= now - published <= MAX_AGE:
        raise Refused(STALE)
    if conf * 10_000 > price * CONF_BPS:
        raise Refused(WIDE)
    scaled = price * 10 ** (exponent + 6) if exponent >= -6 else price // 10 ** -(exponent + 6)
    if scaled >= 2**128:
        raise Refused(OVERFLOW)
    if not 0 < scaled <= MAX_PRICE:
        raise Refused(INVALID)
    return scaled, published


def activate(p, slot):
    """The wrapper keeps the price that funding uses apart from one that starts to count at a later slot."""
    if p["funding_mark_e6"] == 0 and p["mark_ewma_last_slot"] <= slot:
        p["funding_mark_e6"] = p["mark_ewma_e6"]
    if p["funding_mark_pending_e6"] and p["funding_mark_pending_slot"] <= slot:
        since, p["funding_mark_e6"] = p["funding_mark_pending_slot"], p["funding_mark_pending_e6"]
        p["funding_mark_pending_e6"] = p["funding_mark_pending_slot"] = 0
        if p["mark_ewma_last_slot"] > since:
            if p["mark_ewma_last_slot"] <= slot:
                p["funding_mark_e6"] = p["mark_ewma_e6"]
            else:
                p["funding_mark_pending_e6"], p["funding_mark_pending_slot"] = p["mark_ewma_e6"], p["mark_ewma_last_slot"]


def move_mark(p, slot, price, since):
    activate(p, slot)
    if p["funding_mark_e6"]:
        if not p["funding_mark_pending_e6"]:
            if since <= slot:
                p["funding_mark_e6"] = price
            else:
                p["funding_mark_pending_e6"], p["funding_mark_pending_slot"] = price, since
        elif since < p["funding_mark_pending_slot"]:
            raise Refused(19)
        elif since == p["funding_mark_pending_slot"]:
            p["funding_mark_pending_e6"] = price
    p["mark_ewma_e6"], p["mark_ewma_last_slot"] = price, since


def crank(market, portfolio, data, owner, slot, now):
    """(error or None, the market afterwards, the portfolio afterwards)."""
    try:
        return None, *_crank(market, portfolio, data, owner, slot, now)
    except Refused as why:
        return why.args[0], market, portfolio


def certify(market, portfolio):
    """The empty portfolio's health certificate, renewed if a price moved since it was made."""
    out = bytearray(portfolio)
    for epoch in EPOCHS:
        at = CERTIFICATE[f"certificate.cert_{epoch}"][0]
        out[at:at + 8] = get(market, f"market.{epoch}").to_bytes(8, "little")
    out[CERTIFICATE["certificate.valid"][0]] = 1
    return bytes(out)


def _crank(before, portfolio, data, owner, slot, now):
    market = bytearray(before)
    p = {name[8:]: get(market, name) for name in FIELDS if name.startswith("profile.")}
    a = {name[6:]: get(market, name) for name in FIELDS if name.startswith("asset.")}
    start, was = a["slot_last"], dict(p)
    activate(p, start)
    window_over = lambda: slot - p["last_good_oracle_slot"] > p["hybrid_soft_stale_slots"]
    try:
        price, published = read_price(data, owner, now)
        if published < p["oracle_leg_publish_times"]:
            raise Refused(STALE)
        if published == p["oracle_leg_publish_times"] and price != p["oracle_leg_prices_e6"]:
            raise Refused(INVALID)
        if published > p["oracle_leg_publish_times"]:
            p["oracle_leg_publish_times"], p["oracle_leg_prices_e6"], p["last_good_oracle_slot"] = published, price, slot
        if window_over():
            target = p["mark_ewma_e6"]
        else:
            target = p["oracle_target_price_e6"] = price
            p["oracle_target_publish_time"] = published
    except Refused as why:
        if why.args[0] != STALE or not window_over():
            raise
        target = p["mark_ewma_e6"]                      # nothing newer for a while: the wrapper goes on with its own average
    p["oracle_target_price_e6"] = target
    # Without open interest the price reaches its target in one step. Time still moves a few slots for each crank.
    steps, fresh, price, at = min(slot - start, MAX_STEPS), not window_over(), a["effective_price"], start
    changed = a["raw_oracle_target_price"] != target
    for _ in range(steps):
        activate(p, at)
        price, at = target, at + 1
        if fresh and at >= p["last_good_oracle_slot"] and price != p["mark_ewma_e6"]:
            move_mark(p, at - 1, price, at)
        activate(p, at)
    if fresh and price != p["mark_ewma_e6"]:
        move_mark(p, at, price, slot)
    if fresh and price == target:
        p["effective_price_provenance"] = 0
    p["price_move_remainder_bps_num"] = 0
    if changed:
        a["fund_px_last"] = a["effective_price"]
    a.update(effective_price=price, slot_last=at, raw_oracle_target_price=target)
    if price == target:
        a["fund_px_last"] = price
    activate(p, at)
    for name, value in p.items():
        put(market, "profile." + name, value)
    for name in MIRRORED + ("oracle_leg_prices_e6", "oracle_leg_publish_times"):
        put(market, "config." + name, p[name])
    put(market, "config.last_good_oracle_slot", max(get(market, "config.last_good_oracle_slot"), p["last_good_oracle_slot"]))
    moved = price - get(market, "asset.effective_price")
    if moved:                                           # the profit index per unit, for longs and for shorts
        for side, sign in (("long", 1), ("short", -1)):
            index, scale = (int.from_bytes(market[FIELDS[f"asset.{part}_{side}"][0]:][:16], "little", signed=part == "k") for part in "ka")
            put(market, f"asset.k_{side}", index + sign * moved * scale)
            put(market, f"asset.kf_epoch_{side}", at)
    for name in ("effective_price", "slot_last", "raw_oracle_target_price", "fund_px_last"):
        put(market, "asset." + name, a[name])
    put(market, "market.current_slot", slot)
    put(market, "market.slot_last", at)
    put(market, "market.oracle_epoch", get(market, "market.oracle_epoch") + changed)
    renewed = certify(market, portfolio) if at == slot else portfolio                # a market that is still catching up stops before this
    if not steps and not changed and p == was and renewed == portfolio:
        raise Refused(NO_PROGRESS)
    return bytes(market), renewed


def changes(before, after):
    """{field: [before, after]} for every field with a different byte. Raises if a changed byte has no name."""
    out, seen = {}, set()
    for name, (at, size) in FIELDS.items():
        if before[at:at + size] != after[at:at + size]:
            out[name] = [get(before, name), get(after, name)] if before[at + 8:at + size] == after[at + 8:at + size] else ["other bytes"]
        seen.update(range(at, at + size))
    if len(before) != len(after) or any(x != y for i, (x, y) in enumerate(zip(before, after)) if i not in seen):
        raise ValueError("a byte without a name changed")
    return out
