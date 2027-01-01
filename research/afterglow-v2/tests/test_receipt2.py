"""Attacks on the v2 receipt. All local, on made-up damage.

    CRUST_AFTERGLOW_TOOLS="AGAVE LEAN AGAVE_TREE LEAN_CHAIN" python3 -B -m unittest discover -s research/afterglow-v2/tests

Without the four programs the tests that need them are reported as skipped.
"""
import copy
import hashlib
import json
import os
from pathlib import Path
import shutil
import sys
import tempfile
import unittest

HERE = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(HERE))
import capture  # noqa: E402
import receipt2 as r  # noqa: E402

GENESIS = "EZubH3TeG4QEFtMRJyjSdzsHZjehSi5X6wxaJQpWJtRt"
TOOLS = [Path(p) for p in os.environ.get("CRUST_AFTERGLOW_TOOLS", "").split()]
FOLDER = HERE / "evidence/local-chain"


def chain(folder: Path = FOLDER, genesis: str = GENESIS) -> r.Chain:
    return r.Chain(folder, genesis, *(TOOLS or [Path("/nowhere")] * 4))


def good() -> dict:
    return json.loads((HERE / "evidence/receipt.json").read_text())


class Offline(unittest.TestCase):
    def test_the_receipt_is_marked_with_its_limits(self) -> None:
        said = good()
        self.assertEqual(said["schema"], "crust/afterglow/finality/v2")
        self.assertTrue(any("local node with one validator" in t for t in said["not_shown"]))
        self.assertFalse(any("ancestors" in t for t in said["not_shown"]))

    def test_block_ids_are_the_certified_ones(self) -> None:
        c = chain()
        for slot, line in c.finality.lines.items():
            self.assertEqual(r.block_tree(c.blocks[slot])[0], json.loads(line)["block_id"])

    def test_blocks_and_links_of_another_form(self) -> None:
        line = (FOLDER / "blocks.jsonl").read_bytes().splitlines()[0]
        b = json.loads(line)
        for change in ({"pieces": []}, {"pieces": ["00"]}, {"slot": -1}, {"slot": True}, {"parent_slot": 2**64}, {"parent_block_id": "AA" * 32}, {"more": 1}):
            with self.assertRaises(r.Refusal):
                r.read_block(json.dumps({**b, **change}).encode())
        with self.assertRaises(r.Refusal):
            r.read_block(line[:-1] + b',"slot":1}')
        link = good()["ancestry"]["links"][0]
        for change in ({"path": "00"}, {"path": "|" * 40}, {"pieces": 2**32}, {"parent_slot": "1"}, {"parent_slot": 1.0}, {"ok": True}):
            with self.assertRaises(r.Refusal):
                r.read_link({**link, **change})

    def test_two_blocks_for_a_slot(self) -> None:
        with tempfile.TemporaryDirectory() as folder:
            new = Path(folder) / "e"
            shutil.copytree(FOLDER, new)
            with (new / "blocks.jsonl").open("ab") as out:
                out.write((FOLDER / "blocks.jsonl").read_bytes().splitlines()[0] + b"\n")
            with self.assertRaisesRegex(r.Refusal, "two blocks"):
                chain(new)

    def test_printed_bytes_are_read_as_rust_writes_them(self) -> None:
        self.assertEqual(capture.unescape(r'\x0042\0a\n\r\t\"' + "\\\\"), b"\x0042\0a\n\r\t\"\\")

    def test_a_missing_block_is_not_a_wrong_one(self) -> None:
        self.assertEqual(r.verdict(r.Unavailable("no-block", "x"))["status"], "unavailable")
        self.assertEqual(r.verdict(r.Refusal("x"))["status"], "refused")


@unittest.skipUnless(TOOLS, "needs the four programs")
class WithPrograms(unittest.TestCase):
    def refused(self, raw: bytes, why: str, c: r.Chain | None = None) -> None:
        with self.assertRaisesRegex(r.Refusal, why) as caught:
            (c or chain()).verify(raw)
        self.assertEqual(r.verdict(caught.exception)["status"], "refused")

    def test_the_real_receipt(self) -> None:
        said = chain().verify((HERE / "evidence/receipt.json").read_bytes())
        self.assertEqual((said["status"], said["blocks_between_checked"], said["voting_authorized"], said["public_network"]), ("verified", 104, False, False))

    def test_another_genesis(self) -> None:
        self.refused(r.v1.canonical(good()), "not the one you trust", chain(genesis="4TR1NcA9gfPg4gDCzT2kDxBjYMUiGBHArwCkQ5BeQ4oz"))

    def test_claims_that_the_evidence_does_not_make(self) -> None:
        for where, value in (("not_shown", []), ("verifier", {"version": "9"}), ("status", "verified"), ("stake", {}), ("network", {"genesis_hash": "x"})):
            self.refused(r.v1.canonical({**good(), where: value}), "not what the evidence says")

    def test_no_links_at_all(self) -> None:
        bad = good()
        bad["ancestry"]["links"] = []
        self.refused(r.v1.canonical(bad), "proved Lean program refuses")
        del bad["ancestry"]
        self.refused(r.v1.canonical(bad), "no ancestry")
        self.refused(b"[1]", "unknown schema")
        self.refused(b'{"schema":"crust/afterglow/finality/v1"}', "unknown schema")

    def test_a_real_block_with_an_invented_parent(self) -> None:
        """The path of an invented block is right for the invented block, and refused for the certified one."""
        c, bad = chain(), good()
        invented = copy.deepcopy(c.blocks[105])
        invented["parent_block_id"] = hashlib.sha256(b"other").hexdigest()
        bad["ancestry"]["links"][0].update(parent_block_id=invented["parent_block_id"], path=r.block_tree(invented)[1])
        self.refused(r.v1.canonical(bad), "proved Lean program refuses")

    def test_a_block_that_the_capture_lacks(self) -> None:
        c = chain()
        del c.blocks[50]
        with self.assertRaises(r.Unavailable) as caught:
            c.receipt(105, 1)
        self.assertEqual(caught.exception.code, "no-block")
        self.assertEqual(c.receipt(49, 1)["ancestry"]["blocks"], 48)

    def test_the_checkpoint_itself_and_one_that_comes_later(self) -> None:
        self.assertEqual(chain().receipt(7, 7)["ancestry"]["blocks"], 0)
        with self.assertRaises(r.Refusal):
            chain().receipt(7, 8)


if __name__ == "__main__":
    unittest.main()
