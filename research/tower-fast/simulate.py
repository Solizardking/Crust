#!/usr/bin/env python3
"""Run a made-up network through partitions and look for two conflicting confirmed blocks.

Written from Agave's rules, not from the Lean files, so it is a second reading of the same thing.
Nothing here signs, connects or votes. Stakes, blocks and votes are small numbers in memory.
"""
import argparse
import json
import random

DEPTH = 31


class Net:
    """Blocks are indexes. A block has a slot and a parent; the slot rises along every chain."""

    def __init__(self, rng, rule, faulty_pct, n):
        self.rng, self.rule = rng, rule
        self.n = n
        self.stake = [rng.randint(20, 60) for _ in range(self.n)]
        self.total = sum(self.stake)
        order = list(range(self.n))
        rng.shuffle(order)
        self.bad, weight = set(), 0
        for v in order:
            if 100 * (weight + self.stake[v]) <= faulty_pct * self.total:
                self.bad.add(v)
                weight += self.stake[v]
        self.faulty = weight
        self.slot, self.anc = [0], [frozenset([0])]   # block 0 is genesis; anc holds the block itself
        self.log = []                                  # (voter, block, tower after the vote)
        self.towers = [([], None) for _ in range(self.n)]
        self.last = [None] * self.n
        self.seen = [set() for _ in range(self.n)]     # indexes into the log
        self.known = [{0} for _ in range(self.n)]
        self.voted = {}                                # block -> voters

    def le(self, a, b):
        return a in self.anc[b]

    def add(self, slot, parent):
        self.slot.append(slot)
        self.anc.append(self.anc[parent] | {len(self.slot) - 1})
        return len(self.slot) - 1

    @staticmethod
    def push(tower, block, slot):
        votes, root = list(tower[0]), tower[1]         # oldest first: [block, slot, confirmations]
        while votes and votes[-1][1] + 2 ** votes[-1][2] < slot:
            votes.pop()
        kept = list(votes)
        if len(votes) == DEPTH:
            root = votes.pop(0)[0]
        votes.append((block, slot, 1))
        size = len(votes)
        votes = [(b, s, c + 1) if size > i + c else (b, s, c) for i, (b, s, c) in enumerate(votes)]
        return (votes, root), kept

    def side(self, c, last, target):
        """Agave's is_valid_switching_proof_vote."""
        if self.le(last, c):
            return False
        if self.rule == "no-side":
            return True
        fork = max(self.anc[c] & self.anc[last], key=lambda b: self.slot[b])
        return self.le(fork, target)

    def may_switch(self, v, target):
        last, weight, counted = self.last[v], 0, set()
        for i in self.seen[v]:
            p, c, tower = self.log[i]
            if p in counted or not self.side(c, last, target):
                continue
            newer = self.slot[c] > self.slot[last]
            locked = any(not self.le(b, last) and s + 2 ** k >= self.slot[last] for b, s, k in tower[0])
            if newer or locked:
                counted.add(p)
                weight += self.stake[p]
        return 100 * weight > 38 * self.total

    def may_vote(self, v, block):
        last, slot = self.last[v], self.slot[block]
        if last is None:
            return True
        if slot <= self.slot[last]:
            return False
        tower, kept = self.push(self.towers[v], block, slot)
        if self.rule != "no-lockout" and not all(self.le(b, block) for b, _, _ in kept):
            return False
        return self.le(last, block) or self.rule == "no-switch" or self.may_switch(v, block)

    def deep_enough(self, v, block):
        """Agave's vote threshold: the vote 8 back needs two thirds. (Its checks 4 and 5 back only log.)
        It bounds how long a cut-off side can lock itself. Safety does not rest on it."""
        tower, _ = self.push(self.towers[v], block, self.slot[block])
        if len(tower[0]) <= 8:
            return True
        base = tower[0][-9][0]
        weight = sum(self.stake[p] for p in {self.log[i][0] for i in self.seen[v] if self.le(base, self.log[i][1])})
        return 3 * weight > 2 * self.total

    def vote(self, v, block):
        if v in self.bad:
            tower = ([(block, self.slot[block], 1)], None)
        else:
            tower, _ = self.push(self.towers[v], block, self.slot[block])
            self.towers[v] = tower
        self.last[v] = block
        self.log.append((v, block, tower))
        self.voted.setdefault(block, set()).add(v)
        return len(self.log) - 1

    def head(self, v):
        """Heaviest fork by the latest vote seen from each voter, as a node would pick it."""
        latest = {}
        for i in self.seen[v]:
            p, b, _ = self.log[i]
            if p not in latest or self.slot[b] > self.slot[latest[p]]:
                latest[p] = b
        node, known = 0, self.known[v]
        while True:
            kids = [b for b in known if b != node and self.le(node, b)
                    and len(self.anc[b]) == len(self.anc[node]) + 1]
            if not kids:
                return node
            node = max(kids, key=lambda k: (sum(self.stake[p] for p, b in latest.items() if self.le(k, b)), -k))

    def confirmed(self, mul, div, strict):
        out = []
        for block, who in self.voted.items():
            if self.rule == "count-descendants":
                who = set().union(*(w for b, w in self.voted.items() if self.le(block, b)))
            weight = sum(self.stake[v] for v in who)
            if weight * div > mul * self.total or (not strict and weight * div == mul * self.total):
                out.append(block)
        return out

    def conflict(self, blocks):
        return any(not self.le(a, b) and not self.le(b, a) for a in blocks for b in blocks)


