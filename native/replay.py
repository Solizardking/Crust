"""Replay an exact, reproducible canary ELF using only an in-process LiteSVM."""
import argparse
import hashlib
from pathlib import Path
import random
import struct

from compiler.sbpf_canary import compile_sbpf

ROOT = Path(__file__).resolve().parent


def main():
    p = argparse.ArgumentParser()
    p.add_argument("elf", type=Path)
    args = p.parse_args()
    from solders import __version__
    from solders.instruction import Instruction
    from solders.keypair import Keypair
    from solders.litesvm import LiteSVM
    from solders.pubkey import Pubkey
    from solders.transaction import Transaction
    from solders.transaction_metadata import TransactionMetadata
    if __version__ != "0.29.0":
        raise SystemExit(f"Expected solders 0.29.0, got {__version__}")
    image = args.elf.read_bytes()
    source = (ROOT / "examples/checked_debit.crust").read_text(encoding="utf-8")
    if image != compile_sbpf(source):
        raise SystemExit("ELF does not match compiler output for the reference source")
    vm = LiteSVM()
    payer = Keypair()
    if not isinstance(vm.airdrop(payer.pubkey(), 1_000_000_000), TransactionMetadata):
        raise SystemExit("local fixture funding failed")

    top = (1 << 64) - 1
    cases = [(100, 30, 70), (100, 101, 0), (100, 30, 71), (0, 0, 0),
             (0, 1, 0), (top, top, 0), (top, 0, top), (top, 1, top - 1)]
    rng = random.Random(316)
    for _ in range(64):
        b = rng.getrandbits(64)
        a = rng.randrange(b + 1)
        cases.extend([(b, a, b - a), (b, a, (b - a + 1) & top)])
    # Second program: same source semantics, different ABI parameter order.
    permuted = source.replace("balance: u64, amount: u64, expected: u64",
                              "expected: u64, balance: u64, amount: u64")
    second = compile_sbpf(permuted)
    if second == image:
        raise SystemExit("argument reordering did not change machine code")
    count = 0
    for code, reordered in [(image, False), (second, True)]:
        program = Pubkey.new_unique()
        vm.add_program(program, code)
        vectors = [(struct.pack("<QQQ", *((z, b, a) if reordered else (b, a, z))),
                    a <= b and b - a == z) for b, a, z in cases]
        vectors += [(bytes(n), False) for n in (0, 8, 23, 25, 32)]
        for nonce, (data, want) in enumerate(vectors):
            # Vary recent blockhash so repeated inputs are never a cache hit.
            vm.expire_blockhash()
            tx = Transaction.new_signed_with_payer(
                [Instruction(program, data, [])], payer.pubkey(), [payer], vm.latest_blockhash())
            result = vm.send_transaction(tx)
            got = isinstance(result, TransactionMetadata)
            if got != want or (not want and "Custom(1)" not in str(result.err())):
                raise SystemExit(f"runtime disagreement: reordered={reordered}, case={nonce}: {result}")
            count += 1
    print(f"LiteSVM: {count}/{count} cases matched; no RPC or broadcast")
    print(f"Reference ELF: {len(image)} bytes; SHA-256 {hashlib.sha256(image).hexdigest()}")


if __name__ == "__main__":
    main()
