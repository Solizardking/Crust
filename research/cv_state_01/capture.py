"""Runs the corpus on a real, private Agave 4.5.2 on 127.0.0.1, and writes down its state before, its blocks, its answers and its state after.

    PYTHONPATH=.:sdk/python python -B -m research.cv_state_01.capture --release FOLDER --output NEW_FOLDER

FOLDER is ``solana-release`` from the official archive. The keys are public fixtures from ``corpus.py``. No other network is used: every
request goes to 127.0.0.1, and the chain is deleted at the end. This file runs no Crust bank.
"""
import argparse
import base64
from collections import Counter
import hashlib
import itertools
import json
import os
from pathlib import Path
import platform
import re
import shutil
import socket
import subprocess
import sys
import tempfile
import time
import urllib.request

from solders.hash import Hash
from solders.instruction import AccountMeta, Instruction
from solders.message import Message, MessageV0
from solders.pubkey import Pubkey
from solders.transaction import Transaction, VersionedTransaction

from research.cv14.m2.agave import error
from research.cv17 import message
from research.cv_state_01 import corpus

VERSION, COMMIT, PORT = "4.5.2", "cc3309b573fc46ea7e5beece3bcfb2b455cf3599", 18999
BINARIES = {"solana-test-validator": "8ef7eb196a533a950a3f8b12accf107418392e7e19f90c47d3a3ab0190633cad",
            "agave-ledger-tool": "a5475e6e5ead2431930ce8b2fdcea5e80f6ea9c98fbc79c60006801ce7ab6a5d"}
METHODS = {"getHealth", "getVersion", "getSlot", "getLatestBlockhash", "getGenesisHash", "getMultipleAccounts", "getSignatureStatuses", "getBlock",
           "simulateTransaction", "sendTransaction", "getMinimumBalanceForRentExemption"}
NOW = {"commitment": "processed"}


def rpc(method, *params):
    if method not in METHODS:
        raise ValueError("unexpected RPC method")
    request = urllib.request.Request(f"http://127.0.0.1:{PORT}", json.dumps({"jsonrpc": "2.0", "id": 1, "method": method, "params": params}).encode(),
                                     {"Content-Type": "application/json"})
    with urllib.request.build_opener(urllib.request.ProxyHandler({})).open(request, timeout=10) as reply:
        answer = json.load(reply)
    if "error" in answer:
        raise RuntimeError(f"{method}: {answer['error']}")
    return answer["result"]


def until(what, seconds, test, pause=.05):
    end = time.monotonic() + seconds
    while time.monotonic() < end:
        found = test()
        if found:
            return found
        time.sleep(pause)
    raise RuntimeError(f"waited too long for {what}")


