"""Offline guard unit tests: no keys, network requests or signing."""
import unittest
from solders.hash import Hash
from setup import DEVNET, MAINNET, TESTNET, Link, expected_genesis


class TestNetworkGuards(unittest.TestCase):
    def test_local_needs_nonpublic_pin(self):
        local = "http://127.0.0.1:8899"
        private = str(Hash.from_bytes(bytes(range(32))))
        self.assertEqual(expected_genesis(local, False, private), private)
        for pin in (None, DEVNET, MAINNET, TESTNET):
            with self.subTest(pin=pin), self.assertRaises(ValueError):
                expected_genesis(local, False, pin)

    def test_only_exact_devnet(self):
        self.assertEqual(expected_genesis("https://api.devnet.solana.com", True, None), DEVNET)
        for url, devnet, pin in (
            ("http://127.0.0.1:8899", True, None),
            ("https://api.devnet.solana.com", False, None),
            ("https://api.devnet.solana.com/", True, None),
            ("https://api.devnet.solana.com", True, DEVNET),
        ):
            with self.subTest(url=url), self.assertRaises(ValueError):
                expected_genesis(url, devnet, pin)

    def test_runtime_genesis_mismatch(self):
        link = Link("https://api.devnet.solana.com", None, DEVNET)
        link.rpc = lambda name: MAINNET
        with self.assertRaises(SystemExit):
            link.check_network()
        link.rpc = lambda name: DEVNET
        link.check_network()


if __name__ == "__main__":
    unittest.main()
