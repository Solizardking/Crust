"""Imports the saved state into the Crust bank, runs the saved blocks, compares with Agave, and stops and continues in new processes.

    PYTHONPATH=.:sdk/python python -B -m research.cv_state_01.pilot > NEW.json      # offline, no Agave

``execute`` makes the Crust results from the snapshot and the blocks only. Agave's answers are read later, by ``compare``.
"""
import argparse
from collections import Counter
import hashlib
from importlib import metadata
import json
import os
from pathlib import Path
import re
import signal
import subprocess
import sys
import tempfile

from research.cv14.m1.bank import ABSENT, Account
from research.cv15 import durable_checkpoint
from research.cv_state_01 import snapshot, state

HERE = Path(__file__).resolve().parent
EVIDENCE = HERE / "evidence"
ROOT = HERE.parents[1]
BASE = "dcdb1c382921d87602edc61656fb51dcd7950a99"           # the CV-17 draft that this pilot is built on
PACKAGES = ("blake3", "solders", "z3-solver", "zstandard")
#: Where a process stops after a whole checkpoint, and where one is killed while it writes one.
STOPS, KILLS = 12, 6
KILLED = ("before the checkpoint is written", "before it takes the place of the old one", "after it took the place")
SOURCES = ["research/cv14/m1/bank.py", "research/cv14/m1/rules.crust", "research/cv14/m2/agave.py", "research/cv14/m2/bank.py", "research/cv14/m3/bank.py", "research/cv14/m4/bank.py",
           "research/cv15/durable_checkpoint.py", *(f"research/cv16/{n}.py" for n in ("bank", "instructions", "invoke", "sbpf", "syscalls")), "research/cv17/message.py",
           *(f"research/cv_state_01/{n}.py" for n in ("capture", "corpus", "pilot", "snapshot", "state")), "research/cv11/bin.crust", "research/cv16/box.crust"]


class Changed(ValueError):
    """A saved file is not the one in the manifest."""


class Evidence:
    """The saved files. Each is checked against the manifest when it is read."""

    def __init__(self, folder=EVIDENCE):
        self.folder = Path(folder)
        self.manifest = json.loads((self.folder / "manifest.json").read_text())

    def raw(self, name):
        data = (self.folder / name).read_bytes()
        if hashlib.sha256(data).hexdigest() != self.manifest["files_sha256"].get(name):
            raise Changed(name)
        return data

    def snapshot(self, what):
        name = self.manifest["snapshots"][what]
        return snapshot.read(self.raw(name), name.split("/")[-1])

    def events(self):
        return json.loads(self.raw("blocks.json"))["events"]

    def start(self):
        """The Crust bank with the imported state, before the first block."""
        before = self.snapshot("before")
        run = state.Run(before, self.manifest["scope"])
        for key, wanted in self.manifest["programs_sha256"].items():
            if hashlib.sha256(run.bank.files[key]).hexdigest() != wanted:
                raise Changed(f"program {key}")
        return run


def line(run, outcome):
    return json.dumps({"event": run.done, "outcome": outcome, "state": run.digest()}, sort_keys=True)


def execute(run, events, until=None):
    """Runs the events that are left. Yields one line for each: what Crust says, and the digest of the state after it."""
    for event in events[run.done:until]:
        outcome = run.apply(event)
        yield line(run, outcome)


# -- comparing with the reference

def account(row):
    return ABSENT if row is None else Account(row["lamports"], bytes.fromhex(row["data"]), row["owner"], row["executable"])


