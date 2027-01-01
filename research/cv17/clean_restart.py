"""Ordinary operation: stop after any block, start again in a new process, and get the same bank hashes as Agave 4.5.2.

    PYTHONPATH=.:sdk/python python -B -m research.cv17.clean_restart > NEW.json

``whole_bank`` replays 68 blocks in one process. Here every block gets a process of its own. It reads what the last one saved, and the next
block. It never opens a snapshot, and only the first process does. Before it runs anything it works out again, from the accounts in the file,
the sum of all accounts, the bank hash, the sum of all lamports and the link to the parent. If one is different it does not start.

Nothing here starts a node, holds a key, signs, votes or uses a network. A clean stop is the only one here.
"""
import argparse
from base64 import b64decode, b64encode
from contextlib import contextmanager
import hashlib
import json
import os
from pathlib import Path
import struct
import subprocess
import sys
import tempfile
from types import SimpleNamespace

from blake3 import blake3

from crust_sdk.app import address, address_bytes
from research.cv15 import durable_checkpoint
from research.cv16 import sysvars
from research.cv17 import message, whole_bank as wb
from research.cv_state_01 import pilot

SCHEMA, RECEIPT = "crust/cv17-clean-restart/checkpoint/v1", "crust/cv17-clean-restart/receipt/v1"
ROOT = Path(__file__).resolve().parents[2]
FIELDS = {"schema", "slot", "parent", "signatures", "blockhash", "bank_hash", "capitalization", "price", "slot_time", "accounts", "transactions"}
MORE = 200                              # empty blocks after the last one, more than the 150 that the list of blockhashes holds


class Refused(ValueError):
    """The saved state is not whole, so nothing starts."""


def blocks(evidence):
    """The input, one list of events for each block."""
    out, now = {}, []
    for event in evidence.events():
        now.append(event)
        if "blockhash" in event:
            out[event["slot"]], now = now, []
    return out


class Node:
    """The whole bank and the bank that runs the transactions, between two blocks."""

    def __init__(self, bank, txs, slot_time, last=None):
        self.bank, self.txs, self.slot_time, self.last = bank, txs, slot_time, last
        self.known = sorted(txs.scope - {sysvars.CLOCK, sysvars.RENT})

    def block(self, events, time):
        *transactions, end = events
        bank, slot, signatures, parent = self.bank, end["slot"], 0, self.bank.hash
        bank.open(slot)
        # Programs see the slot of this block and the time of the last one (Agave 4.5.2, runtime/src/bank.rs, update_clock_slot_for_alpenglow).
        self.txs.bank.sysvars[sysvars.CLOCK] = struct.pack("<Q", slot) + bank.accounts[sysvars.CLOCK].data[8:]
        for event in transactions:
            said = self.txs.apply(event)
            if said["status"] in ("unsupported", "blocked"):
                raise wb.Different(f"a transaction that Crust does not run: {said}")
            if said["status"] != "rejected":
                signatures += message.parse(b64decode(event["transaction"])).signers
        self.txs.apply(end)
        for key in self.known:
            bank.change(key, wb.row(self.txs.bank.get(key)))
        blockhash = address_bytes(end["blockhash"])
        bank.close(slot, blockhash, signatures)
        bank.finish(slot, blockhash, signatures, time, self.slot_time)
        self.last = {"parent": address(parent), "signatures": signatures, "blockhash": end["blockhash"]}
        return address(bank.hash)

    def save(self):
        bank = self.bank
        return {"schema": SCHEMA, "slot": bank.slot, **self.last, "bank_hash": address(bank.hash), "capitalization": bank.capital, "price": bank.price, "slot_time": self.slot_time,
                "accounts": {k: [a.lamports, b64encode(a.data).decode(), a.owner, a.executable] for k, a in bank.accounts.items()}, "transactions": self.txs.save()}


def check(saved):
    """The whole bank from a checkpoint, if everything in it fits together."""
    if saved.get("schema") != SCHEMA or set(saved) != FIELDS:
        raise Refused("not a checkpoint of this kind")
    rows = {k: wb.Row(lamports, b64decode(data, validate=True), owner, executable) for k, (lamports, data, owner, executable) in saved["accounts"].items()}
    bank = wb.WholeBank(SimpleNamespace(accounts=rows, slot=saved["slot"], bank_hash=saved["bank_hash"], context=saved, hashes=[(0, saved["blockhash"], saved["price"])]))
    if address(wb.bank_hash(address_bytes(saved["parent"]), saved["signatures"], address_bytes(saved["blockhash"]), bank.total)) != saved["bank_hash"]:
        raise Refused("the accounts do not give the bank hash")
    if sum(a.lamports for a in rows.values()) != saved["capitalization"]:
        raise Refused("the lamports do not add up")
    if struct.unpack_from("<Q", rows[wb.SLOT_HASHES].data, 8)[0] != saved["slot"] - 1 or rows[wb.SLOT_HASHES].data[16:48] != address_bytes(saved["parent"]):
        raise Refused("another parent")
    if struct.unpack_from("<Q", rows[sysvars.CLOCK].data)[0] != saved["slot"]:
        raise Refused("another slot")
    if rows[wb.BLOCKHASHES].data[8:48] != address_bytes(saved["blockhash"]) + struct.pack("<Q", saved["price"]):
        raise Refused("another blockhash or price")
    return bank


