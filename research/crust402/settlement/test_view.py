import unittest

import view as V


class View(unittest.TestCase):
    def setUp(self):
        self.given = V.story()

    def words(self):
        return [r["status"] for r in V.view(self.given)["steps"]]

    def test_the_story_is_simulated_and_no_program_is_claimed(self):
        self.assertEqual(self.words(), ["simulated", "not run", "simulated", "simulated", "simulated"])
        got = V.view(self.given)
        self.assertEqual((got["on_a_network"], got["repeated_by_somebody_else"]), (False, False))

    def test_a_transfer_that_does_not_fit_hands_nothing_over(self):
        for name, wrong in (("amount", 251), ("final", False), ("failed", True), ("network", 2), ("payer", 6)):
            self.given = V.story()
            self.given["evidence"][name] = wrong
            self.assertEqual(self.words()[3:], ["not run", "not run"], name)
        self.given["evidence"] = None
        self.assertEqual(self.words()[3:], ["not run", "not run"])

    def test_a_status_cannot_be_written_in(self):
        for more in ({"status": "seen on a test network"}, {"independent": True}):
            self.assertRaises(ValueError, V.view, {**self.given, **more})
        self.assertRaises(ValueError, V.view, {**self.given, "made_up": False})
        self.assertRaises(ValueError, V.view, {**self.given, "made_up": 1})

    def test_only_the_known_words(self):
        self.assertLessEqual(set(self.words()), set(V.STATUS))


if __name__ == "__main__":
    unittest.main()
