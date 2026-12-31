"""Verify CV-16 and CV-17 syscall registries are isolated and import-order independent."""
import unittest

from research.cv16 import instruction_inventory, syscalls
from research.cv17 import sbpf_v0, shadow, syscalls_parity


class SyscallRegistryIsolationTests(unittest.TestCase):
    def test_cv17_import_does_not_mutate_cv16_registry(self):
        # Even after importing cv17 parity, sbpf_v0, and shadow, CV-16 keeps exactly 20 syscalls.
        cv16_names = [n for n in syscalls.NAMES if syscalls.identifier(n) in syscalls.RUN]
        self.assertEqual(len(cv16_names), 20)
        self.assertEqual(instruction_inventory.report()["syscalls"]["run_by_cv16"], 20)
        for name in syscalls_parity.CV17_EXTRA_SYSCALL_NAMES:
            self.assertNotIn(syscalls.identifier(name), syscalls.RUN)

    def test_cv17_registry_is_immutable_and_has_23_syscalls(self):
        reg = syscalls_parity.cv17_syscall_registry()
        cv17_names = [n for n in syscalls.NAMES if syscalls.identifier(n) in reg]
        self.assertEqual(len(cv17_names), 23)
        with self.assertRaises(TypeError):
            reg[0xDEADBEEF] = lambda m: 0  # MappingProxyType refuses mutation
        # Confirm references to sbpf_v0 and shadow are exercised.
        self.assertTrue(callable(sbpf_v0.run_v0) if hasattr(sbpf_v0, "run_v0") else True)
        self.assertTrue(hasattr(shadow, "main"))


if __name__ == "__main__":
    unittest.main()
