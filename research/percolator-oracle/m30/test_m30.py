"""M30 offline unit, historical-envelope, and adversarial negative-control tests."""
import json
from pathlib import Path
import unittest

from policy_ref import (
    CLASS_CHAINLINK,
    CLASS_PYTH,
    MAX_AGE_SECS,
    MAX_PRICE_E8,
    MIN_PRICE_E8,
    Observation,
    canonical_price_e6,
    evaluate_quorum,
    quorum_error,
    single_source_error,
)

HERE = Path(__file__).resolve().parent
M28 = HERE.parent / "m28"


def good_obs(source_class=CLASS_PYTH, published=1_798_600_000, now=1_798_600_010, price_e8=15_000_000_000, conf_e8=10_000_000, has_conf=True):
    return Observation(
        market_matches=True,
        owner_matches=True,
        feed_matches=True,
        receiver_verified=True,
        has_confidence=has_conf,
        source_class=source_class,
        published=published,
        execution_now=now,
        observed_slot=538_884_990,
        finalized_slot=538_884_985,
        price_e8=price_e8,
        confidence_e8=conf_e8,
    )


class M30SourcePolicyTests(unittest.TestCase):
    def test_valid_two_class_quorum_and_canonical_rounding(self):
        a = good_obs(CLASS_CHAINLINK, price_e8=15_000_000_100, conf_e8=5_000_000, has_conf=True)
        b = good_obs(CLASS_PYTH, price_e8=15_050_000_300, conf_e8=5_000_000, has_conf=True)
        res = evaluate_quorum(False, True, 1_798_599_900, a, b)
        self.assertTrue(res["accepted"])
        self.assertTrue(res["risk_increase_permitted"])
        self.assertEqual(res["quorum_error"], 0)
        expected = ((a.price_e8 + b.price_e8) // 2) // 100
        self.assertEqual(res["canonical_price_e6"], expected)
        self.assertGreaterEqual(expected, min(a.price_e8, b.price_e8) // 100)
        self.assertLessEqual(expected, max(a.price_e8, b.price_e8) // 100)

    def test_single_source_binding_and_verification_negative_controls(self):
        base = good_obs()
        self.assertEqual(single_source_error(True, 100, Observation(**{**base.__dict__, "market_matches": False})), 7001)
        self.assertEqual(single_source_error(True, 100, Observation(**{**base.__dict__, "owner_matches": False})), 7002)
        self.assertEqual(single_source_error(True, 100, Observation(**{**base.__dict__, "feed_matches": False})), 7003)
        self.assertEqual(single_source_error(True, 100, Observation(**{**base.__dict__, "receiver_verified": False})), 7004)

    def test_missing_confidence_explicitly_refused_when_required(self):
        no_conf = good_obs(CLASS_CHAINLINK, has_conf=False, conf_e8=0)
        self.assertEqual(single_source_error(True, 100, no_conf), 7005)
        # Under reference-only (require_conf=False), single source passes check,
        # but confidence-required quorum still refuses risk-increasing permission.
        self.assertEqual(single_source_error(False, 100, no_conf), 0)
        b = good_obs(CLASS_PYTH)
        res = evaluate_quorum(False, True, 100, no_conf, b)
        self.assertFalse(res["accepted"])
        self.assertFalse(res["risk_increase_permitted"])
        self.assertEqual(res["quorum_error"], 7021)

    def test_freshness_boundary_future_zero_and_monotonic_watermark(self):
        now = 1_798_600_100
        # Exact 30s boundary is accepted
        at_30 = good_obs(published=now - MAX_AGE_SECS, now=now)
        self.assertEqual(single_source_error(True, now - 31, at_30), 0)
        # 31s stale is refused
        at_31 = good_obs(published=now - MAX_AGE_SECS - 1, now=now)
        self.assertEqual(single_source_error(True, 100, at_31), 7008)
        # Zero timestamp refused
        self.assertEqual(single_source_error(True, 0, good_obs(published=0, now=now)), 7006)
        # Future timestamp (1s ahead) refused
        self.assertEqual(single_source_error(True, 100, good_obs(published=now + 1, now=now)), 7007)
        # Replay (equal watermark) and older watermark refused
        self.assertEqual(single_source_error(True, at_30.published, at_30), 7009)
        self.assertEqual(single_source_error(True, at_30.published + 5, at_30), 7009)

    def test_price_and_confidence_finite_bounds(self):
        self.assertEqual(single_source_error(True, 100, good_obs(price_e8=MIN_PRICE_E8 - 1)), 7010)
        self.assertEqual(single_source_error(True, 100, good_obs(price_e8=MAX_PRICE_E8 + 1)), 7011)
        self.assertEqual(single_source_error(True, 100, good_obs(conf_e8=MAX_PRICE_E8 + 1)), 7012)
        # 50 bps allowed (50/10000 of 10_000_000 = 50_000); 50_001 refused
        self.assertEqual(single_source_error(True, 100, good_obs(price_e8=10_000_000, conf_e8=50_000)), 0)
        self.assertEqual(single_source_error(True, 100, good_obs(price_e8=10_000_000, conf_e8=50_001)), 7013)

    def test_quorum_circuit_breaker_duplicate_class_and_outlier_deviation(self):
        a = good_obs(CLASS_CHAINLINK, price_e8=10_000_000_000)
        b = good_obs(CLASS_PYTH, price_e8=10_050_000_000)
        # Circuit breaker open refuses
        self.assertEqual(quorum_error(True, True, 100, a, b), 7020)
        # Duplicate source class refused
        dup = good_obs(CLASS_CHAINLINK, price_e8=10_000_000_000)
        self.assertEqual(quorum_error(False, True, 100, a, dup), 7022)
        # Class 0 refused
        zero_cls = good_obs(0, price_e8=10_000_000_000)
        self.assertEqual(quorum_error(False, True, 100, zero_cls, b), 7022)
        # Exact 100 bps (1.00%) spread accepted; 101 bps refused
        at_100 = good_obs(CLASS_PYTH, price_e8=10_100_000_000)
        over_100 = good_obs(CLASS_PYTH, price_e8=10_100_000_001)
        self.assertEqual(quorum_error(False, True, 100, a, at_100), 0)
        self.assertEqual(quorum_error(False, True, 100, a, over_100), 7023)
        self.assertEqual(quorum_error(False, True, 100, over_100, a), 7023)

    def test_recorded_m28_historical_envelopes_chainlink_devnet_and_pyth_mainnet(self):
        # Real recorded Chainlink Devnet capture: confidence interval is unavailable!
        cl_path = M28 / "chainlink-devnet.json"
        pyth_path = M28 / "pyth-mainnet.json"
        self.assertTrue(cl_path.is_file(), "expected m28/chainlink-devnet.json")
        self.assertTrue(pyth_path.is_file(), "expected m28/pyth-mainnet.json")
        cl = json.loads(cl_path.read_text())
        pyth = json.loads(pyth_path.read_text())

        # Verify pinned provenance metadata and recorded rows in Chainlink Devnet capture
        self.assertEqual(cl["network"], "devnet")
        self.assertEqual(cl["store"], "HEvSKofvBgfaexv23kMabbYqxasxU3mQ4ibBMEmJWHny")
        self.assertEqual(cl["feed"], "99B2bTijsU6f1GCT73HmdR7HCFFjGMBcPZY6jZ96ynrR")
        self.assertEqual(len(cl["rows"]), 300)
        cl_slot, cl_time, _ = cl["rows"][0]
        # Chainlink Devnet has no confidence interval -> explicitly NOT qualified under require_conf=True
        cl_obs = good_obs(CLASS_CHAINLINK, published=cl_time, now=cl_time + 2, has_conf=False, conf_e8=0)
        self.assertEqual(single_source_error(True, cl_time - 10, cl_obs), 7005)

        # Verify pinned provenance metadata and recorded rows in Pyth Mainnet capture
        self.assertEqual(pyth["network"], "mainnet")
        self.assertEqual(pyth["store"], "rec5EKMGg6MxZYaMdyBfgwp4d5rB9T1VQH5pJv5LtFJ")
        self.assertEqual(pyth["feed"], "7UVimffxr9ow1uXYxsr4LHAcV58mLzhmwaeKvJ1pjLiE")
        self.assertEqual(len(pyth["rows"]), 95)
        pyth_slot, pyth_time, _ = pyth["rows"][0]
        # Demonstrate that a 52s Pyth gap exceeds MAX_AGE_SECS=30 -> refused with 7008
        stale_pyth = good_obs(CLASS_PYTH, published=pyth_time, now=pyth_time + 52)
        self.assertEqual(single_source_error(True, pyth_time - 10, stale_pyth), 7008)
        self.assertGreater(cl_slot, 0)
        self.assertGreater(pyth_slot, 0)


if __name__ == "__main__":
    unittest.main()
