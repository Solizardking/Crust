"""Checks the evidence offline. It needs only Python, no ARM64 machine, ELF or validator."""
import importlib.util
import json
from pathlib import Path
import shutil
import sys
import tempfile
import unittest

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import controls                                                                         # noqa: E402
import replay                                                                           # noqa: E402  (now, because M22 has a file of the same name)
import report                                                                           # noqa: E402

RECEIPT = json.loads((HERE / "receipt.json").read_text())


def m24_test():
    """M24's own test file. Its replay() follows a receipt with M24's model of the wrapper."""
    spec = importlib.util.spec_from_file_location("m24_test", report.ORACLE / "m24/test_m24.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


class Replay(unittest.TestCase):
    def changed(self, name, edit):
        """What report.build says after one change in a copy of the evidence."""
        with tempfile.TemporaryDirectory() as folder:
            copy = Path(folder) / "evidence"
            shutil.copytree(HERE / "evidence", copy)
            if name.endswith(".json"):
                value = json.loads((copy / name).read_text())
                edit(value)
                (copy / name).write_text(json.dumps(value))
            else:
                (copy / name).write_text(edit((copy / name).read_text()))
            return report.build(copy)

    def test_the_receipt_and_the_checksums_fit_the_evidence(self):
        self.assertEqual(report.build(), RECEIPT)
        self.assertEqual(report.sums(), (HERE / "SHA256SUMS").read_text())

    def test_every_run_follow_the_m24_model(self):
        follow = m24_test().replay
        for name in report.RUNS:
            receipt = json.loads((HERE / "evidence" / name / "agave-receipt.json").read_text())
            self.assertIsNone(follow(receipt))
            receipt["transactions"][8]["market_sha256"] = "0" * 64
            self.assertEqual(follow(receipt), "first price")

    def test_the_m25_controls_give_the_same_answers_here(self):
        for name in report.RUNS:
            self.assertEqual(controls.run(HERE.parents[1]), json.loads((HERE / "evidence" / name / "m25-controls.json").read_text()))

    def test_wrong_evidence_is_refused(self):
        def set_transaction(field, value, at=0):
            return lambda receipt: receipt["transactions"][at].__setitem__(field, value)
        for name, edit in (("run-1/agave-receipt.json", set_transaction("market_sha256", "0" * 64)), ("run-1/agave-receipt.json", set_transaction("changed", ["asset.slot_last"])),
                           ("run-1/agave-receipt.json", set_transaction("name", "another")), ("run-2/agave-receipt.json", lambda receipt: receipt["transactions"].pop()),
                           ("run-2/agave-receipt.json", lambda receipt: receipt.update(validator_sha256="0" * 64)), ("run-1/environment.json", lambda place: place["machine"].update(machine="x86_64")),
                           ("run-1/environment.json", lambda place: place["network"]["interfaces"].append("eth0")), ("run-2/environment.json", lambda place: place["sources"]["m24"]["changed_files"].append("model.py")),
                           ("run-2/environment.json", lambda place: place["sources"]["m25"].update(commit="0" * 40)), ("run-1/tests.log", lambda log: log.replace("\nOK\n", "\nFAILED (failures=1)\n", 1)),
                           ("elf-arm64-b.json", lambda elf: elf["wrapper"].update(commit="0" * 40)), ("elf-arm64-a.json", lambda elf: elf.update(elf_sha256=report.ELF["sha256"])),
                           ("run-1/m25-controls.json", lambda held: held["controls"][0].update(status="GO"))):
            with self.subTest(name), self.assertRaises(ValueError):
                self.changed(name, edit)

    def test_a_difference_is_reported_and_not_hidden(self):
        units = self.changed("run-1/agave-receipt.json", lambda receipt: receipt["transactions"][0].update(units=1))
        self.assertEqual(units["runs"]["run-1"]["beside_m24"]["different"][0]["arm64"], 1)
        other = self.changed("elf-arm64-b.json", lambda elf: elf.update(elf_sha256=report.ELF["sha256"]))
        self.assertEqual([one["same_as_m24"] for one in other["elf_builds"].values()], [False, True, True])

    def test_m24_refused_the_other_elf(self):
        refusal = (HERE / "evidence" / report.OWN / "m24-refusal.log").read_text().splitlines()
        self.assertEqual(refusal, ["not a Percolator build this milestone knows: " + RECEIPT["elf_builds"]["elf-arm64-a"]["elf_sha256"], "exit code 1"])

    def test_the_replay_and_the_record_of_the_runner_name_the_same_pins(self):
        for name, (_, commit, tree) in replay.PINS.items():
            self.assertEqual(RECEIPT["pins"][name]["commit"], commit)
            self.assertIn(tree, (None, RECEIPT["pins"][name]["tree"]))
        self.assertIn("permissions: {}", (HERE / "runner.yml").read_text())


if __name__ == "__main__":
    unittest.main()
