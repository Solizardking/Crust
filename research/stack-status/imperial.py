"""Reads Imperial's public SOL perpetual market: price, funding, order book. Read only.

Imperial is a separate exchange for real money. We are not affiliated with it. Nothing here goes into the price or the rules of our own test
market, and nothing here places an order: there is no wallet and no key. What a trade would cost is our own sum over the public book and not a
quote from Imperial, which it only gives to a wallet.
"""
from decimal import Decimal, InvalidOperation
import json
import time
import urllib.error
import urllib.request

from collector import NoRedirect, Unseen

BASE, ASSET = "https://api.imperial.trade/api/v1", "SOL"
SIZES, FEE_BPS = (1_000, 10_000, 100_000), Decimal(1)                          # US dollars; Imperial's documented fee, taken on opening and again on closing
EVERY, SLOWLY, OLD, MAX_REPLY = 15, 300, 60, 4 * 1024 * 1024
NOTE = "Our own sum over Imperial's public book, with its documented fee of 0.01%. Not a quote and not an offer."


def fetch(path, opened=urllib.request.build_opener(NoRedirect).open):
    try:
        with opened(urllib.request.Request(BASE + path, headers={"user-agent": "crust-stack-status", "accept": "application/json"}), timeout=8) as reply:
            text = reply.read(MAX_REPLY + 1)
        if len(text) > MAX_REPLY:
            raise Unseen("the answer is too long")
        return json.loads(text, parse_float=Decimal, parse_int=Decimal)
    except urllib.error.HTTPError as error:
        raise Unseen(f"Imperial answered HTTP {error.code}") from None
    except (OSError, ValueError, InvalidOperation, RecursionError):
        raise Unseen("Imperial did not answer") from None


def number(value, positive=True):
    if not isinstance(value, Decimal) or not value.is_finite() or abs(value) > 10**15 or (positive and value <= 0):
        raise Unseen("a number is missing or has another form")
    return value


def side(levels, rising):
    found = [(number(level["price"]), number(level["size"])) for level in levels[:1_000]]
    if not found or any((a[0] >= b[0]) if rising else (a[0] <= b[0]) for a, b in zip(found, found[1:])):
        raise Unseen("the order book is empty or out of order")
    return found


def cost(levels, mid, dollars):
    """What it costs to open a position of this size: the distance from the middle price, and the fee. None if the shown book is too small."""
    left, size = Decimal(dollars), Decimal(0)
    for price, there in levels:
        taken = min(left, price * there)
        size, left = size + taken / price, left - taken
        if not left:
            break
    if left:
        return None
    average = dollars / size
    slip, fee = abs(average - mid) * size, dollars * FEE_BPS / 10_000
    return {"average_price": plain(average, 4), "slippage_usd": plain(slip, 2), "fee_usd": plain(fee, 2), "total_usd": plain(slip + fee, 2)}


def plain(value, places):
    return f"{value:.{places}f}"


def market(book, now):
    try:
        if book["market"] != ASSET:
            raise Unseen("this is another market")
        asks, bids, stats = side(book["asks"], True), side(book["bids"], False), book["stats"]
        if asks[0][0] <= bids[0][0]:
            raise Unseen("the order book is crossed")
        age = Decimal(int(now * 1000)) - number(book["snapshotAtMs"]) + number(book["bookAgeMs"], False)
        if not -5_000 <= age <= OLD * 1000:
            raise Unseen("the order book is old")
        if type(book["halt"]["halted"]) is not bool:
            raise Unseen("it does not say whether trading is halted")
        mid = (asks[0][0] + bids[0][0]) / 2
        return {"mid": plain(mid, 4), "mark": plain(number(stats["markPrice"]), 4), "index": plain(number(stats["indexPrice"]), 4), "spread_bps": plain((asks[0][0] - bids[0][0]) / mid * 10_000, 2),
                "funding_percent_per_hour": plain(number(stats["imperialFundingRate1hPct"], False), 6), "halted": book["halt"]["halted"], "book_at": int(book["snapshotAtMs"]) // 1000,
                "open": [{"usd": str(dollars), "long": cost(asks, mid, dollars), "short": cost(bids, mid, dollars)} for dollars in SIZES]}
    except (KeyError, TypeError, IndexError, AttributeError):
        raise Unseen("the answer has another form") from None


def totals(markets):
    try:
        one = next(one for one in markets if one["symbol"] == ASSET)
        return {"volume_24h_usd": plain(number(one["volume24hUsd"], False), 0), "max_leverage": plain(number(one["maxLeverage"]), 0), "markets": len(markets)}
    except (KeyError, TypeError, StopIteration):
        raise Unseen("the list of markets has another form") from None


def distance(ours, mid):
    """How far our test market's price is from Imperial's middle, in hundredths of a percent."""
    return plain((Decimal(ours) / 10**6 / Decimal(mid) - 1) * 10_000, 1) if ours else None


class Imperial:
    def __init__(self, ask=fetch, clock=time.time):
        self.ask, self.clock, self.market, self.totals, self.why, self.seen_at, self.next_totals = ask, clock, None, None, "not read yet", None, 0

    def read(self):
        now = self.clock()
        try:
            self.market, self.why = market(self.ask(f"/armada/orderbook?asset={ASSET}"), now), None
            self.seen_at = int(now)
        except Unseen as error:
            self.market, self.why = None, str(error)
        if now >= self.next_totals:
            self.next_totals = now + SLOWLY
            try:
                self.totals = totals(self.ask("/armada/markets"))
            except Unseen:
                self.totals = None

    def answer(self, ours):
        fresh = self.market is not None and self.clock() - self.seen_at <= OLD
        found = self.market if fresh else None
        return {"id": "sol-perp-imperial", "venue": "Imperial", "url": "https://imperial.trade", "real_money": True, "affiliated": False, "used_by_our_market": False, "status": "live" if fresh else "unavailable",
                "why": None if fresh else self.why or "the last answer is old", "observed_at": self.seen_at if fresh else None, "market": found, "totals": self.totals if fresh else None,
                "our_price_differs_bps": distance(ours, found["mid"]) if found else None, "note": NOTE}

    def run(self, stop):
        while not stop.is_set():
            self.read()
            stop.wait(EVERY)
