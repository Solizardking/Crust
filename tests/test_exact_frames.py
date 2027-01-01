"""exact.py callee frames advance upward and reject out-of-frame stack writes."""
import struct
import unittest
from importlib.util import find_spec

if not find_spec("z3"):
    raise unittest.SkipTest("needs z3-solver")

from compiler.sbpf_finance_amm import CallAsm
from compiler.sbpf_finance_wide import EXIT, LDX, MOV, MOVI, STX, elf
from verify.exact import STACK, Machine, Unproved


class Bytes:
    def word(self, off):
        return 0

    def byte(self, off):
        return 0


def _image(helper_slot):
    asm = CallAsm()
    asm.call("helper")
    asm.op(MOVI, 0, i=0)
    asm.op(EXIT)
    asm.label("helper")
    asm.op(MOVI, 0, i=1)
    asm.op(STX, 10, 0, helper_slot)
    asm.op(LDX, 2, 10, helper_slot)
    asm.op(MOV, 0, 2)
    asm.op(EXIT)
    return elf(asm.code())


class ExactFrameTests(unittest.TestCase):
    def test_callee_frame_pointer_advances_upward(self):
        machine = Machine(_image(-8), Bytes())
        # Instruction 3 is the helper entry, after the call at pc 0.
        kind, pc = machine.run(stop=(3,), limit=8)
        self.assertEqual((kind, pc), ("stop", 3))
        self.assertEqual(machine.reg[10], STACK + (1 << 12))

    def test_callee_stack_slot_inside_its_frame_is_accepted(self):
        machine = Machine(_image(-8), Bytes())
        kind, _pc = machine.run(limit=32)
        self.assertEqual(kind, "exit")
        slot = STACK + (1 << 12) - 8
        self.assertEqual(machine.stack.get(slot), 1)

    def test_callee_stack_access_outside_its_frame_is_rejected(self):
        # Two frames below the callee r10 lands under the stack base.
        machine = Machine(_image(-((1 << 12) * 2) - 8), Bytes())
        with self.assertRaises(Unproved) as caught:
            machine.run(limit=32)
        self.assertIn("write outside the input and stack", str(caught.exception))
        self.assertNotIn(STACK - (1 << 12) - 8, machine.stack)


if __name__ == "__main__":
    unittest.main()