def compare(evidence):
    """Crust's own answers next to those of Agave, and the named accounts after each transaction, also after one that failed."""
    run, events = evidence.start(), evidence.events()
    answers = json.loads(evidence.raw("agave.json"))["answers"]
    results, fields, wrong, lacks, kinds, errors, lines = Counter(), Counter(), [], [], Counter(), Counter(), []
    rows = iter(answers)
    for event in events:
        ours = run.apply(event)
        lines.append(line(run, ours))
        if ours is None:
            continue
        theirs = next(rows)
        if ours["status"] in ("unsupported", "blocked"):
            results[ours["status"]] += 1
            lacks.append({"title": theirs["title"], **ours})
            continue
        bad = [k for k in ("status", "error", "fee", "units") if ours[k] != theirs["answer"][k]]
        for k in ("status", "error", "fee", "units"):
            fields[k] += 1
        for key, lamports in (theirs["lamports"] or {}).items():         # what the block itself says
            fields["lamports in the block"] += 1
            if run.bank.get(key).lamports != lamports:
                bad.append(f"lamports of {key} in the block")
        for key, row in theirs["after"].items():
            if key in run.stale:
                continue
            a, b = run.bank.get(key), account(row)
            for k in ("lamports", "owner", "data", "executable"):
                fields[k] += 1
                if getattr(a, k) != getattr(b, k):
                    bad.append(f"{k} of {key}")
        results["different" if bad else "same"] += 1
        kinds[ours["status"]] += 1
        if theirs["answer"]["error"]:
            errors[kind(theirs["answer"]["error"])] += 1
        if bad:
            wrong.append({"title": theirs["title"], "different": bad, "crust": ours, "agave": theirs["answer"]})
    if next(rows, None) is not None:
        raise AssertionError("an answer without a transaction")
    summary = {"transactions": len(answers), **{k: results[k] for k in ("same", "different", "unsupported", "blocked")}, "same_or_different_by_status": dict(sorted(kinds.items())),
               "errors_compared": dict(sorted(errors.items())),
               "compared_values": dict(fields), "differences": wrong, "not_run_by_crust": lacks}
    return run, lines, summary


def kind(error):
    """The error without the places of instructions and accounts."""
    inner = re.fullmatch(r"InstructionError\(\d+, (.*)\)", error)
    return inner[1] if inner else error.split("(")[0]


def whole(evidence, run):
    """What became of every account of the chain, not only of those in the scope, and the recent blockhashes."""
    before, after = evidence.snapshot("before"), evidence.snapshot("after")
    if after.slot != run.slot:
        raise AssertionError("the second snapshot is for another slot")
    counts, wrong, outside = Counter(), [], {}
    for key in sorted(before.accounts.keys() | after.accounts.keys() | run.scope):
        old, new = before.accounts.get(key), after.accounts.get(key)
        if key in run.stale:
            counts["in scope, not known to Crust after an unsupported transaction"] += 1
        elif key in run.scope:
            same = run.bank.get(key) == (ABSENT if new is None else state.represent(new))
            counts["in scope, same" if same else "in scope, different"] += 1
            if not same:
                wrong.append(key)
        elif old == new:
            counts["outside the scope, did not change"] += 1
        else:
            counts["outside the scope, changed by the runtime"] += 1
            outside[key] = f"owner {(new or old).owner}"
    ours, theirs = run.hashes, [h for _, h, _ in after.hashes][-len(run.hashes):]
    return {"slots": [before.slot, after.slot], "accounts_before": len(before.accounts), "accounts_after": len(after.accounts), "accounts": dict(sorted(counts.items())),
            "different": wrong, "changed_outside_the_scope": outside, "recent_blockhashes_same": ours == theirs, "recent_blockhashes": len(ours)}, before, after


def chain_hashes(evidence, *snapshots):
    """The bank hash and accounts hash that the running node wrote to its log for these slots, against the ones that this reader works out."""
    logged = json.loads(evidence.raw("agave.json"))["bank_hashes"]
    return [{"slot": s.slot, "bank_hash": s.bank_hash, "accounts_hash": s.accounts_hash, "same_in_the_log_of_the_node": logged[str(s.slot)] == [s.bank_hash, s.accounts_hash]} for s in snapshots]


# -- stopping and continuing

def child(folder, checkpoint, log, until, die=None):
    """What one process does: take the newest checkpoint or the snapshot, run to ``until``, and leave a new checkpoint."""
    evidence = Evidence(folder)
    fresh = evidence.start()
    run = state.Run.load(durable_checkpoint.load(checkpoint), fresh.source) if checkpoint.exists() else fresh
    from_event = run.done
    lines = list(execute(run, evidence.events(), until))
    if die is not None:
        kill = lambda *_: os.kill(os.getpid(), signal.SIGKILL)
        if die == 0:
            kill()
        real = os.replace
        os.replace = kill if die == 1 else lambda *names: (real(*names), kill())
    durable_checkpoint.publish(checkpoint, run.save())
    log.write_text("".join(text + "\n" for text in lines))
    print(json.dumps({"pid": os.getpid(), "from": from_event, "to": run.done, "state": run.digest()}))


def process(folder, checkpoint, log, until, die=None):
    command = [sys.executable, "-B", "-m", "research.cv_state_01.pilot", "--evidence", str(folder), "--child", str(checkpoint), str(log), str(until)]
    done = subprocess.run(command + ([] if die is None else [str(die)]), cwd=ROOT, env={**os.environ, "PYTHONPATH": ".:sdk/python"}, capture_output=True, text=True, timeout=120)
    if done.returncode != (0 if die is None else -signal.SIGKILL):
        raise RuntimeError(f"exit status {done.returncode}: {done.stderr[-2000:]}")
    return json.loads(done.stdout) if die is None else None


