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
import host  # noqa: E402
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


HOST = "fn f(t: bytes, n: u64, out: mut bytes, w: mut words) -> u64 {{ {} }}"
HOST_REFUSED = {
    "write to a read-only slice": "t[0] = 1; 0",
    "assignment to a plain let": "let a = 1; a = 2; a",
    "assignment to a parameter": "n = 2; n",
    "slice used as a number": "t + 1",
    "index of a number": "n[0]",
    "while without a limit": "while n > 0 { } 0",
    "loop variable changed": "for i in 0 to n { i = 1; } 0",
    "loop variable used after the loop": "for i in 0 to n { } i",
    "unused value": "if n == 0 { 1 } else { 2 } n",
    "missing result": "let a = 1;",
    "code after return": "return 1; let a = 2; a",
    "bool stored in a slice": "out[0] = true; 0",
    "core-only builtin": "muldiv(n, n, 7)",
    "recursion": "f(t, n, out, w)",
    "seek with a variable byte": "seek(t, 0, n, 0, 0, 255)",
    "seek in words": "seek(w, 0, 0, 0, 0, 255)",
    "copy onto itself": "copy(out, 0, out, 0, 1)",
    "copy into a read-only slice": "copy(t, 0, out, 0, 1)",
}


class HostDialectTests(unittest.TestCase):
    def test_refuses_unsafe_or_meaningless_programs(self):
        for name, body in HOST_REFUSED.items():
            with self.subTest(name), self.assertRaises((lower_u64.Unsupported, host.CompileError)):
                host.lower(HOST.format(body))

    def test_a_mut_slice_cannot_be_passed_twice(self):
        helper = "fn g(a: {}, b: mut bytes) -> u64 {{ b[0] = len(a); 0 }}\n"
        for typ in ("bytes", "mut bytes"):
            with self.assertRaises(host.CompileError):
                host.lower(helper.format(typ) + HOST.format("g(out, out)"))
        host.lower(helper.format("bytes") + HOST.format("g(t, out)"))

    def test_reference_traps(self):
        run = host.Interpreter(HOST.format("for i in 0 to n { out[i] = t[i] + 1; } w[0] = n; n")).call
        out, words = bytearray(3), [0]
        self.assertEqual((run("f", b"ab", 2, out, words), out, words), (2, bytearray(b"bc\0"), [2]))
        for text, count in ((b"ab", 3), (b"abcd", 4), (b"a\xff", 2)):
            with self.assertRaises(host.CrustTrap):
                run("f", text, count, bytearray(3), [0])
        loop = host.Interpreter("fn f(n: u64) -> u64 { let mut i = 0; while i < n limit 5 { i = i + 1; } i }").call
        self.assertEqual(loop("f", 5), 5)
        with self.assertRaises(host.CrustTrap):
            loop("f", 6)

    def test_seek_and_copy_reference(self):
        find = host.Interpreter(HOST.format("seek(t, n, 34, 92, 32, 126)")).call
        for text, at, want in ((b'ab"c', 0, 2), (b"abc", 0, 3), (b"abc", 3, 3), (b"a\x1f", 0, 1), (b"a\x7f", 0, 1), (b"\\", 0, 0)):
            self.assertEqual(find("f", text, at, bytearray(1), [0]), want)
        with self.assertRaises(host.CrustTrap):
            find("f", b"abc", 4, bytearray(1), [0])
        move = host.Interpreter(HOST.format("copy(out, 1, t, 1, n)")).call
        out = bytearray(b"....")
        self.assertEqual((move("f", b"abcdef", 4, out, [0]), out), (4, bytearray(b".bcd")))
        for end in (0, 5, 7):  # backwards, too long for out, past the end of t
            before = bytearray(b"....")
            with self.assertRaises(host.CrustTrap):
                move("f", b"abcdef", end, before, [0])
            self.assertEqual(before, b"....")

    def test_core_language_still_rejects_the_dialect(self):
        from compiler.errors import CompileError
        from compiler.interp import load_module
        for source in (HOST.format("0"), "fn f(n: u64) -> u64 { let mut a = n; a }",
                       "fn f(n: u64) -> u64 { for i in 0 to n { } 0 }"):
            with self.assertRaises(CompileError):
                load_module(source)


if __name__ == "__main__":
    unittest.main()
