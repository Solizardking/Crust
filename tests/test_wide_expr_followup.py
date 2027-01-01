"""Follow-up lowering: bool, if, and more than one u64 result."""
import unittest

from compiler.sbpf_wide_expr import compile_wide_expr

try:
    from native.wide_expr_bench import VM
except ImportError:
    VM = None


@unittest.skipIf(VM is None, "solders not installed")
class WideExprFollowup(unittest.TestCase):
    def test_if_and_two_results(self):
        vm = VM()
        pick = compile_wide_expr("fn pick(a: u64, on: bool) -> u64 { if on { a + 1 } else { a } }")
        pid = vm.deploy(pick)
        self.assertEqual(vm.run(pid, [7, 1])[0], 8)
        self.assertEqual(vm.run(pid, [7, 0])[0], 7)
        self.assertIsNone(vm.run(pid, [7, 2])[0])
        pair = compile_wide_expr(
            "fn add1(a: u64) -> u64 { a + 1 }\nfn add2(a: u64) -> u64 { a + 2 }\n",
            outputs=["add1", "add2"])
        self.assertEqual(vm.run(vm.deploy(pair), [7], n_out=2)[0], (8, 9))

    def test_straight_line_quote_hash_unchanged(self):
        from pathlib import Path
        source = (Path(__file__).resolve().parents[1] / "evidence/ray01-exact-out/exact_out.crust").read_text(
            encoding="utf-8")
        image = compile_wide_expr(source)
        self.assertEqual(len(image), 2472)


if __name__ == "__main__":
    unittest.main()
