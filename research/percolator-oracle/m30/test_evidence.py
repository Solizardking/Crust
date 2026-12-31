"""Checks of gate/, market/ and passport/. Needs solders and z3-solver, as M22 and M27 do.

    M27_ELF=PATH/TO/percolator_prog.so python -m unittest research/percolator-oracle/m30/test_evidence.py -v

The program of M27 is not in the repository (M27 says how to build it). Without M27_ELF the tests that run it are skipped, and say so.
"""
import hashlib
import json
import os
from pathlib import Path
import sys
import unittest

HERE = Path(__file__).resolve().parent
sys.path[:0] = [str(HERE), str(HERE / "gate"), str(HERE / "passport")]
import passports                                                                               # noqa: E402
import policy_ref                                                                              # noqa: E402
from gate_replay import PROGRAM, Call, compile_gate, expected, machine, run                    # noqa: E402,F401
import sources_model as model                                                                  # noqa: E402

market, ELF = passports.market, os.environ.get("M27_ELF")
load = lambda name: json.loads((HERE / name).read_text(encoding="utf-8"))
needs_elf = unittest.skipUnless(ELF, "NOT RUN: M27_ELF is not set")

# (what is wrong, the line in market_model.py, the wrong line)
MISTAKES = (
    ("funding received is rounded up", "funding = abs(a.units) * (self.f[a.side] - a.f_seen) // whole ", "funding = up(abs(a.units) * (self.f[a.side] - a.f_seen), whole) "),
    ("a gain counts in full at once", "return a.gain * min(RATE, self.collected[a.side] * RATE // a.gain) // RATE if a.gain else 0", "return a.gain"),
    ("margin forgets the price still to come", " + up(units * lag, UNIT) if units", " if units"),
    ("a late target starts at once", "target = report if now - self.slot <= MOST_STEPS else self.target", "target = report"),
    ("one unit too much is liquidated", "        left = units - low\n", "        low = min(units, low + 1)\n        left = units - low\n"),
)


class Gate(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.elf, cls.vm = compile_gate(), None
        cls.vm = machine(cls.elf)

    def test_the_receipts_are_about_this_gate(self):
        sha, source = hashlib.sha256(self.elf).hexdigest(), hashlib.sha256((HERE / "gate/two_sources.crust").read_bytes()).hexdigest()
        for name in ("receipt.json", "proof.json", "agave-receipt.json"):
            self.assertEqual(load("gate/" + name)["elf_sha256"], sha, name)
        lean = load("gate/lean.json")
        self.assertEqual((lean["source_sha256"], lean["verdict"]), (source, "proved"))
        for row in lean["kernel_evidence"]:
            self.assertLessEqual(set(row["axioms"]), {"propext", "Classical.choice", "Quot.sound"})

    def test_a_report_is_used_once(self):
        """M30's policy keeps one time for both sources, the older one, so it takes the newer source's report again. The gate keeps one for each."""
        first = Call()
        (code, answer), _ = run(self.vm, first)
        self.assertEqual(code, 0)
        _, pyth, chainlink = (int.from_bytes(answer[at:at + 8], "little") for at in (0, 8, 16))
        self.assertLess(pyth, chainlink)
        # Pyth has a new report, Chainlink still shows the one that was already used.
        second = Call(pyth=model.pyth(publish_time=pyth + 5), last_pyth=pyth, last_chainlink=chainlink)
        (code, _), _ = run(self.vm, second)
        self.assertEqual((code, code), (expected(second)[0], 7209))
        see = lambda source, published: policy_ref.Observation(True, True, True, True, True, source, published, second.now, 1, 1, 7_500_000_000, 0)
        once = policy_ref.evaluate_quorum(False, True, pyth - 1, see(2, pyth), see(1, chainlink))
        again = policy_ref.evaluate_quorum(False, True, once["new_watermark"], see(2, pyth + 5), see(1, chainlink))
        self.assertEqual((once["accepted"], again["accepted"]), (True, True))


class Market(unittest.TestCase):
    def test_the_two_runtimes_ran_the_same_program(self):
        local, agave = load("market/receipt.json"), load("market/agave-receipt.json")
        self.assertEqual(local["elf_sha256"], agave["elf_sha256"])
        self.assertEqual((local["differences"], agave["differences"]), (0, 0))
        story = local["from_open_to_withdrawal"]
        self.assertEqual(story["winner_received"] + story["loser_received"] + story["left_in_the_vault"], story["deposited"])

    @needs_elf
    def test_the_stories_come_out_again(self):
        elf, stored = market.m27.known(ELF, "v3"), load("market/receipt.json")
        self.assertEqual(market.story(elf)[1], stored["from_open_to_withdrawal"])
        self.assertEqual(market.late(elf), stored["loss_beyond_the_deposit"])
        self.assertEqual(market.one_slot(elf), stored["only_with_a_new_report"])

    @needs_elf
    def test_random_paths_agree(self):
        self.assertEqual(market.paths(market.m27.known(ELF, "v3"), range(5000, 5060))["paths"], 60)

    @needs_elf
    def test_a_wrong_model_is_noticed(self):
        elf, text, right = market.m27.known(ELF, "v3"), (HERE / "market/market_model.py").read_text(encoding="utf-8"), market.Market
        for what, line, wrong in MISTAKES:
            with self.subTest(what):
                self.assertEqual(text.count(line), 1)
                names = {"__name__": right.__module__}
                exec(compile(text.replace(line, wrong), "wrong model", "exec"), names)
                kept = {name: getattr(market, name) for name in ("Market", "Account", "Refused", "BeyondDeposit")}
                try:
                    for name in kept:
                        setattr(market, name, names[name])
                    with self.assertRaises(AssertionError):
                        market.paths(elf, range(300))
                finally:
                    for name, value in kept.items():
                        setattr(market, name, value)


class Passports(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.published = load("passport/passports.json")
        cls.prices = [p for p in cls.published if p["kind"] == "oracle_observation"]

    def test_the_prices_come_out_again(self):
        self.assertEqual(passports.check(self.prices, list(passports.prices())), [])

    def test_no_price_is_called_verified_and_no_step_is_public(self):
        self.assertEqual({p["status"] for p in self.prices}, {"reference_only"})
        self.assertEqual({p["cluster"] for p in self.published if p["kind"] == "market_transition"}, {"localnet"})

    def test_the_steps_form_one_chain(self):
        steps = [p["payload"] for p in self.published if p["kind"] == "market_transition"]
        self.assertIsNone(steps[0]["accounts_sha256_before"])
        for one, two in zip(steps, steps[1:]):
            self.assertEqual(one["accounts_sha256_after"], two["accounts_sha256_before"])

    def test_every_changed_field_is_noticed_even_with_a_new_digest(self):
        derived = list(passports.prices())
        for field in derived[0]:
            if field == "digest_sha256":
                continue
            with self.subTest(field):
                forged = {**derived[0], field: "f" * 64}
                forged["digest_sha256"] = passports.digest(forged)
                self.assertTrue(passports.check([forged, *derived[1:]], derived))
        self.assertTrue(passports.check(derived[1:], derived))                              # one left out
        self.assertTrue(passports.check([derived[1], derived[0], *derived[2:]], derived))   # another order
        self.assertTrue(passports.check([True, *derived[1:]], derived))

    @needs_elf
    def test_all_passports_come_out_again(self):
        self.assertEqual(passports.check(self.published, passports.build(ELF)), [])


if __name__ == "__main__":
    unittest.main()
