"""The experimental host lowering admits a bounded subset and refuses the rest.

These checks need no LLVM. Compiled behavior is covered by
research/llvm-host/hermetic/replay.py.
"""
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
HERMETIC = ROOT / "research/llvm-host/hermetic"
sys.path.insert(0, str(HERMETIC))
import lower_u64  # noqa: E402

sys.path.remove(str(HERMETIC))

REFUSED = {
    "recursion": "fn f(a: u64) -> u64 { if a == 0 { 0 } else { f(a - 1) } }",
    "mutual recursion": "fn f(a: u64) -> u64 { g(a) }\nfn g(a: u64) -> u64 { f(a) }",
    "bool parameter": "fn f(a: bool) -> u64 { if a { 1 } else { 0 } }",
    "bool result": "fn f(a: u64) -> bool { a == 0 }",
    "match": "fn f(a: u64) -> u64 { match a { 0 => 1, _ => a } }",
    "trap": 'fn f(a: u64) -> u64 { if a == 0 { trap("zero") } else { a } }',
    "muldiv": "fn f(a: u64) -> u64 { muldiv(a, a, 7) }",
    "ceildiv": "fn f(a: u64) -> u64 { ceildiv(a, a, 7) }",
    "string": 'fn f(a: u64) -> u64 { let s = "x"; a }',
}


class HostLoweringTests(unittest.TestCase):
    def test_refuses_everything_outside_the_subset(self):
        for name, source in REFUSED.items():
            with self.subTest(name), self.assertRaises(lower_u64.Unsupported):
                lower_u64.lower(source)

    def test_every_partial_operation_has_a_trap_branch(self):
        for op in "+-*/%":
            with self.subTest(op):
                ir = lower_u64.lower(f"fn f(a: u64, b: u64) -> u64 {{ a {op} b }}")
                self.assertEqual(ir.count("label %trap"), 1)

    def test_lowering_is_deterministic(self):
        for path in sorted((HERMETIC / "examples").glob("*.crust")):
            source = path.read_text(encoding="utf-8")
            self.assertEqual(lower_u64.lower(source, path.stem), lower_u64.lower(source, path.stem))

    def test_interface_ignores_bodies_and_follows_signatures(self):
        base = "fn f(a: u64) -> u64 { a }"
        for view in (lower_u64.c_header, lower_u64.zig_interface):
            self.assertEqual(view(base), view("fn f(a: u64) -> u64 { a + 1 }"))
            self.assertNotEqual(view(base), view("fn f(a: u64, b: u64) -> u64 { a }"))


if __name__ == "__main__":
    unittest.main()
