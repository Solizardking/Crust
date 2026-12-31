"""M30 bounded multi-provider oracle source identity, freshness & quorum policy reference.

Mirrors source_policy.crust and SourcePolicy.lean 1:1.
Offline deterministic reference only; never contacts RPC or switches live sources.
"""
from dataclasses import dataclass

MIN_PRICE_E8 = 100
MAX_PRICE_E8 = 1_000_000_000_000
MAX_AGE_SECS = 30
MAX_CONF_BPS = 50
MAX_DEVIATION_BPS = 100

CLASS_CHAINLINK = 1
CLASS_PYTH = 2
CLASS_EXCHANGE_REF = 3  # Reference-only unless authenticated receiver path exists


@dataclass(frozen=True)
class Observation:
    market_matches: bool
    owner_matches: bool
    feed_matches: bool
    receiver_verified: bool
    has_confidence: bool
    source_class: int
    published: int
    execution_now: int
    observed_slot: int
    finalized_slot: int
    price_e8: int
    confidence_e8: int


def single_source_error(require_conf: bool, last_accepted: int, o: Observation) -> int:
    if not o.market_matches:
        return 7001
    if not o.owner_matches:
        return 7002
    if not o.feed_matches:
        return 7003
    if not o.receiver_verified:
        return 7004
    if require_conf and not o.has_confidence:
        return 7005
    if o.published == 0:
        return 7006
    if o.published > o.execution_now:
        return 7007
    if o.execution_now - o.published > MAX_AGE_SECS:
        return 7008
    if o.published <= last_accepted:
        return 7009
    if o.price_e8 < MIN_PRICE_E8:
        return 7010
    if o.price_e8 > MAX_PRICE_E8:
        return 7011
    if o.has_confidence and o.confidence_e8 > MAX_PRICE_E8:
        return 7012
    if o.has_confidence and o.confidence_e8 * 10_000 > o.price_e8 * MAX_CONF_BPS:
        return 7013
    return 0


def quorum_error(
    circuit_open: bool,
    require_conf: bool,
    last_accepted: int,
    a: Observation,
    b: Observation,
) -> int:
    err_a = single_source_error(require_conf, last_accepted, a)
    err_b = single_source_error(require_conf, last_accepted, b)
    if circuit_open:
        return 7020
    if err_a != 0 or err_b != 0:
        return 7021
    if a.source_class == 0 or b.source_class == 0 or a.source_class == b.source_class:
        return 7022
    if a.price_e8 >= b.price_e8 and (a.price_e8 - b.price_e8) * 10_000 > b.price_e8 * MAX_DEVIATION_BPS:
        return 7023
    if b.price_e8 > a.price_e8 and (b.price_e8 - a.price_e8) * 10_000 > a.price_e8 * MAX_DEVIATION_BPS:
        return 7023
    return 0


def canonical_price_e6(price_a: int, price_b: int) -> int:
    return ((price_a + price_b) // 2) // 100


def evaluate_quorum(
    circuit_open: bool,
    require_conf: bool,
    last_accepted: int,
    a: Observation,
    b: Observation,
) -> dict:
    err_a = single_source_error(require_conf, last_accepted, a)
    err_b = single_source_error(require_conf, last_accepted, b)
    qerr = quorum_error(circuit_open, require_conf, last_accepted, a, b)
    accepted = qerr == 0
    return {
        "accepted": accepted,
        "risk_increase_permitted": accepted,
        "quorum_error": qerr,
        "err_a": err_a,
        "err_b": err_b,
        "canonical_price_e6": canonical_price_e6(a.price_e8, b.price_e8) if accepted else None,
        "new_watermark": min(a.published, b.published) if accepted else last_accepted,
    }
