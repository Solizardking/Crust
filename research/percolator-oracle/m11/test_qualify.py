"""All readings and feed IDs in these tests are fictional."""
import copy
import unittest
from qualify import evaluate

NOW = 1_800_000_000_000_000
ENTITLEMENT = {"channel": "real_time", "symbols": ["Crypto.SOL/USD"]}
BINDING = {"symbol": "Crypto.SOL/USD", "feed_id": 42, "channel": "real_time",
           "feed_id_independently_reviewed": True, "instrument_type": "crypto",
           "max_age_us": 30_000_000, "max_confidence_bps": 100,
           "min_publishers": 3}
PAYLOAD = {"parsed": {"timestampUs": str(NOW), "priceFeeds": [{"priceFeedId": 42,
    "price": "15000000000", "exponent": -8, "confidence": 50000000,
    "publisherCount": 5, "feedUpdateTimestamp": NOW,
    "marketSession": "regular", "updateMarketSession": "regular"}]}}

class CandidateTests(unittest.TestCase):
    def test_preview_never_authorizes(self):
        r = evaluate(PAYLOAD, BINDING, ENTITLEMENT, NOW)
        self.assertTrue(r["locally_consistent"])
        self.assertEqual(r["preview"]["price_e6"], 150000000)
        self.assertFalse(r["signature_verified"])
        self.assertFalse(r["eligible_for_financial_execution"])
        self.assertFalse(r["suitable_for_onchain_publication"])
        self.assertEqual(r, evaluate(copy.deepcopy(PAYLOAD), copy.deepcopy(BINDING), ENTITLEMENT, NOW))

    def test_fail_closed_cases(self):
        cases = [
            ("stale_actual_feed_update", lambda p,b,e: p["parsed"]["priceFeeds"][0].update(feedUpdateTimestamp=NOW-31_000_000)),
            ("feed_timestamp_from_future", lambda p,b,e: p["parsed"]["priceFeeds"][0].update(feedUpdateTimestamp=NOW+1_000_000)),
            ("envelope_from_future", lambda p,b,e: p["parsed"].update(timestampUs=str(NOW+1_000_000))),
            ("missing_or_duplicate_feed", lambda p,b,e: p["parsed"]["priceFeeds"].append(dict(p["parsed"]["priceFeeds"][0]))),
            ("missing_or_duplicate_feed", lambda p,b,e: p["parsed"]["priceFeeds"][0].update(priceFeedId=43)),
            ("insufficient_publishers", lambda p,b,e: p["parsed"]["priceFeeds"][0].update(publisherCount=2)),
            ("confidence_too_wide", lambda p,b,e: p["parsed"]["priceFeeds"][0].update(confidence=900000000)),
            ("invalid_or_missing_payload_fields", lambda p,b,e: p["parsed"]["priceFeeds"][0].pop("price")),
            ("invalid_or_missing_payload_fields", lambda p,b,e: p["parsed"]["priceFeeds"][0].update(price="-1")),
            ("not_in_reported_entitlement", lambda p,b,e: e.update(symbols=[])),
            ("feed_mapping_not_reviewed", lambda p,b,e: b.update(feed_id_independently_reviewed=False)),
            ("channel_not_qualified", lambda p,b,e: b.update(channel="fixed_rate@200ms")),
            ("ignored_invalid_feed", lambda p,b,e: p.update(ignoredInvalidFeedIds={"unknownIds":[111]})),
            ("price_e6_overflow_or_zero", lambda p,b,e: p["parsed"]["priceFeeds"][0].update(exponent=18)),
            ("missing_market_session", lambda p,b,e: p["parsed"]["priceFeeds"][0].pop("marketSession")),
            ("equity_outside_regular_session", lambda p,b,e: (b.update(instrument_type="equity"),p["parsed"]["priceFeeds"][0].update(marketSession="closed"))),
        ]
        for expected, mutate in cases:
            with self.subTest(expected=expected):
                p,b,e = copy.deepcopy(PAYLOAD),copy.deepcopy(BINDING),copy.deepcopy(ENTITLEMENT)
                mutate(p,b,e)
                r = evaluate(p,b,e,NOW)
                self.assertFalse(r["locally_consistent"])
                self.assertIn(expected, r["rejection_reasons"])
                self.assertIsNone(r["preview"])
                self.assertFalse(r["eligible_for_financial_execution"])

    def test_rounding_and_overflow(self):
        p=copy.deepcopy(PAYLOAD)
        p["parsed"]["priceFeeds"][0].update(price="15000000051")
        self.assertEqual(evaluate(p,BINDING,ENTITLEMENT,NOW)["preview"]["price_e6"],150000001)
        p["parsed"]["priceFeeds"][0].update(exponent=-18,price="1",confidence=0)
        self.assertIn("price_e6_overflow_or_zero",evaluate(p,BINDING,ENTITLEMENT,NOW)["rejection_reasons"])

if __name__ == "__main__":
    unittest.main()
