"""Ordinary offline examples of the fixed-width scalar word representation."""
from pathlib import Path
import random
import unittest
from compiler.interp import load_module, call
from compiler.codegen_py import generate_python

ROOT = Path(__file__).resolve().parents[2]

class FixedWord(unittest.TestCase):
    def test_ordinary_roundtrips(self):
        source = (ROOT / 'stdlib/fixed_bytes.crust').read_text()
        module = load_module(source)
        env = {}
        exec(generate_python(module, {}), env)
        rng = random.Random(1026)
        values = [0, 1, 255, 256, 258, 2**32, 2**64-1] + [rng.randrange(2**64) for _ in range(1000)]
        for value in values:
            octets = list(value.to_bytes(8, 'little'))
            self.assertEqual(call(module, 'word_from_bytes', *octets), value)
            self.assertEqual(env['word_from_bytes'](*octets), value)
            for index, expected in enumerate(octets):
                self.assertEqual(call(module, 'byte_at', value, index), expected)
                self.assertEqual(env['byte_at'](value, index), expected)

if __name__ == '__main__':
    unittest.main()
