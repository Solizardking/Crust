"""Verify the upstream vector and simulate the exact M3 ELF without signing."""

import hashlib
import json
from pathlib import Path
import struct

import solders
from solders.account import Account
from solders.instruction import AccountMeta, Instruction
from solders.litesvm import LiteSVM
from solders.message import Message
from solders.pubkey import Pubkey
from solders.transaction import Transaction
from solders.transaction_metadata import FailedTransactionMetadata, SimulatedTransactionInfo

from compiler.program import idl
from compiler.program_sbpf import compile_program
from qualification import ENVELOPE, Rejected, qualify_signed_sol, verify_envelope
from test_qualification import VECTOR_TIME, VECTOR_TRUST, WIRE

ROOT = Path(__file__).resolve().parent
PID = Pubkey(bytes([31]) * 32)
RECORD = Pubkey(bytes([32]) * 32)
PAYER = Pubkey(bytes([33]) * 32)
ED25519 = Pubkey.from_string("Ed25519SigVerify111111111111111111111111111")
FEE_PAYER_ACCOUNT = Account(1_000_000_000, b"", Pubkey.default(), False, 0)


def check(condition, detail):
    if not condition:
        raise RuntimeError(detail)


def simulate(vm, instructions, payer=PAYER):
    message = Message.new_with_blockhash(instructions, payer, vm.latest_blockhash())
    return vm.simulate_transaction(Transaction.new_unsigned(message))


def precompile_control(payload):
    _, signature, key, _ = ENVELOPE.unpack_from(WIRE)
    vm = LiteSVM().with_sigverify(False)
    vm.set_account(PAYER, FEE_PAYER_ACCOUNT)
    # Solana Ed25519 instruction header. 0xffff selects this instruction’s data.
    offsets = struct.pack("<BB7H", 1, 0, 16, 0xffff, 80, 0xffff, 112, len(payload), 0xffff)
    prefix = offsets + signature + key
    good = simulate(vm, [Instruction(ED25519, prefix + payload, [])])
    tampered = payload[:-1] + bytes([payload[-1] ^ 1])
    bad = simulate(vm, [Instruction(ED25519, prefix + tampered, [])])
    check(isinstance(good, SimulatedTransactionInfo), str(good))
    check(isinstance(bad, FailedTransactionMetadata) and
          "InstructionErrorCustom(2)" in str(bad.err()), str(bad))
    return {"valid_vector_accepted": True, "tampered_vector_error": str(bad.err())}


def exact_m3():
    m3 = ROOT.parent / "m3"
    build = compile_program((m3 / "bounded_sample_record.crust").read_text())
    expected = json.loads((m3 / "receipt.json").read_text())
    elf_hash = hashlib.sha256(build.elf).hexdigest()
    check(elf_hash == expected["elf_sha256"] and len(build.elf) == expected["elf_bytes"],
          f"unexpected M3 ELF {elf_hash}")
    spec = idl(build.program)
    tags = {item["name"]: bytes(item["discriminator"]) for item in spec["instructions"]}
    account_tag = bytes(spec["accounts"][0]["discriminator"])
    initial = account_tag + struct.pack("<QQQ", 7, 4, 100)
    vm = LiteSVM().with_sigverify(False)
    vm.add_program(PID, build.elf)
    vm.set_account(PAYER, FEE_PAYER_ACCOUNT)
    vm.set_account(RECORD, Account(10_000_000, initial, PID, False, 0))
    rows = {}
    for label, sample, writable, expected_error in (
        ("at step bound", 104, True, None),
        ("over step bound", 105, True, 6000),
        ("read-only record", 104, False, 1),
    ):
        ix = Instruction(PID, tags["record_sample"] + struct.pack("<Q", sample),
                         [AccountMeta(RECORD, False, writable)])
        result = simulate(vm, [ix])
        if expected_error is None:
            check(isinstance(result, SimulatedTransactionInfo), str(result))
            record = dict(result.post_accounts())[RECORD]
            check(record.owner == PID and
                  record.data == account_tag + struct.pack("<QQQ", 7, 4, sample),
                  "unexpected post-state")
            info = result.meta()
            error = None
        else:
            check(isinstance(result, FailedTransactionMetadata), str(result))
            info = result.meta()
            error = str(result.err())
            check(f"InstructionErrorCustom({expected_error})" in error, error)
        check(vm.get_account(RECORD).data == initial, "simulation persisted state")
        rows[label] = {"cu": info.compute_units_consumed(), "error": error}
    return {"elf_sha256": elf_hash, "elf_bytes": len(build.elf), "cases": rows}


def main():
    payload = verify_envelope(WIRE, VECTOR_TRUST, VECTOR_TIME)
    try:
        qualify_signed_sol(WIRE, VECTOR_TRUST, VECTOR_TIME, 0)
    except Rejected as exc:
        check(str(exc) == "SOL/USD feed, channel or exponent", str(exc))
    else:
        raise RuntimeError("non-SOL vector qualified")
    print(json.dumps({
        "schema": "crust/oracle-m12-offline/v1",
        "runtime": f"Solders LiteSVM {solders.__version__}",
        "upstream_fixture_sha256": hashlib.sha256(WIRE).hexdigest(),
        "verified_payload_sha256": hashlib.sha256(payload).hexdigest(),
        "fixture_signature_valid_under_fixture_key": True,
        "fixture_qualified_as_sol": False,
        "live_provider_trust_established": False,
        "source_authentication_in_m3": False,
        "ed25519_precompile": precompile_control(payload),
        "compiled_crust_fictional_record": exact_m3(),
    }, indent=2))


if __name__ == "__main__":
    main()
