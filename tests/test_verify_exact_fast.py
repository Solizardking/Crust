"""Regression and negative-control tests for verify.exact fast paths."""
from dataclasses import replace
import unittest
from pathlib import Path

from compiler.program_sbpf import compile_program
from crust_sdk import NotProved, prove
from verify.exact import Input, Path as SymPath, W
from verify.program import prove_program


class VerifyExactFastTests(unittest.TestCase):
    def test_assume_dedup_and_interval_refuted(self):
        p = SymPath(light=True)
        x = p.fresh("x", 100)  # 0 <= x <= 99
        before_facts = len(p.facts)
        p.assume(x.p)  # already known
        self.assertEqual(len(p.facts), before_facts)
        # x >= 100 is impossible (x - 100 >= 0 has max -1) -> refuted with 0 Z3 queries
        q0 = p.queries
        self.assertTrue(p._refuted({("x",): 1, (): -100}))
        self.assertEqual(p.queries, q0)
        # -1 - x >= 0 is already negated in p.known -> refuted with 0 Z3 queries
        self.assertTrue(p._refuted({("x",): -1, (): -1}))
        self.assertEqual(p.queries, q0)

    def test_unconstrained_floor_skips_z3_and_preserves_semantics(self):
        p = SymPath(light=True)
        inp = Input(p)
        q0 = p.queries
        b0 = inp.byte(0)
        b0_again = inp.byte(0)
        self.assertIs(b0, b0_again)
        # Fresh unconstrained word floor by 256 should not trigger Z3 queries
        self.assertEqual(p.queries, q0)
        # Byte result is still bounded in [0, 255]
        self.assertTrue(p.refuted({(): -1, **{-1: 0}} if False else (b0 - 256).p))

    def test_byte_cache_invalidated_on_split(self):
        p = SymPath(light=True)
        inp = Input(p)
        sym_b0 = inp.byte(0)
        self.assertNotIsInstance(sym_b0, int)
        # Force a split to a known constant on the same word
        inp.split(0, (0x0102,))
        # On the first branch where word == 0x0102, byte(0) must reflect the constant
        if inp.word(0) == 0x0102:
            self.assertEqual(inp.byte(0), 2)
            self.assertEqual(inp.byte(1), 1)

    def test_negative_control_broken_rule_rejected(self):
        src = Path("examples/programs/agent_budget.crust").read_text()
        broken = src.replace("amount <= budget.limit - budget.spent", "amount <= budget.limit")
        self.assertNotEqual(src, broken)
        with self.assertRaises(NotProved):
            prove(broken)

    def test_negative_control_mutated_elf_rejected(self):
        src = Path("examples/programs/agent_budget.crust").read_text()
        b = compile_program(src)
        mutated = bytearray(b.elf)
        # Flip an instruction byte inside the ELF text region
        mutated[-16] ^= 0x01
        b_mut = replace(b, elf=bytes(mutated))
        rec = prove_program(src, build=b_mut)
        self.assertNotEqual(rec["status"], "proved")


if __name__ == "__main__":
    unittest.main()
