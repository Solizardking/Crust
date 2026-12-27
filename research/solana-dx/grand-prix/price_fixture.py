"""Offline Pyth-shaped educational record adapter; accepts no live or authenticated price feed."""
from dataclasses import dataclass

@dataclass(frozen=True)
class Quote:
    feed: str
    mantissa: int
    conf: int
    exponent: int
    publish_time: int


def normalize(q: Quote, expected_feed: str, *, now: int, max_age: int = 60) -> dict:
    """Return a fictional fixed-point quote, preserving confidence and precision.

    This is an educational data-format adapter, not a price verifier or oracle.
    Only explicitly named FICT records enter this helper; no authentication claim.
    """
    if not isinstance(q.feed,str) or not q.feed.startswith('FICT:') or q.feed != expected_feed:
        return {'status':'unavailable','reason':'fixture_feed'}
    if any(type(x) is not int for x in (q.mantissa,q.conf,q.exponent,q.publish_time,now,max_age)):
        return {'status':'unavailable','reason':'type'}
    if not (0 < q.mantissa < 2**63 and 0 <= q.conf < 2**64 and -18 <= q.exponent <= 0 and 0 <= max_age <= 3600):
        return {'status':'unavailable','reason':'domain'}
    if not (0 <= q.publish_time <= now and now-q.publish_time <= max_age):
        return {'status':'unavailable','reason':'time'}
    return {'status':'fictional','feed':q.feed,'price_numerator':q.mantissa,'confidence_numerator':q.conf,'denominator':10**(-q.exponent),'publish_time':q.publish_time,'verified':False}
