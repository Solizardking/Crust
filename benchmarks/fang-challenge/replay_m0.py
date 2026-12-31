"""CPU-only local signed swap baseline, not a full Agave or Fang replay."""
import argparse
import hashlib
import json
import platform
import struct
import time
from pathlib import Path

import solders
from solders.account import Account
from solders.instruction import AccountMeta, Instruction
from solders.keypair import Keypair
from solders.litesvm import LiteSVM
from solders.pubkey import Pubkey
from solders.signature import Signature
from solders.transaction import Transaction
from solders.transaction_metadata import FailedTransactionMetadata, TransactionMetadata

from compiler.sbpf_draft_amm import compile_draft_amm
from native import draft_amm_reference as reference

ROOT = Path(__file__).resolve().parents[2]
SOURCE = ROOT / "native/examples/draft_amm.crust"
PROGRAM = Pubkey.from_bytes(hashlib.sha256(b"crust-fang-m0-program").digest())
START = (reference.POOL_HEADER, 1_000_000_000, 1_000_000_000)
POOL_LAMPORTS = 10_000_000
PAYER_LAMPORTS = 10_000_000_000
FEE = 5_000
PACK = struct.Struct("<3Q")


def require(condition, message):
    if not condition:
        raise ValueError(message)


def pool_key(i):
    return Pubkey.from_bytes(hashlib.sha256(b"crust-fang-m0-pool" + i.to_bytes(4, "little")).digest())


def new_vm(image, keys, payer):
    vm = LiteSVM().with_sigverify(True)
    require(vm.get_sigverify(), "VM signature checking disabled")
    vm.airdrop(payer.pubkey(), PAYER_LAMPORTS)
    vm.add_program(PROGRAM, image)
    for k in keys:
        vm.set_account(k, Account(POOL_LAMPORTS, PACK.pack(*START), PROGRAM))
    return vm


def modeled_digest(keys, pools, payer, balance):
    """Canonical digest of modeled fields only, NEVER an Agave bank hash."""
    h = hashlib.sha256(b"crust/fang-m0-modeled-state/v1\0")
    for k, values in zip(keys, pools, strict=True):
        h.update(bytes(k) + bytes(PROGRAM) + struct.pack("<Q", POOL_LAMPORTS) + PACK.pack(*values))
    h.update(bytes(payer.pubkey()) + struct.pack("<Q", balance))
    return h.hexdigest()


def live_digest(vm, keys, payer, pools, balance):
    actual = []
    for k, expected in zip(keys, pools, strict=True):
        a = vm.get_account(k)
        require(a is not None and a.owner == PROGRAM and a.lamports == POOL_LAMPORTS
                and not a.executable and len(a.data) == PACK.size, "pool identity/state shape changed")
        got = PACK.unpack(a.data)
        require(got == expected, "pool data mismatch")
        actual.append(got)
    require(vm.get_balance(payer.pubkey()) == balance, "payer fee balance mismatch")
    return modeled_digest(keys, actual, payer, balance)


