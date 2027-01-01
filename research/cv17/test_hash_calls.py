"""The two hash calls against what Agave 4.5.2 answered (hash-receipt.json), and wrong rules that must be noticed."""
import hashlib
from importlib.util import find_spec
import json
from pathlib import Path
import unittest

from research.cv14.m1.bank import Unsupported
from research.cv16 import fault_reference as faults, syscalls
from research.cv16.bank import Bank
from research.cv16.syscalls_reference import CONSTANTS, DATA, FINISH, START, call, file
from research.cv17 import hash_calls, hash_reference as ref
from research.cv17.syscalls_parity import CV17SyscallBank, cv17_syscall_table

RECEIPT = json.loads((Path(__file__).with_name("hash-receipt.json")).read_text())
SOURCE = Path(hash_calls.__file__).read_text()
WRONG = {
    "no limit on pieces": ("if count > syscalls.PIECES:", "if False:"),
    "one piece too many is fine": ("count > syscalls.PIECES", "count > syscalls.PIECES + 1"),
    "the limit counts after the price": ("        if count > syscalls.PIECES:\n            raise m.failed(\"too many pieces\")\n        m.pay(syscalls.HASH)\n",
                                         "        m.pay(syscalls.HASH)\n        if count > syscalls.PIECES:\n            raise m.failed(\"too many pieces\")\n"),
    "another price": ("m.pay(syscalls.HASH)", "m.pay(syscalls.HASH + 1)"),
    "every byte costs one": ("size // 2", "size"),
    "half a byte is rounded up": ("size // 2", "(size + 1) // 2"),
    "a short piece is free": ("max(syscalls.MEMORY, size // 2)", "size // 2"),
    "a piece is paid before it is read": ("            data = m.read(at, size)\n            m.pay(max(syscalls.MEMORY, size // 2))\n",
                                          "            m.pay(max(syscalls.MEMORY, size // 2))\n            data = m.read(at, size)\n"),
    "the result is written twice as long": ("m.write(result, total.digest())", "m.write(result, total.digest() * 2)"),
    "SHA-3 for Keccak": ("return keccak.new(digest_bits=256)", "return hashlib.sha3_256()"),
    "SHA-384 for SHA-512": ("(hashlib.sha512, 64)", "(hashlib.sha384, 48)"),
    "each piece on its own": ("            total.update(data)\n", "            total = make()\n            total.update(data)\n"),
}


def facts(bank):
    fixtures = ref.fixtures()
    _, results = ref.local(*fixtures, bank=bank)
    return faults.summary(fixtures[2], fixtures[3], results)


@unittest.skipUnless(find_spec("Crypto"), "pycryptodome is not here")
class HashCalls(unittest.TestCase):
    def test_same_as_agave(self):
        mine = facts(hash_calls.HashBank)
        self.assertEqual(mine, {k: RECEIPT[k] for k in mine})
        self.assertEqual((RECEIPT["reference"], RECEIPT["differences"], RECEIPT["transactions"]), ("Agave 4.5.2", 0, 716))

    def test_wrong_rules_are_noticed(self):
        missed = []
        for title, (right, wrong) in WRONG.items():
            self.assertEqual(SOURCE.count(right), 1, title)
            scope = {"__name__": "wrong"}
            exec(compile(SOURCE.replace(right, wrong), "wrong", "exec"), scope)
            try:
                if facts(scope["HashBank"])["facts_sha256"] == RECEIPT["facts_sha256"]:
                    missed.append(title)
            except AssertionError:
                pass
        self.assertEqual(missed, [])

    def test_known_hashes(self):
        keccak = hash_calls.keccak256()
        keccak.update(b"")
        self.assertEqual(keccak.hexdigest(), "c5d2460186f7233c927e7db2dcc703c0e500b653ca82273b7bfad8045d85a470")
        self.assertEqual(hashlib.sha512(b"abc").hexdigest()[:32], "ddaf35a193617abacc417349ae204131")

    def test_no_other_bank_has_them(self):
        before = dict(syscalls.RUN), cv17_syscall_table()
        self.assertEqual(len(hash_calls.table()), 25)
        self.assertEqual((dict(syscalls.RUN), cv17_syscall_table()), before)
        genesis, elfs, blocks, _ = ref.fixtures()
        _, tx, _ = blocks[1][0]
        for bank in (Bank, CV17SyscallBank):
            with self.assertRaises(Unsupported):
                bank(genesis, ref.m4.CONFIG, elfs).execute(tx)

    def test_blake3_is_still_refused(self):
        self.assertNotIn(syscalls.identifier("sol_blake3"), hash_calls.table())
        elf = file([[*START, *call("sol_blake3", 0, 0, DATA), *FINISH]], CONSTANTS)
        genesis, _, blocks, _ = ref.fixtures()
        _, tx, _ = blocks[1][0]
        with self.assertRaises(Unsupported):
            hash_calls.HashBank(genesis, ref.m4.CONFIG, {tx.instructions[0].program_id: elf}).execute(tx)


if __name__ == "__main__":
    unittest.main()
