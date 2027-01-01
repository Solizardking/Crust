import unittest
import struct

from compiler.sbpf_finance_full import full_image
from dispatch import candidate, rows, OLD_TESTS, HEAD, sha


class DispatchTests(unittest.TestCase):
    def test_determinism_and_size(self):
        old = full_image()
        first, _ = candidate(old)
        second, _ = candidate(old)
        self.assertEqual(first, second)
        self.assertEqual(len(first), len(old) - 8)
        self.assertEqual(sha(first), '87268d3049fbe5fffbc1f1152ae7f359bb756dfa32f39821f52f3b37f6870107')

    def test_wrong_baseline_refuses(self):
        old = full_image()
        with self.assertRaises(ValueError):
            candidate(old[:-1] + bytes([old[-1] ^ 1]))

    def test_all_preserved_edges_and_instructions(self):
        old = full_image()
        image, mapping = candidate(old)
        previous, current = rows(old), rows(image)
        self.assertEqual(set(range(len(previous))) - mapping.keys(), set(OLD_TESTS) | set(range(HEAD+1,HEAD+5)))
        for old_pc,new_pc in mapping.items():
            if old_pc == HEAD:
                continue
            a,b = previous[old_pc], current[new_pc]
            self.assertEqual(a[:2],b[:2])
            if a[0] == 0x85 and a[1]>>4==1:
                self.assertEqual(new_pc+1+b[3],mapping[old_pc+1+a[3]])
                self.assertEqual(a[2],b[2])
            elif a[0]&7==5 and a[0] not in (0x85,0x95,0x8d):
                self.assertEqual(new_pc+1+b[2],mapping[old_pc+1+a[2]])
                self.assertEqual(a[3],b[3])
            else:
                self.assertEqual(a,b)

    def test_dispatch_all_u64_values(self):
        import z3
        from dispatch import target
        old = full_image()
        image,mapping=candidate(old)
        old_rows,new_rows=rows(old),rows(image)
        # Independently symbolically walk only the dispatch instructions,
        # stopping at the first original body (or the existing rejection).
        # Compare every possible opcode and entry register value r2, no arithmetic.
        old_dispatch = {HEAD,*range(HEAD+1,HEAD+12),*OLD_TESTS}
        new_dispatch = set(range(mapping[HEAD],mapping[HEAD]+9)) | {mapping[p] for p in range(HEAD+5,HEAD+12)}
        reverse = {n:o for o,n in mapping.items()}
        code = z3.BitVec('op',64)
        def route(rs, start, dispatch_pcs, origin):
            def walk(pc, seen):
                if pc not in dispatch_pcs:
                    return z3.IntVal(origin(pc))
                self.assertNotIn(pc, seen)
                opcode, reg, off, imm = rs[pc]
                dest = pc+1+off
                nxt = pc+1
                if opcode == 0x05:
                    return walk(dest, seen|{pc})
                self.assertEqual(reg,2)
                pred = {0x15: lambda:code==imm, 0x55:lambda:code!=imm, 0xa5:lambda:z3.ULT(code,imm)}[opcode]()
                return z3.If(pred, walk(dest,seen|{pc}), walk(nxt,seen|{pc}))
            return walk(start,set())
        # r2==10 never enters this dispatch (its unchanged prelude branch skips it).
        a=route(old_rows,HEAD,old_dispatch,lambda x:x)
        b=route(new_rows,mapping[HEAD],new_dispatch,reverse.__getitem__)
        solver=z3.Solver()
        # Existing high unknowns go to old six-op rejection vs identical tail rejection.
        # Both rejection blocks are byte-identical MOVI r0, 1; EXIT.
        low_reject=target(HEAD+11,old_rows[HEAD+11]); high_reject=target(191,old_rows[191])
        self.assertEqual(old_rows[low_reject:low_reject+2],old_rows[high_reject:high_reject+2])
        solver.add(code!=10, z3.If(a==high_reject,low_reject,a)!=b)
        self.assertEqual(solver.check(),z3.unsat)

    def test_composed_vault_recheck_matches_receipt(self):
        import json
        from pathlib import Path
        from prove_composed import recheck
        result = recheck()
        self.assertEqual(result["status"], "proved")
        self.assertEqual(result, json.loads(Path(__file__).with_name("proof-composed.json").read_text()))


if __name__ == '__main__': unittest.main()