def run(image, blocks=4, per_block=32, pools=8, seed=42):
    require(solders.__version__ == "0.29.0", "expected solders==0.29.0")
    require(type(blocks) is int and 1 <= blocks <= 256, "invalid blocks")
    require(type(per_block) is int and 1 <= per_block <= 4096 and blocks*per_block <= 100_000, "invalid size")
    require(type(pools) is int and 1 <= pools <= 256, "invalid pools")
    require(type(seed) is int and 0 < seed < 2**64, "invalid seed")
    payer = Keypair.from_seed(hashlib.sha256(b"CRUST OFFLINE FIXTURE ONLY / NEVER FUND").digest())
    keys = [pool_key(i) for i in range(pools)]
    # The deterministic generator and replay VMs share the same initial blockhash.
    g = new_vm(image, keys, payer)
    blockhash = g.latest_blockhash()
    expected = [START] * pools
    rng = reference.xorshift64(seed)
    corpus = []
    h = hashlib.sha256(b"crust/fang-m0-corpus/v1\0")
    start = time.perf_counter_ns()
    for n in range(blocks):
        batch = []
        for i in range(per_block):
            j = n*per_block+i
            k = next(rng) % pools
            tag = reference.SWAP_X_FOR_Y if next(rng) & 1 else reference.SWAP_Y_FOR_X
            # Unique amounts within this bounded corpus ensure unique messages even
            # on repeated pools; the instruction uses an exact reference quote.
            amount = 1000 + j
            minimum = reference.quote_only(expected[k], tag, amount)
            args = (tag, amount, minimum)
            expected[k] = reference.process(expected[k], args)
            ix = Instruction(PROGRAM, PACK.pack(*args), [AccountMeta(keys[k], False, True)])
            tx = Transaction.new_signed_with_payer([ix], payer.pubkey(), [payer], blockhash)
            raw = bytes(tx)
            h.update(len(raw).to_bytes(8, "little") + raw)
            batch.append((raw, k, expected[k]))
        corpus.append((batch, tuple(expected)))
    generation_ns = time.perf_counter_ns() - start
    # Signature-negative control: same message, deliberately invalid fixture
    # signature. No state change or fee is allowed before the positive replay.
    vm = new_vm(image, keys, payer)
    require(vm.latest_blockhash() == blockhash, "unexpected VM blockhash")
    first = Transaction.from_bytes(corpus[0][0][0][0])
    forged = Transaction.populate(first.message, [Signature.default()])
    require(first.verify_with_results() == [True] and forged.verify_with_results() == [False], "bad signature control setup")
    bad = vm.send_transaction(forged)
    require(isinstance(bad, FailedTransactionMetadata) and "SignatureFailure" in str(bad.err()), "invalid signature accepted")
    require(bad.meta().fee() == 0, "unexpected fee on signature failure")
    live_digest(vm, keys, payer, [START] * pools, PAYER_LAMPORTS)

    rows = []
    count = total_cu = total_fees = 0
    start = time.perf_counter_ns()
    for n, (batch, expected_snapshot) in enumerate(corpus):
        before = time.perf_counter_ns()
        block_cu = 0
        for raw, k, want in batch:
            tx = Transaction.from_bytes(raw)
            # This is an explicit independent signature check in addition to
            # LiteSVM sigverify. Decode and both verifications are on clock.
            require(tx.verify_with_results() == [True], "wire signature invalid")
            result = vm.send_transaction(tx)
            require(isinstance(result, TransactionMetadata), "swap failed: " + str(result))
            require(result.fee() == FEE, "unexpected fee")
            count += 1
            total_fees += result.fee()
            block_cu += result.compute_units_consumed()
            a = vm.get_account(keys[k])
            require(a is not None and a.owner == PROGRAM and not a.executable and a.lamports == POOL_LAMPORTS
                    and a.data == PACK.pack(*want), "per-swap account mismatch")
        balance = PAYER_LAMPORTS - total_fees
        actual_hash = live_digest(vm, keys, payer, expected_snapshot, balance)
        expected_hash = modeled_digest(keys, expected_snapshot, payer, balance)
        require(actual_hash == expected_hash, "modeled digest mismatch")
        total_cu += block_cu
        rows.append({"batch": n, "transactions": len(batch), "cu": block_cu,
                     "modeled_digest": actual_hash, "elapsed_ns": time.perf_counter_ns()-before})
    replay_ns = time.perf_counter_ns()-start
    # An already executed transaction must not execute a second time. This is
    # a local VM history check, not the Agave global duplicate contract.
    last = Transaction.from_bytes(corpus[-1][0][-1][0])
    duplicate = vm.send_transaction(last)
    require(isinstance(duplicate, FailedTransactionMetadata) and "AlreadyProcessed" in str(duplicate.err()), "duplicate accepted")
    require(duplicate.meta().fee() == 0, "duplicate fee mismatch")
    live_digest(vm, keys, payer, expected_snapshot, balance)

    return {"schema": "crust/fang-m0-local/v1",
            "scope": "offline signed Crust draft AMM / LiteSVM; modeled pool data and payer fees only",
            "arguments": {"blocks": blocks, "per_block": per_block, "pools": pools, "seed": seed},
            "solders": solders.__version__, "architecture": platform.machine(),
            "python": platform.python_version(), "cpu_only": True,
            "elf_sha256": hashlib.sha256(image).hexdigest(), "elf_bytes": len(image),
            "corpus_digest": h.hexdigest(), "transactions": count, "wire_signatures_verified": count,
            "vm_signature_checks_enabled": True, "fee_lamports": total_fees,
            "total_transaction_cu": total_cu, "modeled_accounts": len(keys)+1,
            "all_modeled_states_match": True, "signature_negative": "rejected_unchanged",
            "duplicate_negative": "rejected_unchanged",
            "generation_ns_excluded": generation_ns, "replay_ns": replay_ns,
            "transactions_per_second": count*1e9/replay_ns, "batches": rows,
            "fang_workload_match": False, "full_solana_bank_hash": False,
            "agave_comparison": False, "consensus_or_voting": False, "network_used": False}


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--blocks", type=int, default=4)
    p.add_argument("--per-block", type=int, default=32)
    p.add_argument("--pools", type=int, default=8)
    p.add_argument("--seed", type=int, default=42)
    a = p.parse_args()
    image = compile_draft_amm(SOURCE.read_text(encoding="utf-8"))
    print(json.dumps(run(image, a.blocks, a.per_block, a.pools, a.seed), indent=2))


if __name__ == "__main__":
    main()
