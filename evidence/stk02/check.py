"""STK-02: compare an event machine, a calendar, and hand-worked traces."""
import csv
from dataclasses import dataclass, replace
from pathlib import Path
import sys

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parents[1]))
from compiler.interp import call, load_module

MODULE = load_module((HERE / "epoch.crust").read_text(encoding="utf8"))


@dataclass(frozen=True)
class State:
    phase: str = "empty"
    epoch: int = 0
    principal: int = 0
    paid: int = 0
    earned: int = 0
    discarded: int = 0

    @property
    def held(self):
        return self.principal + self.earned - self.paid


def step(s, action, epoch, amount=0):
    if type(epoch) is not int or type(amount) is not int:
        raise ValueError("integers required")
    if action == "init" and s.phase == "empty" and epoch == 0 and amount > 0:
        return State("ready", principal=amount)
    if amount:
        raise ValueError("only init takes units")
    if action == "advance" and epoch == s.epoch + 1:
        next_phase = {"ready": "ready", "warming": "active", "active": "active",
                      "cooling": "inactive", "inactive": "inactive"}
        if s.phase in next_phase:
            units = s.principal if s.phase in ("active", "cooling") else 0
            gain, dust = divmod(units, 10)
            return replace(s, phase=next_phase[s.phase], epoch=epoch,
                           earned=s.earned + gain, discarded=s.discarded + dust)
    if epoch == s.epoch:
        if action == "delegate" and s.phase == "ready":
            return replace(s, phase="warming")
        if action == "exit" and s.phase == "active":
            return replace(s, phase="cooling")
        if action == "withdraw" and s.phase == "inactive":
            return replace(s, phase="closed", paid=s.held)
    raise ValueError((s.phase, action, epoch))


def fixtures():
    states = {}
    with (HERE / "traces.csv").open(encoding="utf8", newline="") as f:
        for n, row in enumerate(csv.DictReader(f), 1):
            name, action = row["case"], row["action"]
            amount = int(row["held"]) if action == "init" else 0
            s = step(states.get(name, State()), action, int(row["epoch"]), amount)
            actual = (s.epoch, s.phase, s.held, s.paid, s.earned, s.discarded)
            assert list(map(str, actual)) == list(row.values())[2:], (n, row, actual)
            states[name] = s
    assert n == 19 and set(states) == {"before", "after", "dust"}
    assert all(s.phase == "closed" for s in states.values())
    print(n, "fixture rows matched")


def boundaries():
    def reject(s, *args):
        snapshot = replace(s)
        try:
            step(s, *args)
        except ValueError:
            assert s == snapshot
            return
        raise AssertionError(args)

    for amount in (0, -1, True, 1.5):
        reject(State(), "init", 0, amount)
    for action in ("delegate", "exit", "withdraw", "advance"):
        reject(State(), action, int(action == "advance"))
    s = step(State(), "init", 0, 99)
    s = step(s, "delegate", 0)
    reject(s, "exit", 0)
    reject(s, "delegate", 0)
    s = step(s, "advance", 1)
    for e in range(1, 1001):
        reject(s, "withdraw", e)
        if e == 1000:
            s = step(s, "exit", e)
        s = step(s, "advance", e + 1)
    assert (s.held, s.discarded) == (9099, 9000)
    for e in range(1001, 1101):
        assert step(s, "withdraw", e).paid == 9099
        s = step(s, "advance", e + 1)
    assert step(s, "withdraw", 1101).paid == 9099
    limit = (1 << 64) - 1
    assert call(MODULE, "credit", limit) == 1844674407370955161
    assert call(MODULE, "earns", limit-1, True, limit, limit)
    assert not call(MODULE, "released", True, limit, limit)
    print("long hold, 101 withdrawal times and u64 predicate edges matched")


def grid():
    checks = rejects = 0
    for units in (1, 9, 10, 11, 27, 99, 100, 101):
        for entry in range(4):
            for delay in range(1, 7):
                end = entry + delay
                s = step(State(), "init", 0, units)
                for e in range(end + 3):
                    if e == entry:
                        s = step(s, "delegate", e)
                    if e == end:
                        s = step(s, "exit", e)
                    exiting = e >= end
                    args = (entry, exiting, end if exiting else 0, e)
                    earns = call(MODULE, "earns", *args)
                    released = call(MODULE, "released", *args[1:])
                    assert earns == (s.phase in ("active", "cooling"))
                    assert released == (s.phase == "inactive")
                    for action, when in [("advance", e), ("advance", e+2),
                                         ("init", e), ("withdraw", e), ("exit", e)]:
                        if action == "withdraw" and released:
                            continue
                        if action == "exit" and s.phase == "active":
                            continue
                        try:
                            step(s, action, when, units if action == "init" else 0)
                        except ValueError:
                            rejects += 1
                        else:
                            raise AssertionError((s, action, when))
                    t = step(s, "advance", e + 1)
                    count = max(0, min(e, end) - entry)
                    assert t.earned == count * call(MODULE, "credit", units)
                    assert 10 * t.earned + t.discarded == count * units
                    assert t.held + t.paid == units + t.earned
                    s = t
                    checks += 1
                s = step(s, "withdraw", s.epoch)
                assert s.held == 0 and s.paid == units + delay * (units // 10)
                try:
                    step(s, "withdraw", s.epoch)
                except ValueError:
                    rejects += 1
                else:
                    raise AssertionError("duplicate withdrawal")
    print(checks, "epoch comparisons;", rejects, "invalid actions rejected")


if __name__ == "__main__":
    if not __debug__:
        raise SystemExit("run with assertions enabled")
    fixtures()
    grid()
    boundaries()
