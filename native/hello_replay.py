"""Fixed Hello reference replay: local only; emits an evidence receipt."""
import argparse
import hashlib
import json
import platform
from pathlib import Path

from compiler.sbpf_hello import compile_hello

SOURCE = Path(__file__).resolve().with_name("examples") / "hello.crust"


def measure(elf):
    import solders
    from solders.instruction import Instruction
    from solders.keypair import Keypair
    from solders.litesvm import LiteSVM
    from solders.pubkey import Pubkey
    from solders.transaction import Transaction
    from solders.transaction_metadata import SimulatedTransactionInfo, TransactionMetadata

    if solders.__version__ != "0.29.0":
        raise RuntimeError("expected Solders 0.29.0")
    if elf != compile_hello(SOURCE.read_text(encoding="utf-8")):
        raise ValueError("supplied ELF differs from the reference build")
    vm, program, payer = LiteSVM(), Pubkey.new_unique(), Keypair()
    vm.add_program(program, elf)
    if not isinstance(vm.airdrop(payer.pubkey(), 1_000_000_000), TransactionMetadata):
        raise RuntimeError("local fixture funding failed")
    units = []
    for _ in range(10):
        vm.expire_blockhash()
        tx = Transaction.new_signed_with_payer(
            [Instruction(program, b"", [])], payer.pubkey(), [payer], vm.latest_blockhash())
        outcome = vm.simulate_transaction(tx)
        if not isinstance(outcome, SimulatedTransactionInfo):
            raise RuntimeError(f"Hello did not execute: {outcome}")
        meta = outcome.meta()
        messages = [log for log in meta.logs() if log.startswith("Program log: ")]
        if messages != ["Program log: Hello, world!"]:
            raise RuntimeError(f"unexpected program log: {messages}")
        units.append(meta.compute_units_consumed())
    return {"schema": "crust/benchmark/v1", "workload": "hello-one-log",
            "instruction_data_bytes": 0, "instruction_accounts": 0,
            "runtime": "LiteSVM / Solders " + solders.__version__,
            "host": platform.system() + "/" + platform.machine(),
            "elf_bytes": len(elf), "elf_sha256": hashlib.sha256(elf).hexdigest(),
            "cases_passed": len(units), "compute_units": units,
            "same_harness_competitor": False, "bytecode_theorem_checked": False}


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("elf", type=Path)
    print(json.dumps(measure(p.parse_args().elf.read_bytes()), indent=2))
