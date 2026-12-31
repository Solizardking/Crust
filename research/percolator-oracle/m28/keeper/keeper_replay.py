"""The keeper itself against M27's real program in LiteSVM, with a clock, landing delays, losses and late arrivals.

    python keeper_replay.py --elf PATCHED-V3.so [--keeper OTHER/keeper.py] [--rounds 40]

The account bytes are the recorded ones of Chainlink on Devnet. The network is a model: every request takes time, "confirmed" is behind, and a
transaction lands after a random delay, sometimes late, sometimes never. So the result compares keepers. It is no measurement of Devnet.
"""
import argparse
import base64
import importlib.util
import json
from pathlib import Path
import random
import sys
import types

HERE = Path(__file__).resolve().parent
sys.path[:0] = [str(HERE.parent)]
import sources                                                                                                      # noqa: E402
from solders.transaction import Transaction                                                                         # noqa: E402

SLOT, ASK, CONFIRMED = .24, .06, 2                                           # seconds of a slot and of a request, slots that "confirmed" is behind


def load(path):
    spec = importlib.util.spec_from_file_location("a_keeper", path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


class Network:
    def __init__(self, elf, seed, late, lost):
        self.random, self.late, self.lost = random.Random(seed), late, lost
        self.link, self.desk, self.feed, _, self.at, self.rows = sources.opened(elf, json.loads(sources.RECORDS["chainlink-devnet"].read_text()))
        self.now, self.row, self.queue, self.errors, self.watch = 0.0, 0, [], {}, []
        self.first, self.next_look, self.real = self.rows[0][0], 0.0, self.link.step
        self.sent = 0
        self.set()
        while self.desk.priced_at() < self.slot() or self.desk.price() != sources.price_e6(self.rows[self.row][2]):
            self.real("cranks", [*self.desk.budget, *[self.desk.crank_instruction(self.feed, 2)] * max(1, min(20, (self.slot() - self.desk.priced_at()) // 4))])
        self.desk.trade("open 10 units", 10)

    def slot(self):
        return self.first + int(self.now / SLOT)

    def set(self):
        slot = self.slot()
        while self.row + 1 < len(self.rows) and self.rows[self.row + 1][0] <= slot:
            self.row += 1
        base, clock, data = self.rows[self.row]
        self.at(slot, clock + int((slot - base) * SLOT), data)

    def ask(self):
        self.link.step = self.link.try_only
        self.desk.trade("would a trade pass?", 1)
        self.link.step = self.real
        return self.link.tried

    def sleep(self, seconds):
        """Time passes in steps of 50 ms. Transactions land in their slot, and a watcher looks every half second."""
        end = self.now + seconds
        while self.now < end:
            self.now = min(end, self.now + .05)
            due = sorted(item for item in self.queue if item[0] <= self.now)
            self.queue = [item for item in self.queue if item[0] > self.now]
            for _, number, name, raw in due:
                self.set()
                self.errors[name] = (self.run(raw), self.slot())
            if self.now >= self.next_look:
                self.next_look += .5
                self.set()
                self.watch.append(self.ask())

    def run(self, raw):
        count = len(Transaction.from_bytes(raw).message.instructions) - 2
        try:
            self.real("cranks", [*self.desk.budget, *[self.desk.crank_instruction(self.feed, 2)] * count])
        except AssertionError as refused:
            return refused.args[0][1]

    def rpc(self, method, *params):
        self.sleep(ASK)
        if method == "sendTransaction":
            self.sent += 1
            name, luck = f"tx{self.sent}", self.random.random()
            delay = SLOT * self.random.uniform(1, 3.5) + (self.random.uniform(1, 8) if luck < self.late else 0)
            if luck < 1 - self.lost:
                self.queue.append((self.now + delay, self.sent, name, base64.b64decode(params[0])))
            return name
        if method == "getSignatureStatuses":
            done = [self.errors.get(name) for name in params[0]]
            return {"value": [{"confirmationStatus": "confirmed", "err": x[0]} if x and x[1] <= self.slot() - CONFIRMED else None for x in done]}
        return {"getSlot": self.slot() - CONFIRMED, "getLatestBlockhash": {"value": {"blockhash": "1" * 32}}, "getBalance": {"value": 10**9}}[method]


def trial(module, elf, seed, rounds, late, lost, folder):
    net = Network(elf, seed, late, lost)
    module.time = types.SimpleNamespace(sleep=net.sleep, strftime=lambda *_: "one day", gmtime=lambda: None, monotonic=lambda: net.now, time=lambda: net.now)

    class Link(module.Link):
        rpc = staticmethod(net.rpc)
    operator = module.Operator(Link(net.link.payer), json.loads((HERE / "market.json").read_text()))

    def priced_at():
        net.sleep(ASK)
        return net.desk.priced_at()

    def would_pass():
        net.sleep(4 * ASK)
        net.set()
        return net.ask()
    operator.desk, operator.would_pass = types.SimpleNamespace(priced_at=priced_at, crank_instruction=net.desk.crank_instruction), would_pass
    operator.feed = net.feed
    whys = {}
    end = net.rows[-1][1] - net.rows[0][1] - 40
    for _ in range(rounds):
        if net.now > end:
            break
        begun = net.now
        before, after, why = operator.round()
        whys[str(why)] = whys.get(str(why), 0) + 1
        net.sleep(max(0, begun + (module.EVERY if why is None and after is None else 60) - net.now))
    return net.watch, net.sent, whys, net.now


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--elf", required=True)
    parser.add_argument("--keeper", type=Path, default=HERE / "keeper.py")
    parser.add_argument("--rounds", type=int, default=40)
    parser.add_argument("--seeds", type=int, default=4)
    args = parser.parse_args()
    elf, module = sources.compare.known(args.elf, "v3"), load(args.keeper)
    for name, late, lost in (("a good network", 0, 0), ("5% late by 1 to 8 seconds, 2% lost", .05, .02), ("20% late, 10% lost", .2, .1)):
        watch, sent, seconds, whys = [], 0, 0, {}
        for seed in range(args.seeds):
            found = trial(module, elf, seed, args.rounds, late, lost, None)
            watch, sent, seconds = watch + found[0], sent + found[1], seconds + found[3]
            for key, value in found[2].items():
                whys[key] = whys.get(key, 0) + value
        longest = run = 0
        for x in watch:
            run = 0 if x is None else run + 1
            longest = max(longest, run)
        print(json.dumps({"network": name, "looks": len(watch), "open_percent": round(100 * watch.count(None) / len(watch), 2), "longest_not_open_seconds": longest / 2,
                          "refused": {str(c): watch.count(c) for c in sorted({x for x in watch if x is not None}, key=str)}, "test_sol_a_day": round(sent * 5e-6 * 86400 / seconds, 3), "rounds": whys}))


if __name__ == "__main__":
    main()
