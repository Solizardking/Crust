"""Same-input baseline vs compact canary, using pinned local LiteSVM."""
import json
import random
import struct
from pathlib import Path

from compiler.sbpf_canary import compile_sbpf


def measure():
    from solders import __version__
    from solders.instruction import Instruction
    from solders.keypair import Keypair
    from solders.litesvm import LiteSVM
    from solders.pubkey import Pubkey
    from solders.transaction import Transaction
    from solders.transaction_metadata import TransactionMetadata
    if __version__ != "0.29.0":
        raise RuntimeError("Expected Solders 0.29.0")
    root = Path(__file__).resolve().parent
    src = (root / "examples/checked_debit.crust").read_text(encoding="utf-8")
    mask = (1 << 64) - 1
    rng = random.Random(316)
    cases = [("valid", struct.pack("<QQQ", 100, 30, 70), True),
             ("overdraft", struct.pack("<QQQ", 100, 101, 0), False),
             ("wrong", struct.pack("<QQQ", 100, 30, 71), False)]
    for _ in range(64):
        b = rng.getrandbits(64)
        a = rng.randrange(b + 1)
        cases += [("valid", struct.pack("<QQQ", b, a, b-a), True),
                  ("wrong", struct.pack("<QQQ", b, a, (b-a+1)&mask), False)]
    cases += [("bad_length", bytes(n), False) for n in (0, 8, 23, 25, 32)]
    results = {}
    for variant in ("baseline", "compact_exit"):
        image = compile_sbpf(src, compact_exit=variant == "compact_exit")
        vm, pid, payer = LiteSVM(), Pubkey.new_unique(), Keypair()
        vm.add_program(pid, image)
        if not isinstance(vm.airdrop(payer.pubkey(), 1_000_000_000), TransactionMetadata):
            raise RuntimeError("local fixture funding failed")
        units = {}
        for label, data, accept in cases:
            vm.expire_blockhash()
            tx = Transaction.new_signed_with_payer(
                [Instruction(pid, data, [])], payer.pubkey(), [payer], vm.latest_blockhash())
            result = vm.simulate_transaction(tx)
            got = result.__class__.__name__ == "SimulatedTransactionInfo"
            if got != accept or (not accept and "Custom(1)" not in str(result.err())):
                raise RuntimeError(f"{variant} {label}: got {result}")
            units.setdefault(label, set()).add(result.meta().compute_units_consumed())
        results[variant] = {"elf_bytes": len(image), "cases_matched": len(cases),
                            "compute_units_by_case": {k: sorted(v) for k, v in units.items()}}
    return {"workload": "no-account checked-debit", "runtime": "LiteSVM / Solders " + __version__,
            "variants": results, "compact_variant_lean_proved": False}


if __name__ == "__main__":
    print(json.dumps(measure(), indent=2))
