"""Shared Solana sBPF syscall identifiers and aligned entrypoint helpers.

Syscall ids are murmur3-32 of Anza's registered names (seed 0), packed as
signed 32-bit immediates for ``call``.

``SOL_INVOKE_SIGNED_C`` is murmur3-32(``sol_invoke_signed_c``) = 0xA22B9C85,
the C ABI CPI syscall. The Rust ABI name ``sol_invoke_signed_rust`` hashes to
0xD7449092 and is not emitted by this module. Existing Crust CPI probes already
use the C ABI hash under the shorter name ``INVOKE_SIGNED``.
"""
from .sbpf_finance_wide import MOVI

CALL_IMM = 0x85
SOL_LOG = 0x207559BD          # murmur3-32("sol_log_")
SOL_LOG_64 = 0x5C2A3178       # murmur3-32("sol_log_64_")
ABORT = 0xB6FC1A11            # murmur3-32("abort")
SOL_FIND_PDA = 0x48504A38     # murmur3-32("sol_try_find_program_address")
SOL_INVOKE_SIGNED_C = 0xA22B9C85  # murmur3-32("sol_invoke_signed_c")
SOL_INVOKE_SIGNED_RUST = 0xD7449092  # murmur3-32("sol_invoke_signed_rust")

# Aligned Solana entrypoint serialization (one account shown).
NUM_ACCOUNTS = 0
DUP_INFO = 8
IS_SIGNER = 9
IS_WRITABLE = 10
IS_EXECUTABLE = 11
ACCOUNT_KEY = 16
OWNER = 48
LAMPORTS = 80
DATA_LEN = 88
DATA = 96
GROWTH_ROOM = 10240
ACCOUNT_HEADER = 88  # bytes from the account start through data_len


def signed32(ident):
    """Pack an unsigned 32-bit syscall hash as the sBPF ``call`` immediate."""
    ident &= 0xFFFFFFFF
    return ident - (1 << 32) if ident >= (1 << 31) else ident


def syscall(asm, ident):
    """Emit a syscall; ``ident`` is the unsigned 32-bit registered hash."""
    asm.op(CALL_IMM, 0, 0, 0, signed32(ident))


def pack_rodata(messages):
    """Concatenate log messages, each starting on an 8-byte boundary.

    ``messages`` is an iterable of ``(name, bytes)``. Returns ``(blob, offsets)``
    where ``offsets[name] = (offset, length)``.
    """
    blob, offsets = bytearray(), {}
    for name, text in messages:
        offsets[name] = (len(blob), len(text))
        blob += text
        blob += b"\0" * (-len(blob) % 8)
    return bytes(blob), offsets


def log_msg(asm, offsets, name):
    """Emit ``sol_log_`` for a packed rodata message. Pointer is address 0-based."""
    offset, length = offsets[name]
    asm.op(MOVI, 1, i=offset)
    asm.op(MOVI, 2, i=length)
    syscall(asm, SOL_LOG)


def log_64(asm):
    """Emit ``sol_log_64_``; the caller has already placed values in r1-r5."""
    syscall(asm, SOL_LOG_64)


def abort(asm):
    """Emit the ``abort`` syscall."""
    syscall(asm, ABORT)


def invoke_signed_c(asm):
    """Emit ``sol_invoke_signed_c``. Caller places the C ABI arguments in r1-r5.

    This is the readiness hook for CPI/token middleware. It does not itself
    build SolInstruction, account-info, or seed buffers.
    """
    syscall(asm, SOL_INVOKE_SIGNED_C)


def instruction_cursor(data_len, input_base=0):
    """Byte offset of the instruction-length word for a single-account input.

    Matches the spec formula ``align8(input + 96 + data_len + 10240)``.
    """
    raw = input_base + DATA + data_len + GROWTH_ROOM
    return (raw + 7) & ~7
