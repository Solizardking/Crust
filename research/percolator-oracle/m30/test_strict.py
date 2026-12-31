"""The strict reader against the real passports, and against each of them with one thing changed and a new digest."""
import copy
import importlib.util
import json
from pathlib import Path
import unittest

HERE = Path(__file__).resolve().parent
spec = importlib.util.spec_from_file_location("m30_strict", HERE / "passport/strict.py")
strict = importlib.util.module_from_spec(spec)
spec.loader.exec_module(strict)
PUBLISHED = strict.read((HERE / "passport/passports.json").read_text("utf-8"))
PRICE = next(p for p in PUBLISHED if p["kind"] == "oracle_observation")
STEPS = [p for p in PUBLISHED if p["kind"] == "market_transition"]
STEP = next(p for p in STEPS if p["status"] == "verified_scoped")

# What one passport alone cannot show. `passports.py check` runs everything again and does.
ONLY_A_NEW_RUN_SHOWS = {
    ("slot",), ("payload", "compute_units"), ("payload", "read"), ("source_identities", 0, "account_sha256"), ("source_identities", 1, "account_sha256"),
    ("timestamp_utc",), ("payload", "step"), ("payload", "accounts_sha256_before"), ("payload", "accounts_sha256_after"),
}


def seal(record):
    return {**record, "digest_sha256": strict.digest(record)}


def places(value, at=()):
    """Every value in a passport, and where it stands."""
    if at:
        yield at, value
    for key, inner in value.items() if isinstance(value, dict) else enumerate(value) if isinstance(value, list) else ():
        yield from places(inner, (*at, key))


def changed(record, at, do):
    record = copy.deepcopy(record)
    inner = record
    for key in at[:-1]:
        inner = inner[key]
    do(inner, at[-1])
    return seal(record)


def another(value):
    """Of the same kind and in the right form, but not the same."""
    if isinstance(value, bool):
        return not value
    if isinstance(value, int):
        return value + 1
    if value is None:
        return "0123456789abcdef" * 4
    if isinstance(value, str):
        if strict.HEX.fullmatch(value):
            return ("1" if value[0] == "0" else "0") + value[1:]
        if value.endswith("Z") and value[:2] == "20":
            return value[:-2] + ("0" if value[-2] != "0" else "1") + "Z"
        return value + "x"
    return None


class Strict(unittest.TestCase):
    def test_all_published_passports_are_accepted(self):
        self.assertEqual(strict.all_problems(PUBLISHED), [])
        self.assertEqual(len(PUBLISHED), 45)

    def test_nothing_may_be_left_out(self):
        for record in (PRICE, STEP):
            for at, _ in places(record):
                self.assertTrue(strict.problems(changed(record, at, lambda inner, key: inner.pop(key)) if at != ("digest_sha256",) else {k: v for k, v in record.items() if k != "digest_sha256"}), at)

    def test_nothing_unknown_may_be_added(self):
        for record in (PRICE, STEP):
            self.assertTrue(strict.problems(seal({**record, "note": "x"})))
            for at, value in places(record):
                if isinstance(value, dict):
                    self.assertTrue(strict.problems(changed(record, at, lambda inner, key: inner[key].update(note="x"))), at)
                if isinstance(value, list):
                    self.assertTrue(strict.problems(changed(record, at, lambda inner, key: inner[key].append("audited"))), at)

    def test_every_other_value_is_refused_or_named_as_beyond_this_reader(self):
        missed = set()
        for record in (PRICE, STEP):
            for at, value in places(record):
                if at != ("digest_sha256",) and not isinstance(value, (dict, list)) and not strict.problems(changed(record, at, lambda inner, key: inner.__setitem__(key, another(value)))):
                    missed.add(at)
        self.assertEqual(missed, ONLY_A_NEW_RUN_SHOWS)
        # The time of a price is held by the ages of its reports; that of a step by nothing in it.
        self.assertTrue(strict.problems(changed(PRICE, ("timestamp_utc",), lambda inner, key: inner.__setitem__(key, another(inner[key])))))

    def test_a_value_of_another_kind_is_refused_everywhere(self):
        for record in (PRICE, STEP):
            for at, value in places(record):
                for wrong in (None, True, 1.0, -1, 2**64, "", [], {}, [[]]):
                    if at != ("digest_sha256",) and not strict.same(wrong, value) and at != ("payload", "accounts_sha256_before") or (at[-1] == "accounts_sha256_before" and wrong is not None):
                        self.assertTrue(strict.problems(changed(record, at, lambda inner, key: inner.__setitem__(key, wrong))), (at, wrong))
        for wrong in (None, 1, "x", [], True):
            self.assertTrue(strict.problems(wrong))
            self.assertTrue(strict.all_problems([wrong]))

    def test_typed_hashes_and_flags_are_no_evidence(self):
        for value in ("a" * 64, "0" * 64, "ab" * 32):
            self.assertFalse(strict.hashed(value))
        lies = [
            (PRICE, ("source_identities", 1, "confidence_available"), True), (PRICE, ("source_identities", 0, "confidence_available"), 1),
            (PRICE, ("require_confidence",), True), (PRICE, ("status",), "verified_scoped"), (PRICE, ("cluster",), "devnet"),
            (STEP, ("cluster",), "devnet"), (STEP, ("source_identities", 0, "provider"), "pyth"), (STEP, ("is_blanket_certification",), True),
        ]
        for record, at, value in lies:
            self.assertTrue(strict.problems(changed(record, at, lambda inner, key: inner.__setitem__(key, value))), at)

    def test_an_old_price_is_refused_even_when_its_ages_add_up(self):
        old = copy.deepcopy(PRICE)
        report = old["source_identities"][0]
        report["published_at"] -= 31
        report["age_seconds"] += 31
        self.assertIn("a report is too old", strict.problems(seal(old)))

    def test_parts_of_one_kind_do_not_pass_in_the_other(self):
        for name in strict.FIELDS - {"schema", "is_blanket_certification", "digest_sha256", "slot", "timestamp_utc", "status"}:
            for one, two in ((PRICE, STEP), (STEP, PRICE)):
                if not strict.same(one[name], two[name]):
                    self.assertTrue(strict.problems(seal({**one, name: two[name]})), name)

    def test_the_list_has_to_be_one_story(self):
        self.assertTrue(strict.all_problems([]))
        self.assertTrue(strict.all_problems(PUBLISHED + [STEPS[-1]]))
        self.assertTrue(strict.all_problems(STEPS[1:]))
        self.assertTrue(strict.all_problems(STEPS[:3] + STEPS[4:]))
        self.assertTrue(strict.all_problems([STEPS[1], STEPS[0], *STEPS[2:]]))
        prices = [p for p in PUBLISHED if p["kind"] == "oracle_observation"]
        self.assertTrue(strict.all_problems(prices[::-1]))

    def test_the_two_samples_of_m33_are_refused(self):
        """Their policy hashes are 64 times one letter. M33's own reader accepts that; this is why there is a strict one."""
        for letter, record in (("a", PRICE), ("b", STEP)):
            self.assertTrue(strict.problems(seal({**record, "policy_sha256": letter * 64})))

    def test_text_that_two_readers_could_read_differently(self):
        for text in ('{"a": 1, "a": 2}', '[NaN]', '[Infinity]'):
            with self.assertRaises(ValueError):
                strict.read(text)


if __name__ == "__main__":
    unittest.main()
