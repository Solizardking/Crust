"""Local counter replay with fresh fixture accounts and exact state checks."""
import argparse
import hashlib
import json
import platform
import struct
from pathlib import Path

from compiler.sbpf_counter import compile_counter

SOURCE = Path(__file__).resolve().with_name("examples") / "counter.crust"


def measure(elf):
    import solders
    from solders.account import Account
    from solders.instruction import AccountMeta, Instruction
    from solders.keypair import Keypair
    from solders.litesvm import LiteSVM
    from solders.pubkey import Pubkey
    from solders.transaction import Transaction
    from solders.transaction_metadata import TransactionMetadata

    if solders.__version__ != "0.29.0":
        raise RuntimeError("expected Solders 0.29.0")
    if elf != compile_counter(SOURCE.read_text(encoding="utf-8")):
        raise ValueError("supplied ELF differs from the reference build")
    top = (1 << 64) - 1
    rows = []
    for value, signed, writable, extra, wrong_len, foreign, want in [
        (0, True, True, False, False, False, "ok"),
        (41, True, True, False, False, False, "ok"),
        (top - 1, True, True, False, False, False, "ok"),
        (top, True, True, False, False, False, "Custom(1)"),
        (41, False, True, False, False, False, "Custom(1)"),
        (41, True, False, False, False, False, "Custom(1)"),
        (41, True, True, True, False, False, "Custom(1)"),
        (41, True, True, False, True, False, "Custom(1)"),
        (41, True, True, False, False, True, "ExternalAccountDataModified"),
    ]:
        vm, program, payer, counter = LiteSVM(), Pubkey.new_unique(), Keypair(), Keypair()
        vm.add_program(program, elf)
        if not isinstance(vm.airdrop(payer.pubkey(), 1_000_000_000), TransactionMetadata):
            raise RuntimeError("local fixture funding failed")
        data = struct.pack("<Q", value) + (b"\0" if wrong_len else b"")
        owner = Pubkey.default() if foreign else program
        balance = vm.minimum_balance_for_rent_exemption(len(data))
        vm.set_account(counter.pubkey(), Account(balance, data, owner))
        accounts = [AccountMeta(counter.pubkey(), signed, writable)]
        if extra:
            accounts += [AccountMeta(payer.pubkey(), True, True)]
        tx = Transaction.new_signed_with_payer([Instruction(program, b"", accounts)],
              payer.pubkey(), [payer, counter] if signed else [payer], vm.latest_blockhash())
        outcome = vm.send_transaction(tx)
        if want == "ok":
            if not isinstance(outcome, TransactionMetadata):
                raise RuntimeError(f"increment rejected: {outcome}")
            expected, units = struct.pack("<Q", value + 1), outcome.compute_units_consumed()
        else:
            if isinstance(outcome, TransactionMetadata) or want not in str(outcome.err()):
                raise RuntimeError(f"expected {want}, got {outcome}")
            expected, units = data, outcome.meta().compute_units_consumed()
        after = vm.get_account(counter.pubkey())
        if after.data != expected or after.lamports != balance or after.owner != owner:
            raise RuntimeError("unexpected account state after execution")
        rows.append({"input": value, "signer": signed, "writable": writable,
                     "extra_account": extra, "wrong_length": wrong_len, "foreign_owner": foreign,
                     "outcome": want, "compute_units": units})
    return {"schema": "crust/benchmark/v1", "workload": "one-account-checked-increment",
            "runtime": "LiteSVM / Solders " + solders.__version__,
            "host": platform.system() + "/" + platform.machine(),
            "elf_bytes": len(elf), "elf_sha256": hashlib.sha256(elf).hexdigest(),
            "cases_passed": len(rows), "cases": rows,
            "same_harness_competitor": False, "bytecode_theorem_checked": False}


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("elf", type=Path)
    print(json.dumps(measure(parser.parse_args().elf.read_bytes()), indent=2))