def run(seed, rule, faulty_pct, phases):
    rng = random.Random(f"{seed}/{rule}/{faulty_pct}")
    net, slot = Net(rng, rule, faulty_pct, 24), 0
    last_heal = 0
    for length, parts, gap in phases:
        slot += gap                                     # skipped slots: lockouts run out in slots, not seconds
        group = [rng.randrange(parts) for _ in range(net.n)]
        if parts == 1:
            last_heal = slot + 1
        for _ in range(length):
            slot += 1
            made = []
            for g in range(parts):
                members = [v for v in range(net.n) if group[v] == g and v not in net.bad]
                if not members or rng.random() < .15:
                    continue
                leader = rng.choice(members)
                parent = net.head(leader)
                made.append((g, net.add(slot, parent)))
                if rng.random() < .1 and net.bad:       # a faulty leader makes a second block for the slot
                    made.append((g, net.add(slot, net.head(rng.choice(members)))))
            fresh = []
            for g, block in made:
                for v in net.bad:                       # faulty stake votes for everything
                    fresh.append((net.vote(v, block), g))
                for v in range(net.n):
                    if group[v] == g and v not in net.bad and rng.random() < .97:
                        net.known[v] |= net.anc[block]
            for v in range(net.n):
                if v in net.bad:
                    continue
                want = net.head(v)
                if want and rng.random() < .95 and net.deep_enough(v, want) and net.may_vote(v, want):
                    fresh.append((net.vote(v, want), group[v]))
            for i, g in fresh:
                sender = net.log[i][0]
                for v in range(net.n):
                    if (sender in net.bad or group[v] == g) and rng.random() < .9:
                        net.seen[v].add(i)
                        net.known[v] |= net.anc[net.log[i][1]]
        # a heal delivers what was lost
        if parts == 1:
            for v in range(net.n):
                net.seen[v] = set(range(len(net.log)))
    fast, slow = net.confirmed(4, 5, False), net.confirmed(2, 3, True)
    return {"fast": len(fast), "slow": len(slow), "fast_conflict": net.conflict(fast),
            "slow_conflict": net.conflict(slow), "healed": any(net.slot[b] >= last_heal for b in slow),
            "forks": len(net.slot) - 1 - max(map(len, net.anc)) + 1,
            "votes": len(net.log), "faulty_pct": round(100 * net.faulty / net.total, 2)}