def restarts(evidence, lines):
    """One run cut into pieces, each in a new process, then one that is killed while it writes. Both must give the very same lines."""
    total, out = len(lines), {}
    with tempfile.TemporaryDirectory(prefix="crust-state-") as tmp:
        tmp = Path(tmp)
        stops, parts, pids, digests = [total * n // STOPS for n in range(1, STOPS + 1)], [], set(), []
        for stop in stops:
            told = process(evidence.folder, tmp / "a.json", tmp / "a.log", stop)
            parts += (tmp / "a.log").read_text().splitlines()
            pids.add(told["pid"])
            digests.append(told["state"] == json.loads(lines[stop - 1])["state"])
        out["whole_checkpoints"] = {"processes": len(pids), "stops": stops, "same_digest_at_each_stop": all(digests), "same_lines_as_without_a_stop": parts == lines}
        killed, done = [], 0
        for n in range(KILLS):
            stop, die = total * (n + 1) // (KILLS + 1), n % 3
            process(evidence.folder, tmp / "b.json", tmp / "b.log", stop, die)
            found = json.loads((tmp / "b.json").read_text())["done"] if (tmp / "b.json").exists() else 0
            if found != (stop if die == 2 else done):
                raise AssertionError("a killed process left an unexpected checkpoint")
            killed.append({"killed": KILLED[die], "at_event": stop, "continued_from": found})
            done = found
        told = process(evidence.folder, tmp / "b.json", tmp / "b.log", total)
        rest = (tmp / "b.log").read_text().splitlines()
        out["killed_processes"] = {"kills": killed, "last_process_from": told["from"], "same_lines_as_without_a_stop": rest == lines[told["from"]:]}
    return out


def receipt(folder=EVIDENCE, output=None):
    evidence = Evidence(folder)
    run, lines, answers = compare(evidence)
    alone = list(execute(evidence.start(), evidence.events()))          # the same without Agave's answers in the process of comparing
    everything, before, after = whole(evidence, run)
    manifest, text = evidence.manifest, "".join(row + "\n" for row in lines)
    if output:
        output.write_text(text)
    return {
        "schema": "crust/cv-state-01/receipt/v1", "crust_base_commit": BASE, "packages": {name: metadata.version(name) for name in PACKAGES}, "reference": f"{manifest['reference']['release']} ({manifest['reference']['commit']})",
        "input": {"manifest_sha256": hashlib.sha256((evidence.folder / "manifest.json").read_bytes()).hexdigest(), "blocks": manifest["chain"]["last_slot"] - manifest["chain"]["first_slot"] + 1,
                  "events": len(lines)},
        "snapshot": {"checks": before.checks, "hashes": chain_hashes(evidence, before, after), "context": before.context},
        "imported": {"accounts": len(manifest["scope"]["accounts"]), "addresses_shown_to_be_empty": len(manifest["scope"]["absent"]), "programs": len(manifest["scope"]["programs"]),
                     "of_accounts_in_the_snapshot": len(before.accounts), "fee_for_each_signature": run.bank.config.lamports_per_signature, "rent_for_each_byte": run.bank.config.rent_per_byte},
        "execution": answers, "output_sha256": hashlib.sha256(text.encode()).hexdigest(), "same_output_without_the_comparison": alone == lines,
        "last_state_sha256": run.digest(), "after_the_last_block": everything, "restart": restarts(evidence, lines),
        "source_sha256": {name: hashlib.sha256((ROOT / name).read_bytes()).hexdigest() for name in SOURCES},
        "claims": {"reference_used_as_crust_result": False, "snapshot_authenticated_by_votes": False, "independent_bank_hash_of_the_last_block": False, "public_network": False, "voting": False}}


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--evidence", type=Path, default=EVIDENCE)
    parser.add_argument("--output", type=Path, help="also write what Crust says about each event to this file")
    parser.add_argument("--child", nargs="+", help=argparse.SUPPRESS)
    args = parser.parse_args()
    if args.child:
        checkpoint, log, until, *die = args.child
        return child(args.evidence, Path(checkpoint), Path(log), int(until), int(die[0]) if die else None)
    print(json.dumps(receipt(args.evidence, args.output), indent=1))


if __name__ == "__main__":
    main()
