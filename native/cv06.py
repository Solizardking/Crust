"""Offline Crust ELF differential replay. No RPC client, signing or network."""
import hashlib
import json
from pathlib import Path
import random
import subprocess
import sys
import tempfile

import solders
from solders.account import Account
from solders.instruction import AccountMeta as Meta, Instruction
from solders.litesvm import LiteSVM
from solders.message import Message
from solders.pubkey import Pubkey
from solders.transaction import Transaction
from solders.transaction_metadata import FailedTransactionMetadata
from solders.transaction_status import TransactionErrorInstructionError, InstructionErrorCustom

from compiler.sbpf_canary import compile_sbpf
from crust_token import Cell, CLASSICAL
from native.agave_suite import ROOT, build, pack
from native import draft_amm_reference as amm


def require(condition, message):
    if not condition:
        raise ValueError(message)


def digest(data):
    return hashlib.sha256(data).hexdigest()


def key(label):
    return Pubkey.from_bytes(hashlib.sha256(label.encode()).digest())


PAYER = key("cv06-payer")
COUNT = key("cv06-persistent-counter")


def machine():
    require(solders.__version__ == "0.29.0", "use pinned Solders")
    vm = LiteSVM().with_sigverify(False).with_transaction_history(0)
    vm.set_account(PAYER, Account(10**12, b"", Pubkey.default()))
    return vm


def execute(vm, ix, code, expected):
    # This API applies the transaction only to the in-memory LiteSVM bank.
    message = Message.new_with_blockhash([ix], PAYER, vm.latest_blockhash())
    result = vm.send_transaction(Transaction.new_unsigned(message))
    failed = isinstance(result, FailedTransactionMetadata)
    require(failed == (code is not None), (ix.program_id, code, str(result)[:600]))
    if failed:
        require(result.err() == TransactionErrorInstructionError(0, InstructionErrorCustom(code)),
                (code, result.err()))
    for address, account in expected.items():
        require(vm.get_account(address) == account, f"account mismatch {address}")
    return result.meta() if failed else result


def cell(address, amount, nonce=0):
    return Cell(b"m"*32, bytes(address), amount, nonce, 1, CLASSICAL).encode()


def prepare():
    vm = machine()
    programs, accounts, cases = build()
    programs["debit"] = (key("cv06-debit"), compile_sbpf(
        (ROOT/"native/examples/checked_debit.crust").read_text()))
    for pid, elf in programs.values():
        vm.add_program(pid, elf)
    for address, (owner, data) in accounts.items():
        vm.set_account(address, Account(10000000, data, owner))
    return vm, programs, cases


def controls():
    vm, programs, cases = prepare()
    labels = []
    for name, label, ix, err, _ in cases:
        if err is None:
            continue
        before = {m.pubkey: vm.get_account(m.pubkey) for m in ix.accounts}
        execute(vm, ix, err["InstructionError"][1]["Custom"], before)
        labels.append(name + "/" + label)
    require(len(labels) == 9, "missing rejection")
    vault = next(ix for n, l, ix, _, _ in cases if n == "vault" and l == "transfer")
    before = {m.pubkey: vm.get_account(m.pubkey) for m in vault.accounts}
    meta = execute(vm, Instruction(vault.program_id, pack(30, 0, 1, 1), vault.accounts), 1, before)
    token = programs["token"][0]
    require(f"Program {token} success" in meta.logs(), "missing successful nested transfer")
    return labels + ["vault/post-CPI failure"]


