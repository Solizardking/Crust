"""The terminal preview: the payment rules in the browser against Lean's recorded answers, the data file against its receipts, and the page in Chromium."""
import json
import os
from hashlib import sha256
from pathlib import Path
import shutil
import subprocess
import sys
import unittest

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
sys.path[:0] = [str(HERE), str(ROOT / "research/crust402")]
import build                                                                # noqa: E402
import crust402                                                             # noqa: E402

RUNNER = """
const C = require(process.argv[1]), big = BigInt;
let s = null, p = null;
const quote = a => ({id: a[0], service: a[1], asset: a[2], amount: a[3], resource: a[4], expires: a[5]});
for (const line of require("fs").readFileSync(0, "utf8").trim().split("\\n")) {
  const [kind, ...a] = line.split(" ").map(big);
  if (kind === 2n) { p = {service: a[0], asset: a[1], most: a[2], expires: a[3]}; s = C.start(a[4], a[5], a[6]); continue; }
  const reason = kind === 0n ? C.deliver(s, quote(a)) : C.pay(p, s, {payTo: a[0], asset: a[1], paid: a[2], transfer: a[3], now: a[4], agreed: a[5] === 1n, quote: quote(a.slice(6))});
  console.log([reason, s.source, s.destination, s.remaining, s.nonce, s.receipts.length, s.delivered.length].join(" "));
}
"""


@unittest.skipUnless(shutil.which("node"), "node is not here, and that is not a pass")
class Rules(unittest.TestCase):
    def test_same_answers_as_lean(self):
        asked = "\n".join(line for n in range(crust402.RUNS) for line in crust402.asked(crust402.made_up_run(n)))
        done = subprocess.run(["node", "-e", RUNNER, str(ROOT / "site/crust402.js")], input=asked, capture_output=True, text=True, timeout=60, check=True)
        receipt = json.loads((ROOT / "research/crust402/receipt.json").read_text())
        answers = done.stdout.strip()
        self.assertEqual((len(answers.splitlines()), sha256(answers.encode()).hexdigest()), (receipt["events"], receipt["events_sha256"]))

    def test_same_words(self):
        done = subprocess.run(["node", "-p", "JSON.stringify(require(process.argv[1]).REASONS)", str(ROOT / "site/crust402.js")], capture_output=True, text=True, timeout=60, check=True)
        self.assertEqual(tuple(json.loads(done.stdout)), crust402.REASONS)


class Data(unittest.TestCase):
    data = json.loads(build.OUT.read_text())

    def test_it_is_what_the_pinned_receipts_say(self):
        try:
            self.assertEqual(self.data, build.build())
        except build.Missing as error:
            self.skipTest(f"{error}, and that is not a pass")

    def test_the_story_adds_up(self):
        story = self.data["story"]
        self.assertEqual(story["program"]["sha256"], next(e for e in self.data["evidence"] if e["id"] == "m32")["artifacts"][0]["sha256"])
        for s in story["steps"]:
            self.assertEqual(s["traders"], s["book"], s["what"])
        first, last, before = story["steps"][0], story["steps"][-1], story["steps"][-2]
        idle = int(first["vault"]) - sum(int(t["capital"]) for t in first["traders"])
        self.assertEqual(int(before["vault"]), idle + int(before["fees"]) + sum(int(t["capital"]) for t in before["traders"]) + int(story["rounding_left_over"]))
        self.assertEqual(int(last["vault"]), int(last["fees"]))

    def test_a_real_money_market_is_no_go(self):
        self.assertEqual(self.data["gates"][-1]["state"], "NO-GO")

    def test_nothing_of_the_payment_test_is_claimed(self):
        states = {row["what"]: row["state"] for row in self.data["settlement"]["rows"]}
        self.assertEqual((states["One test payment"], states["Checked by somebody else"], states["Real money"]), ("NOT RUN", "NOT RUN", "NO-GO"))
        self.assertNotRegex(json.dumps(self.data["settlement"]).lower(), r"verified|audited|anonymous")

    def test_prices_are_recorded_ones_with_gaps(self):
        prices = self.data["prices"]
        self.assertEqual(len(prices["rows"]), prices["planned"])
        for i, source in enumerate(prices["sources"]):
            self.assertEqual(source["fresh"], sum(r[1 + i] is not None and r[1 + i][1] <= 30 for r in prices["rows"]), source["name"])


class Page(unittest.TestCase):
    def test_no_inline_script_and_no_markup_from_data(self):
        page, script = ((ROOT / "site" / f"percolator-terminal-preview.{kind}").read_text() for kind in ("html", "js"))
        self.assertNotRegex(page, r"<script(?![^>]*\bsrc=)|\son\w+=")
        self.assertNotRegex(script, r"innerHTML|outerHTML|insertAdjacentHTML|document\.write|eval\(|localStorage")
        self.assertIn('content="noindex"', page)

    def test_in_a_browser(self):
        modules = os.environ.get("NODE_PATH") or (subprocess.run(["npm", "root", "-g"], capture_output=True, text=True, timeout=60).stdout.strip() if shutil.which("npm") else "")
        env = {**os.environ, "NODE_PATH": modules}
        if not shutil.which("node") or subprocess.run(["node", "-e", "require('playwright')"], env=env, capture_output=True, timeout=60).returncode:
            self.skipTest("node with Playwright is not here, and that is not a pass")
        done = subprocess.run(["node", str(HERE / "browser_check.cjs")], env=env, capture_output=True, text=True, timeout=180)
        self.assertEqual(done.returncode, 0, "\n".join(line for line in (done.stdout + done.stderr).splitlines() if not line.startswith("ok")))


if __name__ == "__main__":
    unittest.main()
