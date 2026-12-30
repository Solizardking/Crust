"""Compares ``instructions.refusal`` with the verifier in the pinned solana-sbpf. No program is run.

    cargo build --release --locked --manifest-path research/cv16/verifier/Cargo.toml
    python -m research.cv16.verifier_reference --verifier research/cv16/verifier/target/release/crust-cv16-verifier
"""
import argparse
import hashlib
import itertools
import json
import struct
import subprocess

from research.cv16 import instructions as isa

IMMEDIATES = (0, 1, 15, 16, 31, 32, 33, 63, 64, 65, -1, -(1 << 31), (1 << 31) - 1)
OFFSETS = (0, 1, 2, 3, -1, -2, -3)
REGISTERS = ((0, 0), (9, 10), (10, 0), (10, 10), (11, 0), (0, 11), (15, 15))


def programs():
    """Each opcode, with ordinary and out-of-range operands, inside a short program."""
    move, end = struct.pack("<BBhi", 0xB7, 0, 0, 0), struct.pack("<BBhi", 0x95, 0, 0, 0)
    for op, (dst, src), off, imm in itertools.product(range(256), REGISTERS, OFFSETS, IMMEDIATES):
        yield move + struct.pack("<BBhi", op, dst | src << 4, off, imm) + end
        if op == isa.CONSTANT:
            yield move + struct.pack("<BBhi", op, dst | src << 4, off, imm) + bytes(8) + end
    constant = struct.pack("<BBhiQ", isa.CONSTANT, 0, 0, 1, 1 << 32)
    for off in range(-3, 5):
        yield struct.pack("<BBhi", 0x05, 0, off, 0) + constant + end       # a jump around and into a constant
    yield constant[:8]


def run(program):
    cases = list(programs())
    answer = subprocess.run([program], input="\n".join(c.hex() for c in cases) + "\n", capture_output=True, text=True, check=True, timeout=120)
    reference = [line == "1" for line in answer.stdout.split()]
    if len(reference) != len(cases):
        raise AssertionError("the verifier did not answer every program")
    for code, accepted in zip(cases, reference, strict=True):
        if (isa.refusal(code, syscalls=True) is None) != accepted:
            raise AssertionError(f"differs on {code.hex()}: the reference {'accepts' if accepted else 'refuses'} it")
    seen = {code[8] for code, accepted in zip(cases, reference) if accepted and len(code) >= 24}
    if seen - {isa.EXIT} != isa.FORMS - {isa.EXIT}:
        raise AssertionError("another set of instructions")
    return {"schema": "crust/cv16/verifier-reference/v1", "reference": "solana-sbpf 0.27.0 RequisiteVerifier, SBPF v3",
            "programs": len(cases), "accepted": sum(reference), "refused": len(cases) - sum(reference), "differences": 0,
            "instructions_accepted": len(isa.FORMS), "not_compared": ["which function or syscall a call reaches"],
            "cases_sha256": hashlib.sha256(b"".join(len(c).to_bytes(4, "little") + c for c in cases)).hexdigest()}


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--verifier", required=True)
    print(json.dumps(run(parser.parse_args().verifier), indent=2))
