"""Runs everything again and compares it with the committed receipts.

    PYTHONPATH=. python -m unittest discover -s research/percolator-oracle/m22 -p "test_*.py"
"""
import contextlib
import io
import json
from pathlib import Path
import random
import sys
import unittest

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import prove                                                                               # noqa: E402
import reference                                                                           # noqa: E402
import replay                                                                              # noqa: E402


def output(main):
    text = io.StringIO()
    with contextlib.redirect_stdout(text):
        main()
    return json.loads(text.getvalue())


def receipt(name):
    return json.loads((HERE / name).read_text(encoding="utf-8"))


class M22(unittest.TestCase):
    maxDiff = None

    def test_replay(self):
        self.assertEqual(output(replay.main), receipt("receipt.json"))

    def test_proof(self):
        self.assertEqual(output(prove.main), receipt("proof.json"))

    def test_layout(self):
        full, partial = (reference.layout(kind) for kind in (reference.FULL, reference.PARTIAL))
        self.assertEqual({name: full[name] for name in ("variant", "feed_id", "price", "conf", "exponent", "publish_time", "posted_slot")},
                         {"variant": (40, 1), "feed_id": (41, 32), "price": (73, 8), "conf": (81, 8), "exponent": (89, 4), "publish_time": (93, 8), "posted_slot": (125, 8)})
        self.assertEqual({name: at - full[name][0] for name, (at, _) in partial.items() if name in full and full[name][0] > 40}, dict.fromkeys([n for n, _ in reference.MESSAGE], 1))
        self.assertEqual(sum(size for _, size in partial.values()), reference.ALLOCATED)

    def test_a_partial_update_never_passes_as_full(self):
        """Even one whose shifted bytes would read as a good price."""
        rng = random.Random("crust percolator m22 partial")
        for count in range(256):
            data = reference.encode(variant=reference.PARTIAL, signatures=count, price=rng.randint(100, 10**12))
            self.assertEqual(reference.expected(reference.Call(data=data)), (1, None))

    def test_the_other_receipts_are_about_this_gate(self):
        elf = receipt("receipt.json")["elf_sha256"]
        self.assertEqual({receipt(name)["elf_sha256"] for name in ("proof.json", "agave-receipt.json")}, {elf})
        self.assertEqual((receipt("agave-receipt.json")["differences"], receipt("sdk-receipt.json")["differences"]), (0, 0))


if __name__ == "__main__":
    unittest.main()
