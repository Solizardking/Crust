"""Synthetic unsigned simulations. Each case starts from immutable genesis data."""
import base64
import hashlib
import json
from pathlib import Path
import struct

from solders.instruction import AccountMeta, Instruction
from solders.pubkey import Pubkey
from compiler.sbpf_counter import compile_counter
from compiler.sbpf_draft_amm import compile_draft_amm
from compiler.sbpf_token import compile_token
from compiler.sbpf_vault import compile_vault, PROGRAM, TOKEN, CONTROLLER
from crust_token import Cell, CLASSICAL
from native.draft_amm_reference import control_cases

ROOT = Path(__file__).resolve().parents[1]


def pack(*values):
    return struct.pack("<" + "Q"*len(values), *values)


def build():
    programs, accounts, cases = {}, {}, []

    def program(name, compiler, path, key):
        programs[name] = (key, compiler((ROOT/path).read_text()))
        return key

    counter = program("counter", compile_counter, "native/examples/counter.crust", Pubkey.new_unique())
    amm = program("amm", compile_draft_amm, "native/examples/draft_amm.crust",
                  Pubkey.from_string("FCuEXpfr8X3b4RukatCvYejbzgVGbKxFzwvV3rkRfAXy"))
    token = program("token", compile_token, "stdlib/token.crust", Pubkey.from_bytes(TOKEN))
    vault = program("vault", compile_vault, "native/examples/token_vault.crust", Pubkey.from_bytes(PROGRAM))

    def account(owner, data, key=None):
        key = key or Pubkey.new_unique()
        accounts[key] = (owner, data)
        return key

    def add(name, label, data, metas, code, outputs):
        err = None if code is None else {"InstructionError": [0, {"Custom": code}]}
        cases.append((name, label, Instruction(programs[name][0], data, metas), err, outputs))

    for value, signer, writable, label in [(41, True, True, "increment"),
            (2**64-1, True, True, "overflow"), (41, False, True, "missing signer"),
            (41, True, False, "readonly")]:
        key = account(counter, pack(value))
        add("counter", label, b"", [AccountMeta(key, signer, writable)],
            None if label == "increment" else 1, {key: pack(42)})

    for label, start, ix, (status, want), _ in control_cases():
        key = account(amm, pack(*start))
        add("amm", label, pack(*ix), [AccountMeta(key, False, True)],
            None if status == "ok" else want, {key: pack(*want) if status == "ok" else b""})

    def cell(key, amount, nonce=0):
        return Cell(b"m"*32, bytes(key), amount, nonce, 1, CLASSICAL).encode()

    for name in ("token", "vault"):
        src = (Pubkey.find_program_address([b"ctc1-vault"], vault)[0]
               if name == "vault" else Pubkey.new_unique())
        dst = Pubkey.new_unique()
        account(token, cell(src, 100), src)
        account(token, cell(dst, 50), dst)
        outputs = {src: cell(src, 70, 1), dst: cell(dst, 80)}
        metas = [AccountMeta(src, name == "token", True), AccountMeta(dst, False, True)]
        if name == "vault":
            ctrl = account(Pubkey.default(), b"", Pubkey.from_bytes(CONTROLLER))
            count = account(vault, pack(0))
            outputs[count] = pack(1)
            metas = [AccountMeta(ctrl, True, False), AccountMeta(count, False, True),
                     *metas, AccountMeta(token, False, False)]
        for amount in [30, 101]:
            data = pack(amount, 0, 1, 0) if name == "vault" else pack(amount, 0, 1)
            add(name, "transfer" if amount == 30 else "overdraft", data, metas,
                None if amount == 30 else 1, outputs)
    return programs, accounts, cases


def genesis(root, programs, accounts):
    args = []
    for name, (key, image) in programs.items():
        path = root / (name + ".so")
        path.write_bytes(image)
        args.extend(["--bpf-program", str(key), str(path)])
    for key, (owner, data) in accounts.items():
        path = root / (str(key) + ".json")
        path.write_text(json.dumps(dict(pubkey=str(key), account=dict(
            lamports=10000000, owner=str(owner), executable=False, rentEpoch=0,
            data=[base64.b64encode(data).decode(), "base64"], space=len(data)))))
        args.extend(["--account", str(key), str(path)])
    return args


def run(port, payer, suite, logname):
    from solders.hash import Hash
    from solders.message import Message
    from solders.transaction import Transaction
    from native.agave_replay import rpc, ready_blockhash, simulate, verify_image
    programs, accounts, cases = suite
    report = {}
    for name, (key, image) in programs.items():
        slot = verify_image(port, key, image)
        report[name] = dict(bytes=len(image), sha256=hashlib.sha256(image).hexdigest(),
                            deployment_slot=slot, cases=[])
    for key, (owner, data) in accounts.items():
        acc = rpc(port, "getAccountInfo", str(key), {"encoding": "base64"})["value"]
        if not acc or acc["owner"] != str(owner) or base64.b64decode(acc["data"][0]) != data:
            raise RuntimeError(f"wrong initial fixture {key}")
    for name, label, ix, err, outputs in cases:
        slot, bh = ready_blockhash(port, report[name]["deployment_slot"])
        tx = Transaction.new_unsigned(Message.new_with_blockhash([ix], payer, Hash.from_string(bh)))
        result = simulate(port, base64.b64encode(bytes(tx)).decode(), slot, name+"/"+label,
                          err, logname, list(map(str, outputs)) if err is None else None)
        if err is None:
            for key, acc in zip(outputs, result["accounts"], strict=True):
                if (not acc or acc["owner"] != str(accounts[key][0])
                        or base64.b64decode(acc["data"][0], validate=True) != outputs[key]):
                    raise RuntimeError(f"{name}/{label}: output mismatch for {key}")
        report[name]["cases"].append(dict(label=label, expected=err, actual=result["err"],
                                          units=result["unitsConsumed"], state_checked=err is None))
    return report
