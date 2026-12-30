#!/usr/bin/env python3
"""Offline unittest suite. Run: python3 -m unittest -v (in this directory)."""
import unittest

from check_receiver_provenance import (
    DISCRIMINATOR,
    LEGACY_RECEIVER_PROGRAM_ID,
    CheckError,
    build_fixture,
    parse,
    parse_layout_only,
    validate,
)

OWNER = LEGACY_RECEIVER_PROGRAM_ID  # strict policy requires owner metadata

NOW = 1_767_225_610  # fixture publish_time + 10s


class TestLayout(unittest.TestCase):
    def test_discriminator_computed(self):
        self.assertEqual(DISCRIMINATOR.hex(), "22f123639d7ef4cd")

    def test_full_layout_offsets_and_size(self):
        data = build_fixture()
        self.assertEqual(len(data), 133)
        u = parse(data)
        self.assertEqual(u.message_offset, 41)
        self.assertEqual(u.verification_level, "Full")
        self.assertIsNone(u.num_signatures)
        self.assertEqual(u.posted_slot, 400_000_000)
        self.assertAlmostEqual(u.scaled_price(), 200.00)

    def test_partial_layout_shifts_message_by_one(self):
        data = build_fixture(verification="Partial", num_signatures=5)
        self.assertEqual(len(data), 134)
        u = parse(data)
        self.assertEqual(u.message_offset, 42)
        self.assertEqual(u.num_signatures, 5)
        # Same field values decode identically despite the extra byte.
        self.assertEqual(u.price, parse(build_fixture()).price)
        self.assertEqual(u.feed_id_hex, parse(build_fixture()).feed_id_hex)

    def test_zero_padding_tolerated_nonzero_rejected(self):
        parse(build_fixture() + b"\x00" * 7)
        with self.assertRaises(CheckError):
            parse(build_fixture() + b"\x01")


class TestPolicy(unittest.TestCase):
    def test_valid_fixture_passes(self):
        u = validate(build_fixture(), now=NOW, owner=LEGACY_RECEIVER_PROGRAM_ID)
        self.assertEqual(u.exponent, -8)

    def test_wrong_owner_rejected(self):
        with self.assertRaises(CheckError):
            validate(build_fixture(), now=NOW, owner="11111111111111111111111111111111")

    def test_wrong_discriminator_rejected(self):
        with self.assertRaises(CheckError):
            validate(build_fixture(discriminator=b"\x00" * 8), now=NOW, owner=OWNER)

    def test_wrong_feed_rejected(self):
        with self.assertRaises(CheckError):
            validate(build_fixture(feed_id_hex="00" * 32), now=NOW, owner=OWNER)

    def test_partial_rejected_when_full_required(self):
        with self.assertRaises(CheckError):
            validate(build_fixture(verification="Partial"), now=NOW, owner=OWNER)
        # ...but explicitly opting into Partial is a visible policy choice.
        validate(build_fixture(verification="Partial"), now=NOW, require_full=False, owner=OWNER)

    def test_stale_and_boundary(self):
        validate(build_fixture(), now=NOW + 20, maximum_age=30, owner=OWNER)  # age exactly 30
        with self.assertRaises(CheckError):
            validate(build_fixture(), now=NOW + 21, maximum_age=30, owner=OWNER)

    def test_future_rejected(self):
        with self.assertRaises(CheckError):
            validate(build_fixture(publish_time=NOW + 1, prev_publish_time=NOW), now=NOW, owner=OWNER)

    def test_truncated_rejected(self):
        for cut in (0, 8, 40, 41, 100, 132):
            with self.assertRaises(CheckError, msg=f"cut={cut}"):
                validate(build_fixture()[:cut], now=NOW, owner=OWNER)

    def test_prev_must_precede_publish(self):
        with self.assertRaises(CheckError):
            validate(build_fixture(prev_publish_time=1_767_225_600), now=NOW, owner=OWNER)

    def test_conf_exponent_slot_sanity(self):
        with self.assertRaises(CheckError):
            validate(build_fixture(conf=1_000_000_000), now=NOW, owner=OWNER)
        with self.assertRaises(CheckError):
            validate(build_fixture(exponent=-6), now=NOW, owner=OWNER)
        with self.assertRaises(CheckError):
            validate(build_fixture(posted_slot=0), now=NOW, owner=OWNER)
        with self.assertRaises(CheckError):
            validate(build_fixture(), now=NOW, current_slot=399_999_999, owner=OWNER)

    def test_missing_owner_rejected_regression(self):
        # Maintainer revision (PR #1212 review): strict policy must require
        # owner metadata. Valid bytes without an owner must fail closed.
        for kwargs in ({}, {"owner": None}, {"owner": ""}, {"owner": "   "}):
            with self.subTest(kwargs=kwargs):
                with self.assertRaises(CheckError):
                    validate(build_fixture(), now=NOW, **kwargs)
        # Same bytes pass once a valid owner is supplied.
        validate(build_fixture(), now=NOW, owner=OWNER)

    def test_layout_only_parser_is_explicitly_separate(self):
        # parse_layout_only decodes bytes with no owner/authenticity check;
        # that separation is intentional and must not imply validation.
        u = parse_layout_only(build_fixture())
        self.assertEqual(u.verification_level, "Full")
        self.assertIs(parse, parse_layout_only)
        with self.assertRaises(CheckError):
            validate(build_fixture(), now=NOW)  # no owner: strict policy refuses

    def test_unknown_verification_variant_rejected(self):
        data = bytearray(build_fixture())
        data[40] = 2
        with self.assertRaises(CheckError):
            parse(bytes(data))


if __name__ == "__main__":
    unittest.main()