def worker(start, stop, previous=None):
    vm, programs, cases = prepare()
    ids = {n: p for n, (p, _) in programs.items()}
    templates = {n: ix for n, label, ix, _, _ in cases if label == "transfer"}
    totals = {n: [0, 0] for n in ids}
    chain = bytes(32)
    counter = Account(10000000, pack(0), ids["counter"])
    if previous:
        require(previous["rounds"] == start, "checkpoint position")
        counter = Account.from_bytes(bytes.fromhex(previous["counter"]))
        chain = bytes.fromhex(previous["digest"])
        totals = previous["accepted_rejected"]
    require(counter == Account(10000000, pack((start+1)//2), ids["counter"]), "counter checkpoint")
    vm.set_account(COUNT, counter)

    def check(name, ix, code, changes):
        nonlocal chain
        expected = {}
        for address, data in changes.items():
            before = vm.get_account(address)
            expected[address] = before if code is not None else Account(
                before.lamports, data, before.owner, before.executable, before.rent_epoch)
        meta = execute(vm, ix, code, expected)
        totals[name][int(code is not None)] += 1
        chain = hashlib.sha256(chain + bytes(ix) + pack(code or 0, meta.compute_units_consumed())
                               + b"".join(bytes(a) for a in expected.values())).digest()
        return meta

    for i in range(start, stop):
        rng = random.Random(0xC0060000 + i)
        bad = i % 2
        balance = rng.randrange(1, 2**64-1)
        amount = rng.randrange(1, balance+1)
        debit = pack(balance, amount, (balance-amount) ^ bad)
        check("debit", Instruction(ids["debit"], debit, []), 1 if bad else None, {})
        ix = Instruction(ids["counter"], b"", [Meta(COUNT, not bad, True)])
        check("counter", ix, 1 if bad else None, {COUNT: pack(i//2+1)})

        pool = key("pool")
        state = (amm.POOL_HEADER, rng.randrange(10**6, 10**7), rng.randrange(10**6, 10**7))
        vm.set_account(pool, Account(10000000, pack(*state), ids["amm"]))
        tag = amm.SWAP_X_FOR_Y if i % 4 < 2 else amm.SWAP_Y_FOR_X
        qty = rng.randrange(100, 100000)
        args = (tag, qty, amm.quote_only(state, tag, qty)+bad)
        try:
            target, code = pack(*amm.process(state, args)), None
        except amm.Reject as e:
            target, code = None, e.code
        check("amm", Instruction(ids["amm"], pack(*args), [Meta(pool, False, True)]),
              code, {pool: target})

        for name in ("token", "vault"):
            vault = name == "vault"
            metas = templates[name].accounts
            src, dst = [m.pubkey for m in (metas[2:4] if vault else metas)]
            value = rng.randrange(10, 10**12)
            destination = rng.randrange(10**9)
            rollback = vault and i % 4 == 3
            qty = value+1 if bad and not rollback else rng.randrange(1, value+1)
            vm.set_account(src, Account(10000000, cell(src, value), ids["token"]))
            vm.set_account(dst, Account(10000000, cell(dst, destination), ids["token"]))
            out = {src: None if bad else cell(src, value-qty, 1), dst: cell(dst, destination+qty)}
            data = pack(qty, 0, 1)
            if vault:
                count = metas[1].pubkey
                vm.set_account(count, Account(10000000, pack(0), ids[name]))
                out[count] = pack(1)
                data += pack(int(rollback))
            meta = check(name, Instruction(ids[name], data, metas), 1 if bad else None, out)
            if rollback:
                require(f"Program {ids['token']} success" in meta.logs(), "CPI control")
    return dict(rounds=stop, counter=bytes(vm.get_account(COUNT)).hex(), digest=chain.hex(),
                accepted_rejected=totals, elf_sha256={n: digest(b) for n, (_, b) in programs.items()})


def replay():
    def phase(*args):
        return json.loads(subprocess.check_output(
            [sys.executable, "-m", "native.cv06", *map(str, args)], cwd=ROOT))
    controls_passed = controls()
    full = phase(0, 2000)
    with tempfile.TemporaryDirectory() as tmp:
        checkpoint = Path(tmp)/"checkpoint.json"
        checkpoint.write_text(json.dumps(phase(0, 1000)))
        resumed = phase(1000, 2000, checkpoint)
    require(full == resumed, "resumed run diverged")
    require(all(t == [1000, 1000] for t in full["accepted_rejected"].values()), "case counts")
    return dict(schema="crust/cv06-offline/v1", runtime="solders "+solders.__version__,
                scheduled_cases=10000, restored_counter_matches=True,
                rejection_controls=controls_passed, result=full)


if __name__ == "__main__":
    args = sys.argv[1:]
    if args:
        previous = json.loads(Path(args[2]).read_text()) if len(args) == 3 else None
        print(json.dumps(worker(int(args[0]), int(args[1]), previous)))
    else:
        print(json.dumps(replay(), indent=2, sort_keys=True))
