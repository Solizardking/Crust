"""Independent local LiteSVM rehearsal of an exact no-account Anton canary."""
import argparse
import hashlib
import json
from pathlib import Path
import struct

from compiler.sbpf_anton import compile_anton
from native.anton_vectors import oracle, sample_vectors

ROOT = Path(__file__).resolve().parent


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("elf", type=Path)
    args = p.parse_args()
    from solders import __version__
    from solders.instruction import AccountMeta, Instruction
    from solders.keypair import Keypair
    from solders.litesvm import LiteSVM
    from solders.pubkey import Pubkey
    from solders.transaction import Transaction
    from solders.transaction_metadata import TransactionMetadata
    if __version__ != "0.29.0":
        raise SystemExit("Requires pinned solders 0.29.0")
    image = args.elf.read_bytes()
    source = (ROOT / "examples/anton_trade.crust").read_text()
    if image != compile_anton(source):
        raise SystemExit("Candidate does not match exact source build")
    vm = LiteSVM()
    payer = Keypair()
    if not isinstance(vm.airdrop(payer.pubkey(), 1_000_000_000), TransactionMetadata):
        raise SystemExit("Local fixture funding failed")
    program = Pubkey.new_unique()
    vm.add_program(program, image)
    vectors = [(struct.pack("<10Q", *x), [], oracle(x)) for x in sample_vectors()]
    vectors.extend((bytes(n), [], False) for n in (0, 8, 79, 81, 88))
    vectors.append((struct.pack("<10Q", *sample_vectors()[0]),
                    [AccountMeta(payer.pubkey(), True, False)], False))
    accepted = rejected = 0
    for index, (data, accounts, expected) in enumerate(vectors):
        vm.expire_blockhash()
        tx = Transaction.new_signed_with_payer([Instruction(program, data, accounts)],
             payer.pubkey(), [payer], vm.latest_blockhash())
        result = vm.send_transaction(tx)
        actual = isinstance(result, TransactionMetadata)
        if actual != expected or (not expected and "Custom(1)" not in str(result.err())):
            raise SystemExit(f"LiteSVM disagreement at case {index}: {result}")
        accepted += int(actual)
        rejected += int(not actual)
    print(json.dumps({"schema": "crust/anton-local-runtime/v1",
                      "elf_sha256": hashlib.sha256(image).hexdigest(),
                      "elf_bytes": len(image), "cases_matched": accepted+rejected,
                      "accepted": accepted, "rejected": rejected,
                      "runtime": "LiteSVM/solders 0.29.0",
                      "broadcast": False, "kernel_checked": False,
                      "vault_implemented": False}, indent=2, sort_keys=True))


if __name__ == "__main__":
    main()
