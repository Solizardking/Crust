"""Compare the local bank with a real, freshly started, loopback-only Agave 4.5.2.

    PYTHONPATH=.:sdk/python python -B -m research.cv14.m2.agave --validator PATH --output NEW_FOLDER

Every transaction gets its own accounts in a new genesis. The transactions are unsigned and only
simulated, so nothing is signed or sent. No other network is used. NEW_FOLDER must not exist yet.
"""
import argparse
import base64
from collections import Counter
import hashlib
import json
from pathlib import Path
import re
import socket
import subprocess
import tempfile
import time
import urllib.request

from solders.hash import Hash
from solders.instruction import AccountMeta, Instruction as RawInstruction
from solders.message import Message
from solders.transaction import Transaction as RawTransaction

from crust_sdk.app import AccountMeta as Meta, Instruction, address, address_bytes
from research.cv14.m1.bank import ABSENT, Account, Config, Outcome, Transaction, describe
from research.cv14.m1.reference import key
from research.cv14.m1.replay import scenarios, sequence, touched
from .bank import Bank
from .cases import rent_scenarios

VERSION, PORT = "4.5.2", 18999
HERE = Path(__file__).resolve().parent
CONFIG = Config(5000, 6960)     # compared with what Agave reports below


def rpc(method, *params):
    if method not in {"getHealth", "getVersion", "getAccountInfo", "getLatestBlockhash",
                      "getMinimumBalanceForRentExemption", "simulateTransaction"}:
        raise ValueError("unexpected RPC method")
    request = urllib.request.Request(f"http://127.0.0.1:{PORT}", json.dumps(
        {"jsonrpc": "2.0", "id": 1, "method": method, "params": params}).encode(), {"Content-Type": "application/json"})
    with urllib.request.build_opener(urllib.request.ProxyHandler({})).open(request, timeout=8) as reply:
        answer = json.load(reply)
    if "error" in answer:
        raise RuntimeError(f"{method}: {answer['error']}")
    return answer["result"]


def apart(title, accounts, tx):
    """The same transaction with addresses of its own, so that all of them fit in one genesis."""
    own = {k: address(hashlib.sha256(b"crust cv14 m2 " + title.encode() + address_bytes(k)).digest())
           for k in set(accounts) | touched(tx)}
    moved = Transaction(own[tx.payer], tuple(Instruction(i.program_id, tuple(
        Meta(own[a.address], a.signer, a.writable) for a in i.accounts), i.data) for i in tx.instructions))
    return title, {own[k]: a for k, a in accounts.items() if a.lamports}, moved


def cases():
    """The named M1 cases, the M2 rent cases, then every step of the M1 sequence with the accounts it started from."""
    for title, accounts, tx in (*scenarios(), *rent_scenarios()):
        yield apart(title, accounts, tx)
    accounts, steps = sequence()
    bank = Bank(accounts, CONFIG)
    for n, tx in enumerate(steps, 1):
        yield apart(f"step {n}", {k: bank.get(k) for k in touched(tx)}, tx)
        bank.execute(tx)


def wire(tx, blockhash):
    message = Message.new_with_blockhash([RawInstruction(key(i.program_id), i.data, [
        AccountMeta(key(a.address), a.signer, a.writable) for a in i.accounts]) for i in tx.instructions],
        key(tx.payer), Hash.from_string(blockhash))
    return [str(k) for k in message.account_keys], base64.b64encode(bytes(RawTransaction.new_unsigned(message))).decode()


def error(err):
    """Agave's JSON error in the words of the interface."""
    if err is None or isinstance(err, str):
        return err
    (kind, value), = err.items()
    if kind == "InstructionError":
        index, what = value
        return f"InstructionError({index}, {what if isinstance(what, str) else 'Custom(%d)' % what['Custom']})"
    if kind == "InsufficientFundsForRent":
        return f"InsufficientFundsForRent({value['account_index']})"
    return json.dumps(err)


def account(raw):
    if raw is None:
        return ABSENT
    return Account(raw["lamports"], base64.b64decode(raw["data"][0], validate=True), raw["owner"], raw["executable"])


def read(keys):
    return {k: account(rpc("getAccountInfo", k, {"encoding": "base64", "commitment": "processed"})["value"]) for k in keys}


def simulate(tx):
    """The outcome, the balances of every account, and the complete accounts if the transaction succeeded."""
    blockhash = rpc("getLatestBlockhash", {"commitment": "processed"})["value"]["blockhash"]
    keys, encoded = wire(tx, blockhash)
    programs = {i.program_id for i in tx.instructions}
    at = [n for n, k in enumerate(keys) if k not in programs]
    keys = [keys[n] for n in at]
    got = rpc("simulateTransaction", encoded, {"encoding": "base64", "sigVerify": False, "commitment": "processed",
              "accounts": {"addresses": keys, "encoding": "base64"}})["value"]
    err, fee = error(got["err"]), got["fee"]
    status = "processed" if err is None else "rejected" if fee is None else "failed"
    complete = None if err else dict(zip(keys, map(account, got["accounts"]), strict=True))
    return Outcome(status, err, fee or 0, got["unitsConsumed"]), {k: got["postBalances"][n] for k, n in zip(keys, at)}, complete


