import hashlib
import json
import random
import re
import tempfile
import unittest
from pathlib import Path

import providers
import synthetic
import watch
from watch import day, observe

HERE = Path(__file__).resolve().parent
SCHEMA = json.loads((HERE / "report.schema.json").read_text())
KINDS = {"object": dict, "array": list, "string": str, "integer": int, "number": (int, float), "boolean": bool, "null": type(None)}


def fits(value, schema, at="report"):
    """The few words of JSON Schema that report.schema.json uses."""
    unknown = set(schema) - {"$schema", "title", "description", "type", "properties", "required", "additionalProperties", "items", "const", "anyOf", "minimum", "pattern"}
    assert not unknown, unknown
    if "const" in schema:
        assert value == schema["const"] and type(value) is type(schema["const"]), at
    if "anyOf" in schema:
        assert any(passes(value, s) for s in schema["anyOf"]), at
    if "type" in schema:
        kinds = [schema["type"]] if isinstance(schema["type"], str) else schema["type"]
        assert any(isinstance(value, KINDS[k]) and (k == "boolean" or not isinstance(value, bool)) for k in kinds), at
    if "minimum" in schema:
        assert value >= schema["minimum"], at
    if "pattern" in schema:
        assert re.search(schema["pattern"], value), at
    if isinstance(value, dict):
        known, more = schema.get("properties", {}), schema.get("additionalProperties", True)
        assert set(schema.get("required", ())) <= set(value), at
        for key, v in value.items():
            assert key in known or more, f"{at}: {key}"
            fits(v, known.get(key, more if isinstance(more, dict) else {}), f"{at}.{key}")
    if isinstance(value, list) and "items" in schema:
        for i, v in enumerate(value):
            fits(v, schema["items"], f"{at}[{i}]")


def passes(value, schema):
    try:
        fits(value, schema)
        return True
    except AssertionError:
        return False


