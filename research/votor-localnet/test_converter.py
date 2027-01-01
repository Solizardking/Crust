"""The converter on a few hand-written log lines. They test its reading only and are no evidence about a node.

    python3 -B -m unittest discover -s research/votor-localnet -p "test_*.py"
"""
from pathlib import Path
import sys
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parent))
import convert  # noqa: E402

LOG = "[t INFO  agave_votor::event_handler] "
B = "Block {{ slot: {}, block_id: BlockId({}) }}"
NODES = "".join(f"[t INFO  crust_local_votor] CRUST node {i} N{i}\n" for i in range(2))


class Converter(unittest.TestCase):
    def test_one_block(self):
        text = NODES + LOG + f"N0: Block {B.format(1, 'aa')} parent {B.format(0, 'g')}\n" + LOG + "N0: Voting notarize for 1 aa\n" + LOG + "N1: Voting skip for 1\n" \
            + "[t INFO  crust_local_votor] CRUST restart 1\n" + LOG + "N0: Voting finalize for 1\n"
        said, order = convert.trace(convert.read(text), [])
        self.assertEqual(order[1], (1, "aa"))
        self.assertEqual(said.split("events\n")[0], "crust/votor-trace/v1\nvoters 2\nfaulty\ntable 1 1\nblock 0 0\nblock 1 0\n")
        self.assertEqual(said.split("events\n")[1].split("\n")[:-1], ["n 0 1", "r 0 0", "r 1 0", "s 1 1", "r 0 1", "r 1 1", "x 1", "r 1 0", "r 1 1", "F 0 1", "r 0 2", "r 1 2"])

    def test_double_votes(self):
        text = "".join(f"[t INFO  crust_local_votor] CRUST node {i} N{i} stake {80 - 60 * i}{' forgets' * i}\n" for i in range(2))
        for vote in ("N1: Voting notarize for 3 aa", "N1: Voting notarize for 3 aa", "N1: Voting skip for 4", "N1: Voting notarize for 5 bb", "N1: Voting skip for 5",
                     "N0: Voting notarize for 6 cc", "N0: Voting finalize for 6", "N1: Voting skip for 6", "N1: Voting finalize for 6"):
            text += LOG + vote + "\n"
        log = convert.read(text)
        self.assertEqual((log["stakes"], log["forgets"]), ([80, 20], [1]))
        self.assertEqual(convert.double(log), {1: [5, 6]})

    def test_unknown_vote_stops(self):
        with self.assertRaises(SystemExit):
            convert.read(NODES + LOG + "N0: Voting twice for 1\n")

    def test_two_parents_stop(self):
        line = LOG + f"N0: Block {B.format(2, 'bb')} parent "
        with self.assertRaises(SystemExit):
            convert.read(NODES + line + B.format(1, "aa") + "\n" + line + B.format(0, "g") + "\n")

    def test_base58(self):
        self.assertEqual(convert.b58("00" * 32), "1" * 32)
        self.assertEqual(convert.b58("00" * 31 + "3a"), "1" * 31 + "21")


if __name__ == "__main__":
    unittest.main()