def check(todo, make_bank):
    if rpc("getMinimumBalanceForRentExemption", 0) != 128 * CONFIG.rent_per_byte:
        raise AssertionError("Agave has another rent setting")
    named, outcomes, complete, balances = {}, Counter(), 0, 0
    for title, accounts, tx in todo:
        bank, keys = make_bank(accounts), touched(tx)
        if (genesis := read(keys)) != {k: bank.get(k) for k in keys}:
            raise AssertionError(f"{title}: Agave did not start from these accounts: {genesis}")
        ours = bank.execute(tx)
        theirs, lamports, after = simulate(tx)
        if theirs != ours:
            raise AssertionError(f"{title}: bank {ours}, Agave {theirs}")
        if lamports != {k: bank.get(k).lamports for k in keys}:
            raise AssertionError(f"{title}: other balances, {lamports}")
        balances += len(keys)
        if after is not None:
            for k, a in after.items():
                # Agave still returns an account it emptied. After the transaction it does not exist.
                if (a if a.lamports else ABSENT) != bank.get(k):
                    raise AssertionError(f"{title}: {k}: bank {bank.get(k)}, Agave {a}")
            complete += len(after)
        outcomes[ours.status] += 1
        if not title.startswith("step "):
            named[title] = describe(theirs)
    return {
        "interface": bank.schema, "agave_version": VERSION, "config": vars(CONFIG),
        "transactions": len(todo), "outcomes": dict(sorted(outcomes.items())), "named_cases": named,
        "compared": {"always": ["status", "error", "fee", "units", "lamports of every account"], "accounts": balances,
                     "after success": ["lamports", "data", "owner", "executable"], "complete_accounts": complete},
        "not_returned_by_agave": "data and owner after a failed or rejected transaction",
        "scope": "Unsigned simulations on a new local chain, each from its own accounts. Not consecutive blocks.",
    }


def start(validator, folder, accounts, programs):
    genesis = folder / "genesis"
    genesis.mkdir()
    for k, a in accounts.items():
        (genesis / f"{k}.json").write_text(json.dumps({"pubkey": k, "account": {
            "lamports": a.lamports, "data": [base64.b64encode(a.data).decode(), "base64"], "owner": a.owner,
            "executable": a.executable, "rentEpoch": 0, "space": len(a.data)}}), encoding="utf-8")
    extra = []
    for k, elf in programs.items():
        (folder / f"{k}.so").write_bytes(elf)
        extra += ["--bpf-program", k, str(folder / f"{k}.so")]
    mint = address(hashlib.sha256(b"crust cv14 m2 mint").digest())      # nobody has a key for it
    return [validator, "--ledger", str(folder / "ledger"), "--bind-address", "127.0.0.1", "--rpc-port", str(PORT),
            "--faucet-port", "19901", "--dynamic-port-range", "20200-20300", "--mint", mint, "--account-dir", str(genesis), *extra]


def run(validator, output, todo, make_bank, programs={}):
    """``programs`` are on the chain from the start. The result says how ``todo`` compared."""
    validator = str(Path(validator).expanduser().resolve(strict=True))
    if not re.match(rf"solana-test-validator {re.escape(VERSION)}\s", subprocess.check_output([validator, "--version"], text=True)):
        raise RuntimeError(f"expected a local Agave {VERSION}")
    with socket.socket() as sock:
        sock.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)      # still refuses a port in use
        sock.bind(("127.0.0.1", PORT))
    output.mkdir(parents=True, exist_ok=False)
    todo = list(todo)
    everything = {k: a for _, accounts, _ in todo for k, a in accounts.items()}
    with tempfile.TemporaryDirectory(prefix="fixture-", dir=output) as tmp, (output / "validator.log").open("w") as log:
        child = subprocess.Popen(start(validator, Path(tmp), everything, programs), cwd=tmp, stdout=log, stderr=subprocess.STDOUT)
        try:
            for _ in range(60):
                if child.poll() is not None:
                    raise RuntimeError("the validator stopped; see validator.log")
                try:
                    if rpc("getHealth") == "ok":
                        break
                except (OSError, RuntimeError):
                    pass
                time.sleep(1)
            else:
                raise RuntimeError("the validator did not become healthy")
            if rpc("getVersion")["solana-core"] != VERSION:
                raise RuntimeError("the running validator has another version")
            # A program is usable from the block after the one it is in.
            while rpc("getLatestBlockhash", {"commitment": "processed"})["context"]["slot"] < 2:
                time.sleep(0.2)
            return check(todo, make_bank)
        finally:
            child.terminate()
            try:
                child.wait(timeout=8)
            except subprocess.TimeoutExpired:
                child.kill()
                child.wait()


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--validator", required=True)
    parser.add_argument("--output", required=True, type=Path)
    args = parser.parse_args()
    result = run(args.validator, args.output.resolve(), cases(), lambda accounts: Bank(accounts, CONFIG))
    result["schema"] = "crust/cv14-m2-agave-comparison/v1"
    result["validator_sha256"] = hashlib.sha256(Path(args.validator).expanduser().read_bytes()).hexdigest()
    result["source_sha256"] = {f: hashlib.sha256((HERE / f).read_bytes()).hexdigest()
                               for f in ("agave.py", "bank.py", "cases.py", "../m1/bank.py", "../m1/rules.crust")}
    print(json.dumps(result, indent=2, sort_keys=True))
