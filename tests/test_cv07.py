import json
import unittest
from unittest.mock import patch

try:
    import solders
except ModuleNotFoundError:
    solders = None


@unittest.skipUnless(solders, "requires solders 0.29.0")
class CrossReplay(unittest.TestCase):
    def test_reference(self):
        from native import cv07 as c
        pin = json.loads((c.DIR/"reference.json").read_text())
        rows = list(c.corpus())
        pid, image = c.build()[0]["amm"]
        self.assertEqual(c.digest(image), pin["elf_sha256"])
        self.assertEqual(c.digest(b"".join(map(c.encode, rows))), pin["corpus_sha256"])
        outcomes = list(c.lite(pid, image, rows))
        self.assertEqual(c.commitment(rows, outcomes), pin["crust_commitment"])
        self.assertEqual(c.commitment(rows[:c.COMMON], outcomes[:c.COMMON]), pin["shared_commitment"])
        self.assertNotEqual(c.commitment(rows[::-1], outcomes), pin["crust_commitment"])
        self.assertNotEqual(pin["crust_commitment"], pin["lean_commitment"])
        with self.assertRaises(ValueError):
            c.commitment(rows, outcomes[:-1])

    def test_rounding_witness(self):
        from native import cv07 as c
        self.assertEqual(c.ref.quote_only(c.STATE, c.ref.SWAP_X_FOR_Y, 1001), 1494)
        self.assertEqual(750000 * 997 // 500997, 1492)

    def test_bad_rpc_state(self):
        from native import cv07 as c
        from native import agave_replay as rpc
        with patch.object(rpc, "ready_blockhash", return_value=(1, str(c.Hash.default()))), \
             patch.object(rpc, "simulate", return_value={"accounts": [
                 {"owner": "wrong", "data": ["", "base64"], "lamports": 10000000}]}):
            with self.assertRaisesRegex(ValueError, "0, 500000"):
                c.agave(18899, c.PAYER, c.build(), 0, None)
