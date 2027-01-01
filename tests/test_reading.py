"""One form for what we have read about a chain: the state comes from the facts, each time again."""
import itertools
import json
import unittest

from studio import reading, stack_status
from studio.reading import Bad, check, from_block_replay, from_observer, shown, state

NOW = 1_800_000_000
OBSERVER = {"schema": "crust/observer-status/v1", "cluster": "devnet", "server": "rpc", "slot": 1000, "slots_behind": 4, "seconds_since_block": 2, "not_checked": ["which blocks are final"]}
SHADOW = {"schema": reading.SCHEMA, "subject": "crust-bank", "network": "devnet", "evidence": "shadow_replay", "reference": "Agave 4.5.2", "reference_slot": 1004, "slot": 1000,
          "observed_at": NOW, "agreement": "same", "complete": True, "not_checked": []}
RECEIPT = json.loads((reading.ROOT / "research/cv17/block-replay-receipt.json").read_text())


class ReadingTest(unittest.TestCase):
    def test_a_report_is_never_more_than_a_report(self):
        got = from_observer(OBSERVER, NOW)
        self.assertEqual((state(got, NOW), shown(got, NOW)["lag_slots"], got["observed_at"]), ("reported", 4, NOW - 2))
        for field, value in (("agreement", "same"), ("complete", True)):
            with self.assertRaises(Bad):
                check(got | {field: value})

    def test_it_gets_old_by_itself(self):
        got = from_observer(OBSERVER, NOW)
        self.assertEqual([state(got, NOW + later) for later in (58, 59, 86400, -3)], ["reported", "stale", "stale", "stale"])

    def test_missing_or_odd_is_unknown(self):
        odd = ({}, None, [], {"schema": "another"}, OBSERVER | {"slot": None}, OBSERVER | {"slot": True}, OBSERVER | {"slot": "1000"}, OBSERVER | {"slot": -1},
               OBSERVER | {"slots_behind": None}, OBSERVER | {"seconds_since_block": None}, OBSERVER | {"seconds_since_block": 1.5})
        for status in odd:
            with self.subTest(status):
                self.assertEqual(state(from_observer(status, NOW), NOW), "unavailable")
        self.assertEqual(from_observer({}, NOW)["not_checked"], ["anything at all"])

    def test_the_worst_fact_counts(self):
        for change, want in (({}, "same_as_reference"), ({"reference_slot": 1150}, "same_as_reference"), ({"reference_slot": 1151}, "behind"), ({"slot": 1155}, "behind"),
                             ({"observed_at": NOW - 61}, "stale"), ({"observed_at": NOW + 1}, "stale"), ({"complete": False, "not_checked": ["x"]}, "incomplete"), ({"slot": None}, "unavailable"),
                             ({"agreement": "different", "observed_at": NOW - 9999}, "different"), ({"agreement": "not_compared", "complete": False, "not_checked": ["x"]}, "unavailable")):
            with self.subTest(change):
                self.assertEqual(state(SHADOW | change, NOW), want)

    def test_refuses_what_it_does_not_know(self):
        for change in ({"verified": True}, {"state": "same_as_reference"}, {"schema": "crust/reading/v2"}, {"evidence": "trust me"}, {"agreement": "yes"}, {"complete": 1}, {"slot": 1.0},
                       {"slot": True}, {"observed_at": "now"}, {"not_checked": ["x"]}, {"not_checked": "x"}, {"reference": ""}, {"network": None}, {"agreement": "not_compared"}, {"complete": False}):
            with self.subTest(change), self.assertRaises(Bad):
                check(SHADOW | change)
        for field in SHADOW:
            with self.subTest(field), self.assertRaises(Bad):
                check({k: v for k, v in SHADOW.items() if k != field})

    def test_recorded_blocks(self):
        got = from_block_replay(RECEIPT)
        self.assertEqual((state(got, NOW), got["slot"], got["not_checked"]), ("incomplete", 72, ["the hash of the whole bank"]))
        whole = RECEIPT | {"claims": RECEIPT["claims"] | {"whole_bank_hash_computed": True}}
        self.assertEqual(state(from_block_replay(whole), NOW), "same_as_recording")
        for change in ({"same": 167}, {"different": 1}, {"unsupported": 1}, {"transactions": 0, "same": 0}):
            self.assertEqual(state(from_block_replay(whole | {"execution": RECEIPT["execution"] | change}), NOW), "different")

    def test_only_a_live_shadow_can_say_same_as_the_reference(self):
        for evidence, agreement, complete in itertools.product(reading.EVIDENCE, reading.AGREEMENT, (True, False)):
            try:
                found = state(SHADOW | {"evidence": evidence, "agreement": agreement, "complete": complete, "not_checked": [] if complete else ["x"]}, NOW)
            except Bad:
                continue
            self.assertEqual(found == "same_as_reference", (evidence, agreement, complete) == ("shadow_replay", "same", True))

    def test_a_cached_answer_keeps_its_own_time(self):
        self.assertEqual(stack_status.observed(OBSERVER, "2026-12-30T00:00:00Z")["state"], "stale")
        self.assertEqual(stack_status.observed(OBSERVER, stack_status._now())["state"], "reported")

    def test_it_can_do_nothing(self):
        got = shown(SHADOW, NOW)
        self.assertEqual((got["voting"], got["can_sign"]), ("NO-GO", False))
        self.assertLessEqual({state(SHADOW, NOW)}, set(reading.STATES))


if __name__ == "__main__":
    unittest.main()
