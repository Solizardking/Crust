from dataclasses import replace
from hashlib import sha256
from pathlib import Path
import unittest

from qualification import (
    ENVELOPE, MAX_AGE_US, Observation, Rejected, SignerWindow,
    decode_observation, qualify_observation, qualify_signed_sol, verify_envelope,
)

ROOT = Path(__file__).resolve().parent
WIRE = bytes.fromhex((ROOT / "pyth_protocol_vector.hex").read_text())
VECTOR_SHA256 = "7d4d2aa35155334793a59584d6c57405f518ee221736185c96629543445434b0"
VECTOR_TIME = 1_771_339_368_200_000
VECTOR_KEY = bytes.fromhex("80efc1f480c5615af3fb673d42287e993da9fbc3506b6e41dfa32950820c2e6c")
VECTOR_TRUST = (SignerWindow(VECTOR_KEY, VECTOR_TIME, VECTOR_TIME + 1),)
SOL = Observation(6, 1, VECTOR_TIME, VECTOR_TIME - 1, 12_345_699_999, 1_000, -8, 3)


class QualificationTests(unittest.TestCase):
    def test_pyth_sdk_vector_authenticates_but_does_not_qualify(self):
        self.assertEqual(sha256(WIRE).hexdigest(), VECTOR_SHA256)
        payload = verify_envelope(WIRE, VECTOR_TRUST, VECTOR_TIME)
        self.assertEqual(
            decode_observation(payload),
            Observation(1, 3, VECTOR_TIME, VECTOR_TIME, 6_713_436_287_632,
                        1_500_580_860, -8, 18),
        )
        with self.assertRaisesRegex(Rejected, "SOL/USD"):
            qualify_signed_sol(WIRE, VECTOR_TRUST, VECTOR_TIME, 0)

    def test_envelope_and_signer_refusals(self):
        for label, wire, trust, now in (
            ("short", WIRE[:101], VECTOR_TRUST, VECTOR_TIME),
            ("trailing", WIRE + b"\0", VECTOR_TRUST, VECTOR_TIME),
            ("bad magic", bytes(4) + WIRE[4:], VECTOR_TRUST, VECTOR_TIME),
            ("tampered body", WIRE[:-1] + bytes([WIRE[-1] ^ 1]), VECTOR_TRUST, VECTOR_TIME),
            ("tampered signature", WIRE[:4] + bytes([WIRE[4] ^ 1]) + WIRE[5:], VECTOR_TRUST, VECTOR_TIME),
            ("untrusted", WIRE, (), VECTOR_TIME),
            ("not yet valid", WIRE, VECTOR_TRUST, VECTOR_TIME - 1),
            ("expired", WIRE, VECTOR_TRUST, VECTOR_TIME + 1),
            ("signed before activation", WIRE,
             (SignerWindow(VECTOR_KEY, VECTOR_TIME + 1, VECTOR_TIME + 2),), VECTOR_TIME + 1),
        ):
            with self.subTest(label=label), self.assertRaises(Rejected):
                verify_envelope(wire, trust, now)

    def test_payload_structure_refusals(self):
        payload = WIRE[ENVELOPE.size:]
        # First property starts at offset 19. The second starts nine bytes later.
        for label, bad in (
            ("multiple feeds", payload[:13] + b"\x02" + payload[14:]),
            ("unknown property", payload[:19] + b"\xff" + payload[20:]),
            ("duplicate property", payload[:28] + b"\x00" + payload[29:]),
            ("missing update time", payload[:-10][:18] + b"\x0c" + payload[19:-10]),
            ("bad option", payload[:-9] + b"\x02" + payload[-8:]),
            ("trailing", payload + b"\0"),
        ):
            with self.subTest(label=label), self.assertRaises(Rejected):
                decode_observation(bad)
        for cut in range(len(payload)):
            with self.subTest(cut=cut), self.assertRaises(Rejected):
                decode_observation(payload[:cut])

    def test_sol_policy(self):
        self.assertEqual(qualify_observation(SOL, VECTOR_TIME, 0), 123_456_999)
        edge = replace(SOL, publish_us=VECTOR_TIME - MAX_AGE_US,
                       price=100_000, confidence=500)
        self.assertEqual(qualify_observation(edge, VECTOR_TIME, 0), 1000)
        for label, obs, cursor in (
            ("different feed", replace(SOL, feed_id=1), 0),
            ("different channel", replace(SOL, channel=3), 0),
            ("different exponent", replace(SOL, exponent=-9), 0),
            ("stale carry forward", replace(edge, publish_us=edge.publish_us - 1), 0),
            ("future aggregate", replace(SOL, aggregate_us=VECTOR_TIME + 1), 0),
            ("future observation", replace(SOL, publish_us=VECTOR_TIME + 1), 0),
            ("missing observation time", replace(SOL, publish_us=0), 0),
            ("replay", SOL, SOL.publish_us),
            ("older", SOL, SOL.aggregate_us),
            ("wide confidence", replace(edge, confidence=501), 0),
            ("missing confidence", replace(SOL, confidence=0), 0),
            ("missing price", replace(SOL, price=0), 0),
            ("negative price", replace(SOL, price=-1), 0),
            ("insufficient publishers", replace(SOL, publishers=2), 0),
            ("above E6 limit", replace(SOL, price=100_000_000_000_100), 0),
        ):
            with self.subTest(label=label), self.assertRaises(Rejected):
                qualify_observation(obs, VECTOR_TIME, cursor)


if __name__ == "__main__":
    unittest.main()
