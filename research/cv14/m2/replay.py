"""Store the M1 sequence as blocks, stop the process by force at many points, and compare every digest.

    PYTHONPATH=.:sdk/python python -B -m research.cv14.m2.replay
"""
from collections import Counter
import hashlib
import json
import os
from pathlib import Path
import signal
import subprocess
import sys
import tempfile

from research.cv14.m1.bank import Config
from research.cv14.m1.replay import sequence
from .bank import Bank
from .store import SCHEMA, Store

HERE = Path(__file__).resolve().parent
SIZE = 10               # transactions in a block
POINTS = ("after a transaction", "while writing", "before the commit", "after the commit")
KILLS = [(point, n) for point in POINTS for n in (1, 17, 40)]


def blocks():
    accounts, steps = sequence()
    return accounts, [steps[i:i + SIZE] for i in range(0, len(steps), SIZE)]


def run(path, kill=None):
    """Start or continue the file. ``kill`` is (point, block): the process sends itself SIGKILL there."""
    def checkpoint(point, n):
        nonlocal seen
        if kill == (point, n):
            seen += 1
            if seen == 2 or point in ("before the commit", "after the commit"):
                os.kill(os.getpid(), signal.SIGKILL)
    seen = 0
    accounts, todo = blocks()
    exists = Path(path).exists()
    store = Store.open(path, checkpoint=checkpoint) if exists else Store.create(path, accounts, Config(5000, 6960), checkpoint=checkpoint)
    if kill:
        store.db.execute("PRAGMA cache_size=1")     # unfinished blocks then reach the file, not only memory
    for txs in todo[store.n:]:
        store.append(txs)
    return store


def child(path, kill):
    return subprocess.run([sys.executable, "-B", "-m", "research.cv14.m2.replay", "--child", str(path), json.dumps(kill)],
                          cwd=HERE.parents[2], capture_output=True, text=True, timeout=60)


def report():
    with tempfile.TemporaryDirectory(prefix="crust-cv14-m2-") as tmp:
        whole = run(Path(tmp) / "whole.db")
        want, seen = whole.digests(), Counter()
        for (body,) in whole.db.execute("SELECT body FROM blocks"):
            seen.update(outcome[0] for _, _, outcome in json.loads(body))
        whole.replay()
        # The state of each block, read back from the file, equals a bank that never touched a file.
        accounts, todo = blocks()
        bank = Bank(accounts, Config(5000, 6960))
        for n, txs in enumerate([[], *todo]):
            for tx in txs:
                bank.execute(tx)
            if whole.state(n).accounts != bank.accounts:
                raise AssertionError(f"block {n} was stored wrongly")
        whole.close()

        stops = []
        for i, (point, n) in enumerate(KILLS):
            path = Path(tmp) / f"stopped-{i}.db"
            stopped = child(path, (point, n))
            if stopped.returncode != -signal.SIGKILL:
                raise AssertionError(f"{point} {n}: the process was not killed: {stopped.returncode} {stopped.stderr}")
            unfinished = path.with_name(path.name + "-journal").exists()
            store = Store.open(path)
            kept = store.n
            if kept != (n if point == "after the commit" else n - 1) or store.digests() != want[:kept + 1]:
                raise AssertionError(f"{point} {n}: block {kept} is the last one after the stop")
            store.close()
            again = run(path)
            if again.digests() != want:
                raise AssertionError(f"{point} {n}: other digests after continuing")
            again.replay()
            again.close()
            stops.append({"stopped": point, "in_block": n, "blocks_kept": kept, "write_was_undone": unfinished})
        # One file, stopped again and again.
        path = Path(tmp) / "often.db"
        for point, n in sorted(KILLS, key=lambda k: (k[1], POINTS.index(k[0]))):
            if child(path, (point, n)).returncode != -signal.SIGKILL:
                raise AssertionError(f"{point} {n}: the process was not killed")
        often = run(path)
        if often.digests() != want:
            raise AssertionError("other digests after many stops")
        often.close()
    source = {f: hashlib.sha256((HERE / f).read_bytes()).hexdigest() for f in ("bank.py", "store.py", "replay.py", "../m1/bank.py", "../m1/rules.crust")}
    return {"schema": "crust/cv14-m2-recovery/v1", "interface": Bank.schema, "storage": SCHEMA, "source_sha256": source,
            "blocks": len(want) - 1, "transactions_in_a_block": SIZE, "outcomes": dict(sorted(seen.items())),
            "forced_exits": stops, "one_file_stopped": len(KILLS), "all_digests_equal_the_uninterrupted_run": True,
            "final_state_sha256": want[-1][0], "final_chain_sha256": want[-1][1],
            "scope": "SIGKILL of the process. Power loss and faulty disks were not tested. Not Solana blocks."}


if __name__ == "__main__":
    if sys.argv[1:2] == ["--child"]:
        run(sys.argv[2], tuple(json.loads(sys.argv[3]))).close()
    else:
        print(json.dumps(report(), indent=2, sort_keys=True))
