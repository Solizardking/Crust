"""Replay 1,230 checked-debit cases and report CU by outcome; no network."""
import hashlib
from itertools import permutations
import json
from pathlib import Path
import platform
from random import Random
from statistics import median
from struct import pack

from compiler.sbpf_canary import compile_sbpf

SOURCE = Path(__file__).resolve().with_name("examples") / "checked_debit.crust"
PARAMS = ("balance: u64", "amount: u64", "expected: u64")


def stats(values):
    values = sorted(values)
    return {"count": len(values), "min": values[0], "median": median(values),
            "p95": values[(95 * len(values) + 99) // 100 - 1], "max": values[-1]}


def replay():
    import solders
    from solders.instruction import Instruction
    from solders.keypair import Keypair
    from solders.litesvm import LiteSVM
    from solders.pubkey import Pubkey
    from solders.transaction import Transaction
    from solders.transaction_metadata import SimulatedTransactionInfo, TransactionMetadata

    if solders.__version__ != "0.29.0":
        raise RuntimeError("expected Solders 0.29.0")
    source = SOURCE.read_text(encoding="utf-8")
    if source.count(", ".join(PARAMS)) != 1:
        raise ValueError("reference source did not contain the pinned parameter list")
    rng = Random(316)
    top = (1 << 64) - 1
    cases = [(0, 0, 0), (top, top, 0), (top, 0, top), (0, 1, 0)]
    for _ in range(98):
        b = rng.getrandbits(64)
        a = rng.randrange(b + 1)
        cases.extend([(b, a, b - a), (b, a, (b - a + 1) & top)])
    layouts = []
    groups = {"success": [], "reject": []}
    for order in permutations(range(3)):
        code = compile_sbpf(source.replace(", ".join(PARAMS), ", ".join(PARAMS[i] for i in order)))
        vm, program, payer = LiteSVM(), Pubkey.new_unique(), Keypair()
        vm.add_program(program, code)
        if not isinstance(vm.airdrop(payer.pubkey(), 1_000_000_000), TransactionMetadata):
            raise RuntimeError("local fixture funding failed")
        vectors = [(pack("<QQQ", *(row[i] for i in order)), row[1] <= row[0] and row[0]-row[1] == row[2])
                   for row in cases]
        vectors.extend((bytes(n), False) for n in (0, 8, 23, 25, 32))
        cu = {"success": [], "reject": []}
        for data, want in vectors:
            vm.expire_blockhash()
            tx = Transaction.new_signed_with_payer(
                [Instruction(program, data, [])], payer.pubkey(), [payer], vm.latest_blockhash())
            result = vm.simulate_transaction(tx)
            ok = isinstance(result, SimulatedTransactionInfo)
            if ok != want or (not ok and "Custom(1)" not in str(result.err())):
                raise RuntimeError(f"replay mismatch: layout {order}, {result}")
            key = "success" if ok else "reject"
            cu[key].append(result.meta().compute_units_consumed())
        layouts.append({"parameter_order": [PARAMS[i].split(":")[0] for i in order],
                        "elf_sha256": hashlib.sha256(code).hexdigest(), "elf_bytes": len(code),
                        "compute_units": {k: stats(v) for k, v in cu.items()}})
        for k in groups:
            groups[k].extend(cu[k])
    return {"schema": "crust/benchmark/v1", "runtime": "LiteSVM / Solders " + solders.__version__,
            "host": platform.system() + "/" + platform.machine(), "workload": "checked-debit",
            "cases_passed": sum(map(len, groups.values())),
            "compute_units": {k: stats(v) for k, v in groups.items()}, "layouts": layouts,
            "kernel_checked_by_this_script": False}


if __name__ == "__main__":
    print(json.dumps(replay(), indent=2))
