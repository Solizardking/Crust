import json
import re
import sys
import unittest
from pathlib import Path

HERE = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(HERE))
import simulate  # noqa: E402


class TowerFastTests(unittest.TestCase):
    def test_real_rules_hold_and_each_broken_one_fails(self):
        def conflicts(rule, faulty):
            return sum(simulate.hostile(s, rule, faulty)["fast_conflict"] for s in range(500))
        self.assertEqual(conflicts("agave", 4.66), 0)
        self.assertEqual(conflicts("agave", 18), 0)
        self.assertGreater(conflicts("agave", 30), 0)
        for rule in simulate.RULES[1:]:
            with self.subTest(rule=rule):
                self.assertGreater(conflicts(rule, 18), 0)

    def test_two_thirds_is_not_enough_at_18_percent(self):
        rows = [simulate.hostile(s, "agave", 18) for s in range(500)]
        self.assertTrue(any(r["slow_conflict"] for r in rows))

    def test_a_split_heals(self):
        row = simulate.run(1, "agave", 18, simulate.PHASES)
        self.assertFalse(row["fast_conflict"])
        self.assertTrue(row["healed"])

    def test_tower_steps(self):
        push = simulate.Net.push
        tower = ([], None)
        for slot in range(1, 33):
            tower, _ = push(tower, slot, slot)
        self.assertEqual((len(tower[0]), tower[1]), (31, 1))
        self.assertEqual([c for _, _, c in tower[0]], list(range(31, 0, -1)))
        self.assertEqual(push(([(1, 1, 1)], None), 9, 3)[1], [(1, 1, 1)])   # 1 + 2 still locks at 3
        self.assertEqual(push(([(1, 1, 1)], None), 9, 4)[1], [])

    def test_readme_numbers_come_from_the_receipt(self):
        text = (HERE / "README.md").read_text(encoding="utf-8")
        result = json.loads((HERE / "results.json").read_text(encoding="utf-8"))
        table = re.findall(r"^\| .* \| \*{0,2}([\d.]+)%\*{0,2} \| \*{0,2}([\d,]+)\*{0,2} \| \*{0,2}([\d,]+)\*{0,2} \|$", text, re.M)
        got = {(float(f), int(a.replace(",", "")), int(b.replace(",", ""))) for f, a, b in table}
        want = {(float(r["faulty_limit_pct"]), r["runs_with_fast_conflict"], r["runs_with_two_thirds_conflict"])
                for r in result["hostile"]}
        self.assertEqual(got, want)

    def test_lean_has_no_shortcut(self):
        for path in (HERE / "lean/TowerFast").glob("*.lean"):
            self.assertIsNone(re.search(r"\b(sorry|admit|axiom|native_decide|unsafe)\b", path.read_text(encoding="utf-8")), path)


if __name__ == "__main__":
    unittest.main()
