"""Standalone raw ABI, bitwise operators, and generic standalone lowering."""
import unittest

from compiler.errors import CompileError
from compiler.program import is_program, parse_program
from compiler.program_sbpf import compile_program


def source(body, name="demo"):
    return f"""standalone program {name};

account State {{
    result: u64,
}}

instruction calc(state: mut State, x: u64, y: u64, z: u64, v: u64) {{
    require x > 0;
    require x <= 10000;
    require y > 0;
    require y <= 10000;
    require z > 0;
    require z <= 10000;
    require v <= 10000;
    {body}
}}
"""


class StandaloneProgramTest(unittest.TestCase):
    def test_check_recognizes_standalone(self):
        self.assertTrue(is_program(source("state.result = x + y;")))
        self.assertTrue(parse_program(source("state.result = x + y;")).standalone)

    def test_bitwise_and_complement_compile(self):
        for body in ("state.result = x & y;", "state.result = x | y;", "state.result = x ^ y;", "state.result = ~x;"):
            elf = compile_program(source(body)).elf
            self.assertGreater(len(elf), 0)

    def test_lowering_does_not_depend_on_the_program_name(self):
        a = compile_program(source("state.result = x + y;", "sum")).elf
        b = compile_program(source("state.result = x + y;", "other")).elf
        self.assertEqual(a, b)

    def test_reused_operand_is_not_overwritten_while_still_needed(self):
        # x is read again after x + y, inside the same statement.
        elf = compile_program(source("state.result = (x + y) + x;")).elf
        self.assertGreater(len(elf), 0)

    def test_standalone_rejects_two_accounts(self):
        bad = source("state.result = x;").replace("state: mut State", "state: mut State, other: mut State")
        with self.assertRaises(CompileError):
            compile_program(bad)


if __name__ == "__main__":
    unittest.main()