class Watch(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.folder = tempfile.TemporaryDirectory()
        cls.log = Path(cls.folder.name) / "log"
        synthetic.record(cls.log)
        cls.raw = cls.log.read_bytes()
        cls.report = watch.report(synthetic.PLAN, cls.raw)

    @classmethod
    def tearDownClass(cls):
        cls.folder.cleanup()

    def test_the_same_report_byte_for_byte(self):
        self.assertEqual(json.dumps(self.report, indent=1) + "\n", (HERE / "synthetic-report.json").read_text())

    def test_the_old_tool_reads_the_same(self):
        self.assertEqual(day.finish(synthetic.PLAN, self.log), watch.finish(synthetic.PLAN, self.raw))
        old = day.receipt(synthetic.PLAN, self.log)
        states = self.report["all"]["states"]
        self.assertEqual(old["both_fresh"], states[watch.STATES[0]] + states[watch.STATES[1]])
        self.assertGreaterEqual(old["apart"]["over_the_limit"], states[watch.STATES[1]])              # the old one also compares prices that are too old

    def test_every_planned_read_counts_once(self):
        for p in (self.report["all"], *self.report["windows"]):
            self.assertEqual(sum(p["states"].values()), p["planned"])
            self.assertEqual(p["due"] - p["states"]["not made"], p["made"])
        for key in ("planned", "due", "made", "answered"):
            self.assertEqual(sum(w[key] for w in self.report["windows"]), self.report["all"][key])
        for state, n in self.report["all"]["states"].items():
            self.assertEqual(sum(w["states"][state] for w in self.report["windows"]), n)
        bad = sum(n for s, n in self.report["all"]["states"].items() if s not in (watch.STATES[0], "not due yet"))
        self.assertEqual(sum(g["last"] - g["first"] + 1 for g in self.report["gaps"]["list"]), bad)

    def test_what_was_missed_is_named(self):
        self.assertEqual([(m["first"], m["last"], m["why"]) for m in self.report["missed"]["list"]], [(200, 259, "the watch was started again after it"), (610, 610, "the watch was started again after it")])
        self.assertEqual((self.report["missed"]["reads"], self.report["starts"], sum(self.report["no_answer"].values())), (61, 3, 4))

    def test_before_the_end_there_is_no_result(self):
        cut = self.raw.index(b"\n[150,") + 1
        for raw, at, due in ((self.raw[:cut], None, 150), (self.raw[:cut], synthetic.BEGIN + 400 * 15, 401), (b"", synthetic.BEGIN + 30, 3)):
            got = watch.report(synthetic.PLAN, raw, at)
            fits(got, SCHEMA)
            self.assertFalse(got["complete"])
            self.assertIn("NOT COMPLETE", got["result"])
            self.assertEqual((got["all"]["due"], got["all"]["states"]["not due yet"]), (due, 960 - due))
        self.assertRaises(SystemExit, watch.report, synthetic.PLAN, self.raw, synthetic.BEGIN + 15)
        gone = watch.report(synthetic.PLAN, self.raw[:cut], synthetic.BEGIN + 10**6)
        self.assertEqual((gone["all"]["states"]["not made"], gone["missed"]["list"][-1]["why"], gone["gaps"]["list"][-1]["still open"]), (810, "the watch has not come back", True))

    def test_a_change_is_noticed(self):
        last = self.raw.rindex(b'{"mark"')
        rng = random.Random(1)
        for _ in range(60):
            at = rng.randrange(last)
            new = bytearray(self.raw)
            new[at] ^= 1
            self.assertRaises(SystemExit, watch.check, synthetic.PLAN, bytes(new))
        rows = self.raw.split(b"\n")
        for wrong in (rows[:5] + rows[6:], rows[:5] + [rows[6], rows[5]] + rows[7:], rows[:5] + [rows[5]] + rows[5:], rows[1:]):
            self.assertRaises(SystemExit, watch.check, synthetic.PLAN, b"\n".join(wrong))
        self.assertRaises(SystemExit, watch.check, {**synthetic.PLAN, "server": "another"}, self.raw)

    def test_a_stop_anywhere_loses_nothing_that_was_written(self):
        plan = {**synthetic.PLAN, "planned_reads": 130}
        path, rng = self.log.with_name("short"), random.Random(2)
        path.unlink(missing_ok=True)
        synthetic.record(path, plan, ())
        whole = path.read_bytes()
        for cut in [0, 1, len(whole) - 1, len(whole), *(rng.randrange(len(whole)) for _ in range(60))]:
            path.write_bytes(whole[:cut])
            before = len(watch.check(plan, whole[:whole[:cut].rfind(b"\n") + 1])[0])
            world = synthetic.World()
            world.now = synthetic.BEGIN + 100 * 15 - 3
            synthetic.record(path, plan, (), world)
            raw = path.read_bytes()
            self.assertTrue(raw.startswith(whole[:cut]))
            rows, marks = watch.check(plan, raw)
            self.assertGreaterEqual(len(rows), before)
            self.assertEqual(watch.report(plan, raw)["all"]["due"], 130)
            self.assertEqual(marks[-1]["mark"], "end")

    def test_two_watches_do_not_share_a_file(self):
        with open(self.log, "ab") as held:
            watch.fcntl.flock(held, watch.fcntl.LOCK_EX)
            self.assertRaises(SystemExit, synthetic.record, self.log, synthetic.PLAN, ())
        self.assertEqual(self.log.read_bytes(), self.raw)

    def test_the_rules_are_the_old_ones(self):
        self.assertEqual((observe.MOST_AGE, observe.APART, self.report["rules"]), (30, 50, {"most_age_seconds": 30, "most_apart_bps": 50, "sources_needed": 2}))
        plan = json.loads((HERE.parent / "day/plan.json").read_text())
        self.assertEqual((plan["most_age_seconds"], plan["two_prices_may_differ_bps"]), (30, 50))

    def test_the_schema(self):
        fits(self.report, SCHEMA)
        for key, wrong in (("market_may_open", True), ("complete", 1), ("rules", {"most_age_seconds": 60, "most_apart_bps": 50, "sources_needed": 2}), ("uptime", 99.9)):
            self.assertFalse(passes({**self.report, key: wrong}, SCHEMA), key)
        self.assertEqual(list(SCHEMA["properties"]["all"]["properties"]["states"]["properties"]), list(watch.STATES))

    def test_the_providers_are_those_of_the_page(self):
        data, page = json.loads((HERE / "providers.json").read_text()), (HERE.parent / "PROVIDERS.md").read_text()
        self.assertEqual(data, providers.inventory())
        for facts in data["providers"].values():
            for fact in facts.values():
                if fact["known"] and fact["how"] == "search":
                    self.assertIn(fact["source"], page)
                elif fact["known"]:
                    self.assertTrue((HERE / fact["source"]).resolve().is_file())
        self.assertFalse(any(f["documented availability"]["known"] for f in data["providers"].values()))

    def test_the_page(self):
        page = (HERE / "README.md").read_text()
        self.assertIn(hashlib.sha256((HERE / "synthetic-report.json").read_bytes()).hexdigest(), page)
        for words in ("SYNTHETIC", "Do not use it for the run that is going on", "NO-GO", "NOT RUN"):
            self.assertIn(words, page)


if __name__ == "__main__":
    unittest.main()
