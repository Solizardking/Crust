import unittest

try:
    import solders
except ModuleNotFoundError:
    solders = None


@unittest.skipUnless(solders, "requires Solders 0.29.0")
class Replay(unittest.TestCase):
    def test_checkpoint_negative_controls(self):
        from native.cv06 import worker
        checkpoint = worker(0, 2)
        with self.assertRaisesRegex(ValueError, "position"):
            worker(1, 4, checkpoint)
        checkpoint["counter"] = worker(0, 4)["counter"]
        with self.assertRaisesRegex(ValueError, "counter checkpoint"):
            worker(2, 4, checkpoint)

    def test_rollback(self):
        from native.cv06 import controls
        self.assertEqual(len(controls()), 10)

    def test_spl(self):
        from native.cv06_spl import TOKENS, Pubkey, reference
        for address in TOKENS.values():
            self.assertTrue(reference(Pubkey.from_string(address))["overdraft_unchanged"])
