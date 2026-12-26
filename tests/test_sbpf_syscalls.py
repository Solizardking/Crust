"""Syscall hashes, rodata packing, and C ABI invoke readiness."""
import unittest

from compiler.sbpf_finance_amm import CallAsm
from compiler.sbpf_syscalls import (
    ABORT, SOL_INVOKE_SIGNED_C, SOL_INVOKE_SIGNED_RUST, SOL_LOG, SOL_LOG_64,
    instruction_cursor, invoke_signed_c, pack_rodata, signed32, syscall,
)
from verify.cu_report import murmur3_32


class SyscallScaffoldTests(unittest.TestCase):
    def test_registered_hashes(self):
        self.assertEqual(SOL_LOG, murmur3_32(b"sol_log_"))
        self.assertEqual(SOL_LOG_64, murmur3_32(b"sol_log_64_"))
        self.assertEqual(ABORT, murmur3_32(b"abort"))
        self.assertEqual(SOL_INVOKE_SIGNED_C, murmur3_32(b"sol_invoke_signed_c"))
        self.assertEqual(SOL_INVOKE_SIGNED_RUST, murmur3_32(b"sol_invoke_signed_rust"))
        self.assertNotEqual(SOL_INVOKE_SIGNED_C, SOL_INVOKE_SIGNED_RUST)

    def test_rodata_alignment(self):
        blob, offsets = pack_rodata((("a", b"hi"), ("b", b"xyzzy")))
        self.assertEqual(offsets["a"], (0, 2))
        self.assertEqual(offsets["b"][0] % 8, 0)
        self.assertEqual(blob[offsets["b"][0]:offsets["b"][0] + 5], b"xyzzy")

    def test_instruction_cursor_matches_spec(self):
        self.assertEqual(instruction_cursor(24), 10360)
        self.assertEqual(instruction_cursor(25), 10368)
        self.assertEqual(instruction_cursor(32), 10368)

    def test_invoke_signed_c_emits_the_c_abi_hash(self):
        asm = CallAsm()
        invoke_signed_c(asm)
        syscall(asm, SOL_INVOKE_SIGNED_C)
        code = asm.code()
        self.assertEqual(len(code), 16)
        self.assertEqual(code[0], 0x85)
        self.assertEqual(int.from_bytes(code[4:8], "little", signed=True),
                         signed32(SOL_INVOKE_SIGNED_C))


if __name__ == "__main__":
    unittest.main()