def digest(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def sign(step, blockhash):
    raw = [Instruction(Pubkey.from_string(i.program_id), i.data, [AccountMeta(Pubkey.from_string(a.address), a.signer, a.writable) for a in i.accounts])
           for i in step.instructions]
    payer, keys = corpus.key(step.payer), {}
    for k in (payer, *map(corpus.key, step.signers)):
        keys[k.pubkey()] = k
    if step.form == "v0":
        return bytes(VersionedTransaction(MessageV0.try_compile(payer.pubkey(), raw, [], blockhash), list(keys.values())))
    text = Message.new_with_blockhash(raw, payer.pubkey(), blockhash)
    order = [keys[k] for k in text.account_keys[:text.header.num_required_signatures]]
    return bytes(Transaction(order, text, blockhash))


def account(value):
    return None if value is None or not value["lamports"] else {"lamports": value["lamports"], "data": base64.b64decode(value["data"][0]).hex(), "owner": value["owner"],
                                                              "executable": value["executable"]}


def play(steps, scope):
    """Offers the steps to Agave in their order, the ones of a burst together. What it does not accept is kept as an answer too."""
    out, last, form = [], None, {"encoding": "base64", **NOW}
    groups = [list(g) for _, g in itertools.groupby(enumerate(steps), lambda item: item[1].burst or -item[0])]
    for number, group in enumerate(groups):
        got, rows = rpc("getLatestBlockhash", NOW)["value"]["blockhash"], []
        for _, step in group:
            raw = last if step.blockhash == "again" else sign(step, Hash.from_string(got) if step.blockhash == "new" else Hash.hash(b"no block has this"))
            last = raw
            row = {"title": step.title, "group": number, "transaction": base64.b64encode(raw).decode(), "keys": [k for k in message.parse(raw).keys if k in scope]}
            tried = rpc("simulateTransaction", row["transaction"], {**form, "sigVerify": True})
            value = tried["value"]
            if value["err"] is not None and value["fee"] is None:
                # It never gets into a block. The simulation is the only answer that Agave gives.
                if step.burst:
                    raise RuntimeError("a refused step in a burst")
                row |= {"slot": tried["context"]["slot"], "answer": {"status": "rejected", "error": error(value["err"]), "fee": 0, "units": value["unitsConsumed"]}}
            else:
                row["name"] = rpc("sendTransaction", row["transaction"], {**form, "skipPreflight": True, "maxRetries": 0})
            rows.append(row)
        sent = [row for row in rows if "name" in row]
        if sent:
            until(f"group {number}", 20, lambda: all(rpc("getSignatureStatuses", [row["name"] for row in sent])["value"]))
        keys = sorted({k for row in rows for k in row["keys"]})
        after = dict(zip(keys, map(account, rpc("getMultipleAccounts", keys, form)["value"]), strict=True)) if keys else {}
        out += [{**row, "after": after} for row in rows]
        if not number % 20:
            print(f"{number}/{len(groups)}", file=sys.stderr, flush=True)
    return out


def join(rows, blocks):
    """The input for Crust in the order of the chain, and apart from it Agave's answers. Checks that the blocks hold these transactions and no others.

    A refused transaction was tried on the newest finished block, so it comes after the end of that block.
    """
    events, answers, votes = [], [], 0
    sent = {row["transaction"]: row for row in rows if "name" in row}
    refused = [row for row in rows if "name" not in row]
    if len(sent) + len(refused) != len(rows):
        raise RuntimeError("the same transaction twice")

    def add(row, slot, answer, lamports=None):
        events.append({"transaction": row["transaction"]})
        answers.append({"title": row["title"], "slot": slot, "in_block": lamports is not None, "answer": answer, "lamports": lamports, "group": row["group"], "after": row["after"]})
    for slot, block in blocks:
        for item in block["transactions"]:
            text, meta = item["transaction"][0], item["meta"]
            read = message.parse(base64.b64decode(text, validate=True))
            if message.VOTE in read.programs():
                votes += 1
                continue
            row = sent.pop(text, None)
            if row is None:
                raise RuntimeError("a transaction in a block that is not from this corpus")
            have = dict(zip(read.keys, meta["postBalances"], strict=True))
            add(row, slot, {"status": "failed" if meta["err"] else "processed", "error": error(meta["err"]), "fee": meta["fee"], "units": meta["computeUnitsConsumed"]}, {k: have[k] for k in row["keys"]})
        events.append({"slot": slot, "blockhash": block["blockhash"]})
        while refused and refused[0]["slot"] == slot:
            row = refused.pop(0)
            add(row, slot, row["answer"])
    if sent or refused:
        raise RuntimeError("a step that is in no block")
    groups = [a.pop("group") for a in answers]
    if groups != sorted(groups):
        raise RuntimeError("a step before an earlier one")
    for n, a in enumerate(answers):                 # the accounts were read once, after the whole group
        if groups[n + 1:n + 2] == [groups[n]]:
            a["after"] = {}
    return events, answers, votes


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--release", required=True, type=Path)
    parser.add_argument("--output", required=True, type=Path)
    args = parser.parse_args()
    tools = {name: (args.release / "bin" / name).resolve(strict=True) for name in BINARIES}
    for name, wanted in BINARIES.items():
        if digest(tools[name]) != wanted:
            raise SystemExit(f"{name} is not the pinned official x86_64 Linux file")
    if COMMIT not in (args.release / "version.yml").read_text():
        raise SystemExit("another release")
    with socket.socket() as probe:
        probe.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
        probe.bind(("127.0.0.1", PORT))
    out = args.output.resolve()
    out.mkdir(parents=True)
    accounts, files, absent, steps = corpus.build()
    scope = {"accounts": sorted(accounts), "absent": sorted(absent), "programs": sorted(files)}
    with tempfile.TemporaryDirectory(prefix="crust-state-") as tmp:
        tmp = Path(tmp)
        (tmp / "genesis").mkdir()
        for k, a in accounts.items():
            (tmp / "genesis" / f"{k}.json").write_text(json.dumps({"pubkey": k, "account": {"lamports": a.lamports, "data": [base64.b64encode(a.data).decode(), "base64"],
                                                                    "owner": a.owner, "executable": a.executable, "rentEpoch": 0, "space": len(a.data)}}))
        command = [str(tools["solana-test-validator"]), "--ledger", "ledger", "--bind-address", "127.0.0.1", "--rpc-port", str(PORT), "--faucet-port", "19901",
                   "--dynamic-port-range", "20200-20300", "--mint", corpus.program("mint"), "--account-dir", "genesis", "--log"]
        for k, elf in files.items():
            (tmp / f"{k}.so").write_bytes(elf)
            command += ["--bpf-program", k, f"{k}.so"]
        quiet = {**os.environ, "RUST_LOG": "warn,solana_runtime::bank=info,solana_metrics=off"}
        with (out / "validator.log").open("wb") as log:
            child = subprocess.Popen(command, cwd=tmp, stdout=log, stderr=subprocess.STDOUT, env=quiet)
            try:
                def ready():
                    if child.poll() is not None:
                        raise RuntimeError("the validator stopped; see validator.log")
                    try:
                        return rpc("getHealth") == "ok"
                    except (OSError, RuntimeError):
                        return False
                until("the validator", 60, ready, .5)
                runs = rpc("getVersion")
                if runs["solana-core"] != VERSION:
                    raise RuntimeError("the running validator has another version")
                genesis = rpc("getGenesisHash")
                first = until("the first blocks", 30, lambda: (lambda s: s if s >= 4 else 0)(rpc("getSlot", NOW)))
                until("the block after the start", 10, lambda: rpc("getSlot", NOW) >= first + 2)
                rows = play(steps, set(scope["accounts"]) | set(scope["absent"]))
                last = rpc("getSlot", NOW)
                until("the last block to be confirmed", 60, lambda: rpc("getSlot", {"commitment": "confirmed"}) > last)
                blocks = [(slot, rpc("getBlock", slot, {"encoding": "base64", "transactionDetails": "full", "rewards": False, "commitment": "confirmed",
                                                         "maxSupportedTransactionVersion": 0})) for slot in range(first + 1, last + 1)]
            finally:
                child.terminate()
                try:
                    child.wait(timeout=20)
                except subprocess.TimeoutExpired:
                    child.kill()
                    child.wait()
        events, answers, votes = join(rows, blocks)
        snapshots, notes = {}, []
        for what, slot in (("before", first), ("after", last)):
            # Without the snapshots that the node made later: the tool would start from one of them. Its --no-snapshot refuses its own defaults.
            shutil.copytree(tmp / "ledger", tmp / what, symlinks=True, ignore=shutil.ignore_patterns("*.rpc", "*.sock", "snapshot*"))
            (out / what).mkdir()
            done = subprocess.run([str(tools["agave-ledger-tool"]), "--ledger", what, "--ignore-ulimit-nofile-error", "create-snapshot", str(slot), str(out / what)],
                                  cwd=tmp, capture_output=True, text=True, timeout=120, env=quiet)
            notes.append(f"$ agave-ledger-tool --ledger LEDGER create-snapshot {slot} {what}\n{done.stdout}{done.stderr}exit status {done.returncode}\n")
            (out / "ledger-tool.log").write_text("\n".join(notes).replace(str(out), "OUTPUT").replace(str(tmp), "FOLDER"))
            if done.returncode:
                raise RuntimeError("no snapshot; see ledger-tool.log")
            (file,) = (out / what).iterdir()
            snapshots[what] = f"{what}/{file.name}"
        log = (out / "validator.log").read_text(errors="replace").replace(str(tmp), "FOLDER")
        (out / "validator.log").write_text(log)
    frozen = {int(s): [h, a] for s, h, a in re.findall(r"bank frozen: (\d+) hash: (\w+) .*?accounts_lt_hash checksum: (\w+)", log)}
    say = lambda name, value: (out / name).write_text(json.dumps(value, indent=1) + "\n")
    say("blocks.json", {"schema": "crust/cv-state-01/blocks/v1", "first_slot": first + 1, "last_slot": last, "events": events})
    say("agave.json", {"schema": "crust/cv-state-01/agave/v1", "answers": answers, "bank_hashes": {str(n): frozen[n] for n in range(first, last + 1)}})
    say("manifest.json", {
        "schema": "crust/cv-state-01/manifest/v1", "scope": scope, "snapshots": snapshots,
        "reference": {"release": f"Agave {VERSION}", "commit": COMMIT, "reported": runs, "binaries_sha256": BINARIES,
                      "archive": "solana-release-x86_64-unknown-linux-gnu.tar.bz2", "archive_sha256": "57705a1dc97306cdf5c43026c0b4baaa99c3b4601fc07c40dd42abc0f38a3933"},
        "chain": {"genesis_hash": genesis, "network": "one private node on 127.0.0.1, deleted after the capture", "first_slot": first + 1, "last_slot": last,
                  "vote_transactions_in_blocks": votes, "steps": len(steps), "in_blocks": sum(a["in_block"] for a in answers),
                  "blocks_with_more_than_one": sum(n > 1 for n in Counter(a["slot"] for a in answers if a["in_block"]).values())},
        "programs_sha256": {k: hashlib.sha256(elf).hexdigest() for k, elf in sorted(files.items())},
        "captured_with": {"python": platform.python_version(), "system": f"{platform.system()} {platform.machine()}"},
        "files_sha256": {str(p.relative_to(out)): digest(p) for p in sorted(out.rglob("*")) if p.is_file()}})
    print(json.dumps({"steps": len(steps), "slots": [first, last], "votes": votes}))


if __name__ == "__main__":
    main()
