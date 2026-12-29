"""Compare returned application errors and rollback with the locked Agave bank."""
import argparse
from hashlib import sha256
import json
from pathlib import Path
import struct

from crust_sdk.app import AccountMeta, Instruction
from research.cv14.m1.bank import Account, Transaction
from research.cv14.m1.replay import SOL, name
from research.cv14.m4 import ledger, replay as m4
from research.cv14.m4.bank import Chain
from research.cv16 import ordinary_reference as ordinary
from research.cv16.bank import Bank

CONTROLS = {
    "success": (("ok",), None, 3),
    "custom zero": (("zero",), "InstructionError(0, Custom(0))", 3),
    "custom seven": (("seven",), "InstructionError(0, Custom(7))", 3),
    "maximum custom": (("max",), "InstructionError(0, Custom(4294967295))", 3),
    "earlier successful write rolled back": (("ok", "zero"), "InstructionError(1, Custom(0))", 6),
    "later instruction skipped": (("seven", "ok"), "InstructionError(0, Custom(7))", 3),
}
RETURNS = {"ok": (0, 41), "zero": (1 << 32, 42), "seven": (7, 43), "max": ((1 << 32) - 1, 44)}


def fixtures():
    genesis = {ledger.LEADER: Account(ledger.LEADER_LAMPORTS)}
    programs = {}
    for kind, (value, written) in RETURNS.items():
        programs[name(f"cv16 return {kind}")] = ordinary.assemble([
            (0x7A, 1, 0, ordinary.AT, written),
            (0x18, 0, 0, 0, value),
            (0x95, 0, 0, 0, 0),
        ])
    blocks = [[]]
    for label, (kinds, _, _) in CONTROLS.items():
        payer = name(f"cv16 failure payer {label}")
        genesis[payer] = Account(100 * SOL)
        instructions = []
        for index, kind in enumerate(kinds):
            program = name(f"cv16 return {kind}")
            key = name(f"cv16 failure account {label} {index}")
            genesis[key] = Account(SOL, struct.pack("<Q", 10 + index), program)
            instructions.append(Instruction(program, (AccountMeta(key, False, True),), b""))
        blocks.append([(label, Transaction(payer, tuple(instructions)), ledger.blockhash(len(blocks) - 1))])
    return genesis, programs, blocks


def local(genesis, programs, blocks):
    chain = Chain(genesis, m4.CONFIG, programs, ledger.LEADER, ledger.blockhash(0))
    chain.bank = Bank(genesis, m4.CONFIG, programs)
    results = m4.run(chain, blocks, only_included=True)
    rows = []
    for (label, (_, error, units)), block, result in zip(CONTROLS.items(), blocks[1:], results, strict=True):
        _, transaction, _ = block[0]
        (outcome,), _, accounts, _ = result
        fee = m4.CONFIG.lamports_per_signature
        expected = ("failed" if error else "processed", error, fee, units)
        actual = (outcome.status, outcome.error, outcome.fee, outcome.units)
        if actual != expected:
            raise AssertionError(f"{label}: expected {expected}, got {actual}")
        payer = transaction.payer
        if accounts[payer].lamports != genesis[payer].lamports - fee:
            raise AssertionError(f"{label}: fee debit mismatch")
        for instruction in transaction.instructions:
            key = instruction.accounts[0].address
            if error:
                if accounts[key] != genesis[key]:
                    raise AssertionError(f"{label}: write persisted after failure")
            elif accounts[key].data != struct.pack("<Q", 41):
                raise AssertionError(f"{label}: expected successful write")
        rows.append({"case": label, "status": outcome.status, "error": error, "fee": fee, "units": units})
    return results, rows


def replay(reference):
    genesis, programs, blocks = fixtures()
    results, rows = local(genesis, programs, blocks)
    wire = Chain(genesis, m4.CONFIG, programs, ledger.LEADER, ledger.blockhash(0))
    reference_rows = m4.agave(reference, m4.request(genesis, programs, blocks, wire))
    accounts, _, digest = m4.check(blocks, genesis, results, reference_rows)
    return {"schema": "crust/cv16-return-failure-reference/v1", "reference": "Agave 4.5.2",
            "reference_executable_sha256": sha256(Path(reference).read_bytes()).hexdigest(),
            "transactions": len(rows), "account_comparisons": accounts, "differences": 0,
            "facts_sha256": digest, "cases": rows}


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--agave", required=True)
    print(json.dumps(replay(parser.parse_args().agave), indent=2))
