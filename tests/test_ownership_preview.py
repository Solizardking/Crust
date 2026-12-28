import unittest
from crustcli.ownership import check
from compiler.errors import CompileError


class OwnershipPreview(unittest.TestCase):
    def test_move(self):
        r = check("{ own a; move a as b; use b; }")
        self.assertIn("implicit-drop", [e["action"] for e in r["regions"]])
        self.assertFalse(r["formal_proof"])

    def test_nested_shared_borrows(self):
        r = check("{ own a; borrow a as x { use x; borrow a as y { use y; } } use a; }")
        self.assertEqual(sum(e["action"]=="end-loan" for e in r["regions"]),2)

    def test_mutable_borrow_ends(self):
        r = check("{ own a; borrow mut a as x { use x; } move a as b; drop b; }")
        self.assertEqual(sum(e["action"]=="drop" for e in r["regions"]),1)

    def test_inner_scope_cleanup(self):
        r = check("{ scope { own a; } own a; }")
        self.assertEqual(sum(e["action"]=="implicit-drop" for e in r["regions"]),2)

    def test_syntax(self):
        with self.assertRaises(CompileError):
            check("{ nonsense; }")

    def test_missing_close(self):
        with self.assertRaises(CompileError):
            check("{ own a;")

    def test_repeat_determinism(self):
        text="{ own a; borrow a as b { use b; } }"
        self.assertEqual(check(text),check(text))
