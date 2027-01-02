"""Made-up prices for the tests of watch.py. SYNTHETIC: no number here was ever a price, and nothing asks a server.

    python synthetic.py                 writes synthetic.log and synthetic-report.json again, byte for byte

The accounts have the real layout, because the reader refuses anything else. Their prices and times come from the timetable below.
"""
import json
import random
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path[:0] = [str(HERE), str(HERE.parents[1] / "m30/gate")]
import watch                                                                 # noqa: E402
from sources_model import CHAINLINK_FIELDS, PYTH_FIELDS, layout              # noqa: E402
from watch import day, observe                                               # noqa: E402

BEGIN, EVERY, READS = 2_000_000_000, 15, 960                                 # four hours in the year 2033
PLAN = {**day.planned(HERE.parent / "day/plan.json"), "begins_unix": BEGIN, "begins": "SYNTHETIC", "every_seconds": EVERY, "planned_reads": READS, "server": "SYNTHETIC, no server"}
STOPS = ((200, 260, 23), (610, 611, 0))                                      # the watch stops before this read, is started before that one, and leaves so many bytes of a line cut off


def templates():
    row = next(r for r in json.loads((HERE.parent / "reading.json").read_text())["rows"] if r[1] and "same" not in r[3:5])
    return [(owner, bytes.fromhex(data)) for owner, data in row[3:]]


def put(data, fields, **values):
    data = bytearray(data)
    for name, value in values.items():
        at, width = layout(fields)[name]
        data[at:at + width] = value.to_bytes(width, "little", signed=name in ("price", "answer", "publish_time"))
    return bytes(data)


class World:
    """A clock that only moves when somebody waits, and two sources that go by the timetable."""

    def __init__(self, seed=38):
        self.now, self.rng, self.blank = BEGIN - 60, random.Random(seed), templates()
        self.pyth = self.chain = (100 * 10**8, BEGIN - 5)

    def clock(self):
        return self.now

    def sleep(self, seconds):
        self.now += seconds

    def read(self):
        n = (self.now - BEGIN) // EVERY
        self.now += 1                                                        # an answer takes a second
        if n in (50, 51, 400):
            raise OSError(429)
        if n == 700:
            raise TimeoutError("SYNTHETIC")
        price = 100 * 10**8 + self.rng.randrange(-10**7, 10**7)
        if not 300 <= n < 340:                                               # here the first source stands still
            self.pyth = (price, self.now - self.rng.randrange(0, 25))
        if n % 4 == 0 and not 500 <= n < 520:
            self.chain = (price * (102 if 800 <= n < 810 else 100) // 100, self.now - 2)
        (a, x), (b, y) = self.blank
        return 1000 + n, self.now, [(a, put(x, PYTH_FIELDS, price=self.pyth[0], conf=3 * 10**6, publish_time=self.pyth[1])), (b, put(y, CHAINLINK_FIELDS, answer=self.chain[0], timestamp=self.chain[1]))]


def record(path, plan=PLAN, stops=STOPS, world=None):
    """One run for each stop, and a last one to the end."""
    world = world or World()

    def start(stop=lambda n: False):
        watch.run(plan, path, world.read, world.clock, world.sleep, lambda: plan["network"], stop)
    for before, again, cut in stops:
        start(lambda n: n >= before)
        if cut:
            with open(path, "ab") as log:
                log.write(f'[{before},{1000 + before},2000003000,["cut off by a stop'.encode()[:cut])
        world.now = BEGIN + again * EVERY - 3
    start()
    return world


if __name__ == "__main__":
    log = HERE / "synthetic.log"
    log.write_bytes(b"")
    record(log)
    (HERE / "synthetic-report.json").write_text(json.dumps(watch.report(PLAN, log.read_bytes()), indent=1) + "\n")
