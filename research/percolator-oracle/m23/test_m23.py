import copy
import json
from pathlib import Path
import struct
import sys
import unittest

HERE = Path(__file__).parent
sys.path[:0] = [str(HERE), str(HERE.parent / "m22")]
import evidence                 # noqa: E402
import reference                # noqa: E402

CAPTURE, RECEIPT = (json.loads((HERE / f"{n}.json").read_text(encoding="utf-8")) for n in ("capture", "receipt"))
DATA = {name: bytes.fromhex(a["data"]) for name, a in CAPTURE["accounts"].items()}
WRITE, POST = (bytes.fromhex(CAPTURE["write"][k]) for k in ("write_encoded_vaa", "post_update"))
PUBLISHED = RECEIPT["price"]["publish_time"]


def flipped(data, at):
    return data[:at] + bytes([data[at] ^ 1]) + data[at + 1:]


class M23(unittest.TestCase):
    def refused(self, change, **options):
        capture = copy.deepcopy(CAPTURE)
        change(capture)
        with self.assertRaises(evidence.Refused) as found:
            evidence.check(capture, **options)
        return str(found.exception)

    def account(self, name, data, why):
        self.assertEqual(self.refused(lambda c: c["accounts"][name].update(data=data.hex())), why)

    def write(self, data, why):
        self.assertEqual(self.refused(lambda c: c["write"].update(write_encoded_vaa=data.hex())), why)

    def test_the_receipt_is_current(self):
        self.assertEqual(evidence.check(CAPTURE), RECEIPT)

    def test_solana_checks_each_signature(self):
        index, keys, _ = evidence.signer_set(DATA["signers"])
        self.assertEqual(evidence.signed(WRITE, index, keys)[2], RECEIPT["core"]["signed_by"])
        body = evidence.hashed(WRITE[16 + 6 + 66 * WRITE[21]:])
        for n in range(WRITE[21]):
            signature = WRITE[23 + 66 * n:88 + 66 * n]
            for key in keys:
                self.assertEqual(evidence.recovers(key, signature, body), key == keys[WRITE[22 + 66 * n]])

    def test_a_changed_signed_message_is_refused(self):
        body = 22 + 66 * WRITE[21]
        for at in range(body, len(WRITE), 7):
            self.write(flipped(WRITE, at), "a wrong signature of signer 0")
        for n in range(WRITE[21]):
            self.write(flipped(WRITE, 30 + 66 * n), f"a wrong signature of signer {n}")

    def test_fewer_or_repeated_signers_are_refused(self):
        rows = [WRITE[22 + 66 * n:88 + 66 * n] for n in range(3)]
        end = WRITE[88 + 66 * 2:]
        for chosen, why in ((rows[:2], "too few signatures"), ([rows[0], rows[0], rows[1]], "signers out of order, twice or unknown"), (rows[::-1], "signers out of order, twice or unknown"),
                            ([*rows[:2], b"\5" + rows[2][1:]], "signers out of order, twice or unknown"), ([*rows[:2], b"\4" + rows[2][1:]], "a wrong signature of signer 4")):
            vaa = WRITE[16:21] + bytes([len(chosen)]) + b"".join(chosen) + end
            self.write(WRITE[:12] + struct.pack("<I", len(vaa)) + vaa, why)

    def test_a_changed_price_is_refused(self):
        for at in (13, 45, 53, 61, 65, 73, 81, 89, 105):        # each field, and the path
            self.assertEqual(self.refused(lambda c, at=at: c["write"].update(post_update=flipped(POST, at).hex())), "a price that is not under the signed root")
        for at in (41, 73, 81, 89, 93, 101, 109, 117):
            self.account("price", flipped(DATA["price"], at), "the account holds another price than the signed one")
        self.account("price", flipped(DATA["price"], 125), "slots that do not fit")
        self.account("price", flipped(DATA["price"], 40), "a price that is not marked Full")
        self.account("price", flipped(DATA["price"], 133), "a price that is not marked Full")

    def test_another_origin_is_refused(self):
        for name in evidence.OWNERS:
            self.assertEqual(self.refused(lambda c, name=name: c["accounts"][name].update(owner=evidence.SYSVAR[:-1] + "2")), f"another owner of {name}")
        self.account("signers", flipped(DATA["signers"], 20), "a wrong signature of signer 0")
        self.account("signers", flipped(DATA["signers"], 8), "another signer set")
        self.account("signers", DATA["signers"][:-4] + struct.pack("<I", 1), "a signer set that has ended")
        self.account("config", flipped(DATA["config"], 41), "other settings of the receiver")
        self.account("config", DATA["config"].replace(b"Pythnet", b"Qythnet", 1), "other settings of the receiver")
        self.assertEqual(self.refused(lambda c: c.update(commitment="confirmed")), "not a finalized capture")

    def test_a_stored_price_is_history(self):
        self.assertEqual(evidence.check(CAPTURE, now=PUBLISHED + evidence.MAX_AGE), RECEIPT)
        for now in (PUBLISHED - 1, PUBLISHED + evidence.MAX_AGE + 1):
            self.assertEqual(self.refused(lambda c: None, now=now), "a price that is not fresh")

    def test_pro_keys(self):
        only = {"current_ed25519": True, "current_ecdsa": True, "new_ed25519": False, "new_ecdsa": False}
        self.assertEqual(RECEIPT["pro"]["trusted"], only)
        new = evidence.base58(evidence.PRO_KEYS["new"]["ed25519"])
        both = DATA["pro"][:80] + b"\2" + DATA["pro"][81:121] + new + struct.pack("<q", evidence.ROTATION + 1) + DATA["pro"][161:]
        self.assertEqual(evidence.pro_keys(both, evidence.ROTATION), {**only, "new_ed25519": True})
        self.assertEqual(evidence.pro_keys(both, evidence.ROTATION + 1), only)              # a key ends at its time, as in the program
        self.account("pro", flipped(DATA["pro"], 90), "a trusted key that Pyth has not announced")

    def test_the_gate_of_m22_reads_the_same_price(self):
        self.assertEqual({k: reference.decode(DATA["price"])[k] for k in ("price", "exponent", "publish_time")}, {k: RECEIPT["price"][k] for k in ("price", "exponent", "publish_time")})

    def test_nothing_private_is_stored(self):
        text = (HERE / "capture.json").read_text(encoding="utf-8").lower()
        for word in ("api-key", "api_key", "authorization", "bearer", "helius"):
            self.assertNotIn(word, text)


if __name__ == "__main__":
    unittest.main()