PHASES = [(8, 1, 0), (14, 2, 0), (10, 1, 300), (14, 3, 0), (12, 1, 300)]


def hostile(seed, rule, faulty_pct):
    """No fork choice at all. Correct voters take any vote the rules allow, on any old view of the log,
    and blocks are built to pull them off whatever is popular."""
    rng = random.Random(f"hostile/{seed}/{rule}/{faulty_pct}")
    net, slot = Net(rng, rule, faulty_pct, 9), 0
    good = [v for v in range(net.n) if v not in net.bad]
    side = {v: rng.random() < .3 for v in good}
    for step in range(rng.randint(5, 12)):
        slot += rng.choice((1, 1, 1, 2, 3, 5))
        parent = rng.randrange(max(0, len(net.slot) - 5), len(net.slot))
        blocks = [net.add(slot, parent)]
        if rng.random() < .3:
            blocks.append(net.add(slot, rng.randrange(len(net.slot))))
        for block in blocks:
            for v in net.bad:
                net.vote(v, block)
        crowd = rng.random() < .75
        for v in good:
            if side[v] and step < 4 and not crowd:
                continue
            upto = len(net.log)
            net.seen[v] |= {i for i in range(upto) if rng.random() < .8}
            block = blocks[0] if crowd or len(blocks) == 1 else rng.choice(blocks)
            if rng.random() < (.95 if crowd else .6) and net.may_vote(v, block):
                net.vote(v, block)
    fast, slow = net.confirmed(4, 5, False), net.confirmed(2, 3, True)
    return {"fast": len(fast), "slow": len(slow), "votes": len(net.log),
            "fast_conflict": net.conflict(fast), "slow_conflict": net.conflict(slow)}


RULES = ("agave", "no-switch", "no-lockout", "no-side", "count-descendants")


def suite(heal_runs, hostile_runs):
    heal, attack = [], []
    for faulty in (0, 4.66, 18):
        rows = [run(s, "agave", faulty, PHASES) for s in range(heal_runs)]
        heal.append({"rule": "agave", "faulty_limit_pct": faulty, "runs": heal_runs,
                     "votes": sum(r["votes"] for r in rows), "side_blocks": sum(r["forks"] for r in rows),
                     "fast_blocks": sum(r["fast"] for r in rows), "two_thirds_blocks": sum(r["slow"] for r in rows),
                     "runs_with_fast_conflict": sum(r["fast_conflict"] for r in rows),
                     "runs_with_two_thirds_conflict": sum(r["slow_conflict"] for r in rows),
                     "runs_confirming_after_last_heal": sum(r["healed"] for r in rows)})
    for rule, faulty in [("agave", 4.66)] + [(r, 18) for r in RULES] + [("agave", 30)]:
        rows = [hostile(s, rule, faulty) for s in range(hostile_runs)]
        attack.append({"rule": rule, "faulty_limit_pct": faulty, "runs": hostile_runs,
                       "votes": sum(r["votes"] for r in rows), "fast_blocks": sum(r["fast"] for r in rows),
                       "two_thirds_blocks": sum(r["slow"] for r in rows),
                       "runs_with_fast_conflict": sum(r["fast_conflict"] for r in rows),
                       "runs_with_two_thirds_conflict": sum(r["slow_conflict"] for r in rows)})
    return {"schema": "crust/tower-fast-simulation/v1", "partitions": PHASES,
            "partition_and_heal": heal, "hostile": attack}


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--heal", type=int, default=12, help="partition runs per faulty stake")
    ap.add_argument("--hostile", type=int, default=10000, help="hostile runs per rule")
    ap.add_argument("--json", help="write the result here")
    args = ap.parse_args()
    result = suite(args.heal, args.hostile)
    for row in result["partition_and_heal"] + result["hostile"]:
        print(json.dumps(row))
    if args.json:
        with open(args.json, "w", encoding="utf-8", newline="\n") as f:
            f.write(json.dumps(result, indent=1) + "\n")