@contextmanager
def start(evidence, saved=None):
    """A node from Agave's first snapshot, or from a checkpoint and nothing else."""
    if saved is None:
        before = evidence.snapshot("before")
        with wb.replay(evidence, before) as txs:
            yield Node(wb.WholeBank(before), txs, before.context["ns_per_slot"])
        return
    bank = check(saved)
    with wb.replay(evidence, bank, saved["transactions"]) as txs:
        node = Node(bank, txs, saved["slot_time"], {k: saved[k] for k in ("parent", "signatures", "blockhash")})
        if txs.slot != bank.slot or txs.hashes[-1] != saved["blockhash"] or txs.stale:
            raise Refused("the two banks stopped at different places")
        if wrong := [k for k in node.known if wb.row(txs.bank.get(k)) != bank.accounts.get(k)]:
            raise Refused(f"the two banks hold different accounts: {wrong}")
        yield node


def child(checkpoint, count, tip=None):
    """What one process does. ``tip`` is the bank hash that it must find in the checkpoint."""
    evidence, times = pilot.Evidence(), json.loads(wb.TIMES.read_text())
    if not checkpoint.exists() and tip:
        raise Refused("no checkpoint")
    saved = durable_checkpoint.load(checkpoint) if checkpoint.exists() else None
    if saved is not None and saved.get("bank_hash") != tip:
        raise Refused("not the bank that the last process left")
    with start(evidence, saved) as node:
        todo, out = blocks(evidence), []
        for slot in range(node.bank.slot + 1, min(node.bank.slot + count, max(todo)) + 1):
            out.append([slot, node.block(todo[slot], times[str(slot)])])
        durable_checkpoint.publish(checkpoint, node.save())
    return {"pid": os.getpid(), "from_a_checkpoint": saved is not None, "blocks": out}


def process(checkpoint, count, tip):
    done = subprocess.run([sys.executable, "-B", "-m", "research.cv17.clean_restart", "--child", str(checkpoint), str(count), *([tip] if tip else [])],
                          cwd=ROOT, env={**os.environ, "PYTHONPATH": ".:sdk/python"}, capture_output=True, text=True, timeout=120)
    if done.returncode:
        raise Refused(done.stderr.strip().splitlines()[-1])
    return json.loads(done.stdout)


def restarts(folder, every=1):
    """All 68 blocks with a new process after every ``every`` of them. Returns what each process said and the last checkpoint."""
    checkpoint, out, tip = Path(folder) / "state.json", [], None
    while not out or out[-1]["blocks"][-1][0] < 72:
        out.append(process(checkpoint, every, tip))
        tip = out[-1]["blocks"][-1][1]
    return out, durable_checkpoint.load(checkpoint)


def go_on(bank, slot_time, count=MORE):
    """Empty blocks with made-up blockhashes and times. No one else ran these: they only compare two banks of Crust."""
    time, out = struct.unpack("<q", bank.accounts[wb.NANOSECONDS].data)[0], []
    for slot in range(bank.slot + 1, bank.slot + count + 1):
        time, blockhash = time + 400_000_000, hashlib.sha256(f"crust empty block {slot}".encode()).digest()
        bank.open(slot)
        bank.close(slot, blockhash, 0)
        out.append(bank.finish(slot, blockhash, 0, time, slot_time))
    return out


def receipt():
    evidence = pilot.Evidence()
    log, after = wb.logged(evidence), evidence.snapshot("after")
    with tempfile.TemporaryDirectory() as folder:
        said, saved = restarts(folder)
    rows = [row for s in said for row in s["blocks"]]
    if wrong := [slot for slot, own in rows if own != log[slot]["bank_hash"]]:
        raise wb.Different(f"slots {wrong}")
    restarted, recovered = check(saved), wb.WholeBank(after)
    if restarted.accounts != {k: wb.row(a) for k, a in after.accounts.items()} or restarted.hash != recovered.hash or restarted.total != recovered.total:
        raise wb.Different("the last snapshot has other accounts")
    if go_on(restarted, saved["slot_time"]) != go_on(recovered, after.context["ns_per_slot"]):
        raise wb.Different("the two banks go different ways")
    return {
        "schema": RECEIPT, "reference": "Agave 4.5.2, one private node: its log for each block, and its snapshots of slots 4 and 72",
        "blocks": len(rows), "processes": len({s["pid"] for s in said}), "processes_that_read_a_snapshot": sum(not s["from_a_checkpoint"] for s in said),
        "bank_hashes_same_as_agave": len(rows), "different": 0, "last_bank_hash": rows[-1][1],
        "ancestry": {"links_checked_at_a_start": sum(s["from_a_checkpoint"] for s in said), "from_slot": 5, "to_slot": 72},
        "recovery_from_the_last_agave_snapshot": {"accounts": len(after.accounts), "accounts_same_as_after_all_restarts": len(after.accounts),
                                                  "empty_blocks_after_it": MORE, "same_hashes_from_both": MORE, "those_blocks_were_also_run_by_agave": False},
        "state_sha256": hashlib.sha256(blake3(json.dumps(saved, sort_keys=True).encode()).digest()).hexdigest(),
        "claims": {"clean_stop_only": True, "crash_or_power_loss": False, "clock_value_read_by_a_transaction": False, "snapshot_authenticated_by_votes": False, "epoch_boundary": False,
                   "more_than_one_validator": False, "public_cluster_readiness": False, "voting_authorized": False, "reviewed_by_someone_else": False},
    }


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--child", nargs="+", metavar=("CHECKPOINT", "COUNT"))
    if given := parser.parse_args().child:
        print(json.dumps(child(Path(given[0]), int(given[1]), *given[2:3])))
    else:
        print(json.dumps(receipt(), indent=1))


if __name__ == "__main__":
    main()
